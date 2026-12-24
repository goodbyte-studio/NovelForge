"""Manually requested official desktop updates. Windows portable activation is guarded;
macOS/Linux packages are verified downloads for manual installation.

TLS + a checksum from the same official GitHub release verify transport and
artifact integrity, not Authenticode or independent publisher signatures.
The downloaded EXE is never launched before hash/PE validation and confirmation.
No project or settings paths are written by this module.
"""
from __future__ import annotations

import ctypes
from contextlib import contextmanager
import hashlib
import json
import os
import platform
from pathlib import Path
import re
import secrets
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from urllib.parse import urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

from . import APP_VERSION

REPO = "https://github.com/goodbyte-studio/NovelForge"
RELEASES = REPO + "/releases"
STAGING_PREFIX = ".novelforge-update-"
MAX_EXE = 200 * 1024 * 1024
MAX_ARCHIVE = 300 * 1024 * 1024
MANUAL_SUFFIXES = {("darwin", "arm64"): "macOS15-arm64.zip",
                   ("darwin", "x86_64"): "macOS15-x64.zip",
                   ("linux", "x86_64"): "Linux-x64-Ubuntu22.04.tar.gz"}
MAX_CHECKSUMS = 32 * 1024
VERSION = re.compile(r"^v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
HASH = re.compile(r"^[0-9a-f]{64}$")
CDN_HOSTS = {"release-assets.githubusercontent.com", "objects.githubusercontent.com"}


class UpdateError(RuntimeError):
    pass


@dataclass(frozen=True)
class Release:
    version: str

    @property
    def tag(self):
        return "v" + self.version

    @property
    def filename(self):
        return f"NovelForge-{self.version}-Windows-x64.exe"

    @property
    def page(self):
        return f"{RELEASES}/tag/{self.tag}"

    def asset(self, name):
        manual = {f"NovelForge-{self.version}-{suffix}" for suffix in MANUAL_SUFFIXES.values()}
        if name not in ({self.filename, "SHA256SUMS.txt"} | manual):
            raise UpdateError("Unsupported release asset")
        return f"{RELEASES}/download/{self.tag}/{name}"


def version_tuple(value):
    match = VERSION.fullmatch(value) if isinstance(value, str) else None
    if not match or any(len(p) > 6 for p in match.groups()):
        raise UpdateError("Invalid stable release version")
    return tuple(map(int, match.groups()))


def release_from_url(url):
    p = urlsplit(url)
    if p.scheme != "https" or p.netloc != "github.com" or p.query or p.fragment:
        raise UpdateError("Unexpected release destination")
    match = re.fullmatch(r"/goodbyte-studio/NovelForge/releases/tag/(v[0-9.]+)", p.path)
    if not match:
        raise UpdateError("No official stable release was found")
    version = version_tuple(match.group(1))
    return Release(".".join(map(str, version)))


def _allowed_url(url, allowed_github, cdn=False):
    p = urlsplit(url)
    if p.scheme != "https" or p.username or p.password or p.port not in (None, 443):
        return False
    if p.hostname == "github.com":
        return url in allowed_github
    return cdn and p.hostname in CDN_HOSTS and bool(p.path) and not p.fragment


class _SafeRedirect(HTTPRedirectHandler):
    def __init__(self, allowed_github, cdn=False, latest=False):
        self.allowed_github, self.cdn, self.latest = allowed_github, cdn, latest

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if self.latest:
            release_from_url(newurl)
        elif not _allowed_url(newurl, self.allowed_github, self.cdn):
            raise UpdateError("Refusing unexpected download redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _request(url, *, latest=False, asset=False):
    allowed = {url}
    if not _allowed_url(url, allowed):
        raise UpdateError("Invalid initial update URL")
    opener = build_opener(_SafeRedirect(allowed, cdn=asset, latest=latest))
    response = opener.open(Request(url, headers={"User-Agent": "NovelForge-Update/1",
                                              "Accept": "application/octet-stream" if asset else "text/html"},
                                   method="HEAD" if latest else "GET"), timeout=30)
    try:
        if latest:
            release_from_url(response.geturl())
        elif not _allowed_url(response.geturl(), allowed, asset):
            raise UpdateError("Unexpected release download destination")
    except Exception:
        response.close()
        raise
    return response


def check_latest(current=APP_VERSION):
    """Check only the release redirect, without using the rate-limited GitHub API."""
    with _request(f"{RELEASES}/latest", latest=True) as response:
        release = release_from_url(response.geturl())
    return release if version_tuple(release.version) > version_tuple(current) else None


def parse_checksum(raw, filename):
    try:
        lines = raw.decode("utf-8-sig").splitlines()
    except UnicodeDecodeError as exc:
        raise UpdateError("Invalid checksum file") from exc
    found = []
    for line in lines:
        match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?([^\r\n]+)", line.strip())
        if match and match.group(2) == filename:
            found.append(match.group(1).lower())
    if len(found) != 1:
        raise UpdateError("Missing or ambiguous checksum for exact release asset")
    return found[0]


def _checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _regular(path):
    # Reject symlinks and Windows junction/reparse-point files/directories.
    info = path.lstat()
    return not path.is_symlink() and not (getattr(info, "st_file_attributes", 0) & 0x400)


def verify_pe(path):
    if not _regular(path) or not path.is_file():
        raise UpdateError("Executable must be a regular file")
    with path.open("rb") as stream:
        header = stream.read(64)
        if len(header) != 64 or header[:2] != b"MZ":
            raise UpdateError("Downloaded asset is not a Windows executable")
        offset = struct.unpack_from("<I", header, 60)[0]
        if not 64 <= offset < 1024 * 1024:
            raise UpdateError("Invalid executable header")
        stream.seek(offset)
        pe = stream.read(6)
        if len(pe) != 6 or pe[:4] != b"PE\0\0" or pe[4:] != b"\x64\x86":
            raise UpdateError("Expected a Windows x64 executable")


def portable_target():
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return None
    target = Path(sys.executable)
    if target.suffix.lower() != ".exe" or not _regular(target):
        return None
    return target.resolve()


@dataclass
class Staged:
    folder: Path
    target: Path
    release: Release
    expected_sha: str

    @property
    def candidate(self):
        return self.folder / "candidate.exe"

    def discard(self):
        # Only delete the private directory this operation itself created.
        if (self.folder.parent == self.target.parent and self.folder.name.startswith(STAGING_PREFIX)
                and self.folder.exists() and _regular(self.folder)):
            shutil.rmtree(self.folder)


def manual_package_filename(release, *, system=None, machine=None, frozen=None):
    """Select only a supported packaged OS/CPU, never a guessed fallback."""
    if frozen is None:
        frozen = getattr(sys, "frozen", False)
    if not frozen:
        return None
    system = sys.platform if system is None else system
    machine = (platform.machine() if machine is None else machine).lower()
    suffix = MANUAL_SUFFIXES.get((system, machine))
    return f"NovelForge-{release.version}-{suffix}" if suffix else None


def release_checksum(release, filename=None):
    with _request(release.asset("SHA256SUMS.txt"), asset=True) as response:
        raw = response.read(MAX_CHECKSUMS + 1)
    if len(raw) > MAX_CHECKSUMS:
        raise UpdateError("Checksum file too large")
    return parse_checksum(raw, filename or release.filename)


def download_manual_package(release, directory, *, filename=None):
    """Save an exact hash-verified package to an explicitly chosen folder.

    Never replace existing files, unpack archives, touch project data, or run
    downloaded code. Same-directory temporary staging plus exclusive hard-link
    publication guarantees a concurrent file creation cannot be overwritten.
    If the destination filesystem lacks hard-link support, fail safely.
    """
    if version_tuple(release.version) <= version_tuple(APP_VERSION):
        raise UpdateError("Refusing an older or same-version package")
    expected_name = manual_package_filename(release)
    if filename is None:
        filename = expected_name
    if not expected_name or filename != expected_name:
        raise UpdateError("Unsupported desktop package for this installation")
    folder = Path(directory).resolve(strict=True)
    if not folder.is_dir():
        raise UpdateError("Choose an existing destination folder")
    target = folder / filename
    if os.path.lexists(target):
        raise UpdateError("A file with that release name already exists; choose another folder")
    expected = release_checksum(release, filename)
    with tempfile.TemporaryDirectory(prefix=STAGING_PREFIX, dir=folder) as private:
        partial = Path(private) / "package.part"
        digest = hashlib.sha256()
        size = 0
        with _request(release.asset(filename), asset=True) as response, partial.open("xb") as out:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_ARCHIVE:
                    raise UpdateError("Package exceeds size limit")
                digest.update(chunk)
                out.write(chunk)
            out.flush()
            os.fsync(out.fileno())
        if digest.hexdigest() != expected or not size:
            raise UpdateError("Release SHA-256 mismatch; no package was saved")
        with partial.open("rb") as source:
            signature = source.read(4)
        if filename.endswith(".zip") and signature != b"PK\x03\x04":
            raise UpdateError("Expected a ZIP release package")
        if filename.endswith(".tar.gz") and not signature.startswith(b"\x1f\x8b"):
            raise UpdateError("Expected a gzipped release package")
        try:
            os.link(partial, target)
        except FileExistsError as exc:
            raise UpdateError("Destination file appeared during download; nothing was overwritten") from exc
        except OSError as exc:
            raise UpdateError("Could not save without overwrite; choose a local writable folder") from exc
    return target


def download_release(release, target):
    if version_tuple(release.version) <= version_tuple(APP_VERSION):
        raise UpdateError("Refusing a downgrade or same-version replacement")
    target = Path(target)
    verify_pe(target)
    expected = release_checksum(release)
    folder = Path(tempfile.mkdtemp(prefix=STAGING_PREFIX, dir=target.parent))
    staged = Staged(folder, target, release, expected)
    try:
        if sys.platform == "win32":
            # Dot-prefix alone doesn't hide a folder in Windows Explorer.
            try:
                ctypes.windll.kernel32.SetFileAttributesW(str(folder), 2)
            except Exception:
                pass
        digest = hashlib.sha256()
        size = 0
        with _request(release.asset(release.filename), asset=True) as response, staged.candidate.open("xb") as out:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_EXE:
                    raise UpdateError("Executable exceeds size limit")
                digest.update(chunk)
                out.write(chunk)
            out.flush()
            os.fsync(out.fileno())
        if digest.hexdigest() != expected:
            raise UpdateError("Release SHA-256 mismatch; no update was installed")
        verify_pe(staged.candidate)
        return staged
    except Exception:
        staged.discard()
        raise


def _spawn(path, args=()):
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    return subprocess.Popen([str(path), *args], cwd=str(path.parent), env=env,
                            close_fds=True)


def launch_helper(staged):
    """Call only after explicit confirmation and a successful strict app save."""
    if portable_target() != staged.target:
        raise UpdateError("Updater requires the running portable Windows executable")
    if _checksum(staged.candidate) != staged.expected_sha:
        raise UpdateError("Staged executable changed; refusing update")
    helper = staged.folder / "helper.exe"
    shutil.copy2(staged.target, helper)  # Existing trusted executable, not the download.
    old_sha = _checksum(staged.target)
    if _checksum(helper) != old_sha:
        raise UpdateError("Could not copy the current executable safely")
    token = secrets.token_hex(24)
    plan = {
        "version": staged.release.version, "target": staged.target.name,
        "old_sha": old_sha, "new_sha": staged.expected_sha,
        "parent_pid": os.getpid(), "token": token,
    }
    with (staged.folder / "plan.json").open("x", encoding="utf-8") as stream:
        json.dump(plan, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    _spawn(helper, ["--apply-update", token])


def _wait_parent(pid):
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0 or pid == os.getpid():
        raise UpdateError("Invalid updater parent process")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    # Explicit signatures are essential on 64-bit Windows for nontruncated HANDLEs.
    kernel.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    kernel.WaitForSingleObject.restype = ctypes.c_uint32
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel.CloseHandle.restype = ctypes.c_int
    handle = kernel.OpenProcess(0x100000, False, pid)  # SYNCHRONIZE only
    if not handle:
        if ctypes.get_last_error() == 87:  # Already exited.
            return
        raise UpdateError("Could not confirm that the old app exited")
    try:
        if kernel.WaitForSingleObject(handle, 45000) != 0:
            raise UpdateError("Old app did not exit; update cancelled")
    finally:
        kernel.CloseHandle(handle)


def _lock_path(target):
    # Windows filenames are case-insensitive; all helpers for the same target
    # contend on this exact lock even if the plan spells its name differently.
    key = hashlib.sha256(target.name.casefold().encode("utf-8")).hexdigest()[:24]
    return target.parent / f".novelforge-update-{key}.lock"


@contextmanager
def _target_lock(target):
    lock = _lock_path(target)
    token = secrets.token_hex(24)
    payload = f"{os.getpid()} {token}".encode("ascii")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError as exc:
        raise UpdateError(
            "Another update may be running (or left a stale lock). "
            "No executable was changed. Check for running NovelForge update processes; "
            f"do not remove an unknown lock: {lock.name}"
        ) from exc
    try:
        if os.write(fd, payload) != len(payload):
            raise UpdateError("Incomplete update lock write")
        os.fsync(fd)
        # Windows CRT fstat and Win32 path stat can report different file
        # identifiers for the same handle. Capture and compare identity using
        # the same path-stat API while the exclusive creator is still open.
        owned = lock.lstat()
        if not _regular(lock) or lock.read_bytes() != payload:
            raise UpdateError("Update lock changed during acquisition")
        yield
    finally:
        os.close(fd)
        # Only clean up the lock this helper created; never remove somebody
        # else's lock or an unknown stale file.
        try:
            current = lock.lstat()
            if (_regular(lock) and current.st_dev == owned.st_dev and
                    current.st_ino == owned.st_ino and lock.read_bytes() == payload):
                lock.unlink()
        except (OSError, UnboundLocalError):
            pass


def _verify_expected(path, expected):
    verify_pe(path)
    if _checksum(path) != expected:
        raise UpdateError(f"Executable changed: {path.name}; refusing to overwrite it")


def _replace_with_retry(source, target, before_attempt=None):
    end = time.monotonic() + 30
    while True:
        if before_attempt is not None:
            before_attempt()
        try:
            os.replace(source, target)  # Same-volume atomic replacement.
            return
        except PermissionError:
            if time.monotonic() >= end:
                raise
            time.sleep(.4)


def _guarded_replace(source, target, source_hash, target_hash, replace):
    def verify():
        _verify_expected(source, source_hash)
        _verify_expected(target, target_hash)
    if replace is _replace_with_retry:
        replace(source, target, before_attempt=verify)
    else:
        verify()
        replace(source, target)


def apply_staged(helper, token, *, wait_parent=_wait_parent, spawn=_spawn,
                 replace=_replace_with_retry, trusted_hash=release_checksum,
                 startup_wait=time.sleep):
    """Activate only a sibling of a trusted helper with identical original hash.

    Keep the prior executable as previous.exe until a later manual cleanup.
    On immediate launch failure, atomically restore the previous executable.
    """
    helper = Path(helper)
    folder = helper.parent
    if (helper.name != "helper.exe" or not folder.name.startswith(STAGING_PREFIX)
            or not _regular(folder) or not _regular(helper)):
        raise UpdateError("Invalid updater location")
    plan_path = folder / "plan.json"
    if not _regular(plan_path) or plan_path.stat().st_size > 4096:
        raise UpdateError("Invalid updater plan")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if not isinstance(token, str) or not secrets.compare_digest(token, str(plan.get("token", ""))) or not re.fullmatch(r"[0-9a-f]{48}", token):
        raise UpdateError("Update confirmation token mismatch")
    version = str(plan.get("version", ""))
    if version_tuple(version) <= version_tuple(APP_VERSION):
        raise UpdateError("Refusing a downgrade or same-version replacement")
    name = plan.get("target")
    if not isinstance(name, str) or not re.fullmatch(r"[^/\\:<>|?*\x00-\x1f]+\.exe", name, re.IGNORECASE) or name in (".", ".."):
        raise UpdateError("Invalid target executable")
    target, candidate, previous = folder.parent / name, folder / "candidate.exe", folder / "previous.exe"
    old_hash, new_hash = plan.get("old_sha"), plan.get("new_sha")
    if not isinstance(old_hash, str) or not HASH.fullmatch(old_hash) or not isinstance(new_hash, str) or not HASH.fullmatch(new_hash):
        raise UpdateError("Invalid checksum in update plan")
    # Only one updater may touch this target; lock spans validation, exit,
    # HTTPS, swap and rollback. A stale/unknown lock fails closed.
    with _target_lock(target):
        _verify_expected(helper, old_hash)
        _verify_expected(target, old_hash)
        _verify_expected(candidate, new_hash)
        wait_parent(plan.get("parent_pid"))
        changed = False
        try:
            # The network wait may take 30 seconds. Never rely on hashes
            # checked before it; verify the exact regular files again.
            if trusted_hash(Release(version)) != new_hash:
                raise UpdateError("Staged hash does not match the official release checksum")
            _verify_expected(helper, old_hash)
            _verify_expected(target, old_hash)
            _verify_expected(candidate, new_hash)
            if previous.exists() or previous.is_symlink():
                raise UpdateError("Update backup already exists")
            # Exclusive creation avoids following a raced backup symlink.
            with target.open("rb") as stream, previous.open("xb") as out:
                shutil.copyfileobj(stream, out)
                out.flush()
                os.fsync(out.fileno())
            _verify_expected(previous, old_hash)
            _guarded_replace(candidate, target, new_hash, old_hash, replace)
            changed = True
            _verify_expected(target, new_hash)
            child = spawn(target)
            # Catch immediate failures without pretending a full GUI health check.
            startup_wait(3)
            if child.poll() is not None:
                raise UpdateError("Updated executable exited immediately")
        except Exception:
            if changed:
                # A later process may have replaced the binary. Do not undo
                # another installer or overwrite a version we did not install.
                try:
                    _guarded_replace(previous, target, old_hash, new_hash, replace)
                    _verify_expected(target, old_hash)
                except Exception as rollback_error:
                    raise UpdateError(
                        "Rollback refused or failed because the target or backup changed; "
                        "keep the staging folder and do not overwrite the executable."
                    ) from rollback_error
            # Restart only a verified unchanged/restored original.
            try:
                _verify_expected(target, old_hash)
                spawn(target)
            except Exception:
                pass
            raise
        return previous


def frozen_helper_main(token, *, trusted_hash=None):
    if portable_target() is None:
        return 1
    try:
        if trusted_hash is None:
            apply_staged(Path(sys.executable), token)
        else:
            apply_staged(Path(sys.executable), token, trusted_hash=trusted_hash)
        return 0
    except Exception as exc:
        ctypes.windll.user32.MessageBoxW(None, f"NovelForge could not update. Your manuscripts and settings were not changed.\n\n{exc}\n\nIf the app has closed, verify the original executable before reopening it. Keep any updater backup or lock for review.",
                                         "NovelForge update", 0x10)
        return 1
