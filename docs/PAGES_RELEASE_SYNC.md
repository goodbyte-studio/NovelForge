# Automatic public download synchronization

The website's versioned download URLs use the literal version in
`novelforge/__init__.py`. No browser fetches GitHub's API. Pages is generated in
GitHub Actions from the matching, official, published stable release. The
publication date comes from GitHub, not the local preview date.

The Pages job checks the latest release tag, its official repository URL, and
the five platform asset filenames (Windows EXE/ZIP, both macOS ZIPs and Linux
archive). Every asset must be uploaded and non-empty, and the official
`SHA256SUMS.txt` must list exactly those five filenames and their SHA-256 values.
Where GitHub provides asset digests, the workflow checks that they agree with
the checksum manifest. This verifies the release records, not publisher
signatures or the downloaded binary on a visitor's computer.

On a source push before a matching stable release is published, the Pages job
skips upload/deploy, keeping the previous site online. An incomplete release
or bad metadata fails the job before deployment. New platform artifacts require
deliberate updates to both the packaging contract and download template; random
extra release assets never acquire links automatically.

Publishing the complete native artifacts dispatches `deploy-pages.yml` on
main. GitHub also triggers it for manually published releases and site edits;
`workflow_dispatch` is available for retry. The publisher requires
`actions: write` only in the publication job because GitHub's built-in token
does not trigger most events created by workflows. No long-lived PAT is needed.

Local preview remains deterministic:

    python tools/build_site.py
    python tools/build_site.py --check
    python -m unittest tests.test_site tests.test_published_site

After any source version bump, regenerate the preview before committing. The
live website regenerates automatically when the official matching release
exists; no manual asset URL edits are needed.
