"""
Rebuild the active NovelForge mark and application/site icon sizes.

    python tools/brand.py

The active source is the original generated black-and-white folded-book N
in brand/originals/folded-book-mark.png. Keep the older JPEG logo and banner
artwork for historical/promotional use. The new mark is not redrawn: its
pixels are cropped and resampled for crisp application, favicon and PWA
assets, while a white rounded icon tile works on light or dark surfaces.
"""

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO = Path(__file__).resolve().parents[1]
ORIGINALS = REPO / "brand" / "originals"
BRAND = REPO / "brand"
SITE = REPO / "site"
SITE_BRAND = SITE / "assets" / "brand"

# Crop only the source's generous empty margin for a compact icon: the N
# spans about 80% of a 936-pixel square. Retain the original mark unchanged.
SOURCE_CROP = (159, 159, 1095, 1095)
PAPER = (255, 255, 255)
SITE_PAPER = "#ffffff"


def cut_tile() -> Image.Image:
    """The original black/white mark, framed as a 1024-square rounded tile."""
    src = Image.open(ORIGINALS / "folded-book-mark.png").convert("RGB")
    if src.size != (1254, 1254):
        raise ValueError("Expected the original 1254-pixel square mark")
    tile = src.crop(SOURCE_CROP).resize((1024, 1024), Image.Resampling.LANCZOS)
    # Rounded tile corners are an icon format treatment, not a changed logo.
    mask = Image.new("L", (4096, 4096), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 4095, 4095), radius=768, fill=255)
    tile = tile.convert("RGBA")
    tile.putalpha(mask.resize(tile.size, Image.Resampling.LANCZOS))
    return tile


def small(image: Image.Image, size: int) -> Image.Image:
    """Downscale for small icons, with a little sharpening so the mark stays legible."""
    out = image.resize((size, size), Image.LANCZOS)
    if size <= 64:
        out = out.filter(ImageFilter.UnsharpMask(radius=0.8, percent=70, threshold=2))
    return out


def full_bleed(tile: Image.Image, size: int, padding: float = 0.0) -> Image.Image:
    """Opaque square: black mark on white paper. iOS and 'maskable' icons round it themselves."""
    canvas = Image.new("RGB", (size, size), PAPER)
    inner = int(size * (1 - 2 * padding))
    scaled = small(tile, inner)
    canvas.paste(scaled, ((size - inner) // 2, (size - inner) // 2), scaled)
    return canvas


def save_ico(tile: Image.Image, path: Path, sizes: tuple[int, ...]) -> None:
    """Embed real, individually resampled frames instead of stretching one."""
    frames = [small(tile, size) for size in sizes]
    frames[-1].save(path, sizes=[frame.size for frame in frames],
                    append_images=frames[:-1])


def marketing_banner(width: int, height: int) -> Image.Image:
    """A restrained, monochrome horizontal brand lockup; no simulated UI."""
    image = Image.new("RGB", (width, height), PAPER)
    mark = Image.open(ORIGINALS / "folded-book-mark.png").convert("RGB")
    crop = mark.crop(SOURCE_CROP)
    side = round(height * 0.48)
    crop = crop.resize((side, side), Image.Resampling.LANCZOS)
    left = round(width * 0.11)
    image.paste(crop, (left, (height - side) // 2))
    draw = ImageDraw.Draw(image)

    def font(px: int):
        try:
            return ImageFont.load_default(size=px)
        except TypeError:  # Pillow 10.0 compatibility on older source installs
            for name in ("DejaVuSans.ttf", "Arial.ttf", "SegoeUI.ttf"):
                try:
                    return ImageFont.truetype(name, px)
                except OSError:
                    continue
            raise RuntimeError("Install a scalable sans-serif font to rebuild the banner")

    x = left + side + round(width * 0.055)
    title = "NovelForge"
    title_font = font(round(width * 0.078))
    subtitle_font = font(round(width * 0.024))
    tagline_font = font(round(width * 0.017))
    draw.text((x, round(height * 0.38)), title, font=title_font,
              fill=(0, 0, 0), anchor="lm")
    draw.text((x, round(height * 0.54)), "A local-first novel-writing studio",
              font=subtitle_font, fill=(25, 25, 25), anchor="lm")
    draw.line((x, round(height * 0.62), width - left, round(height * 0.62)),
              fill=(194, 194, 194), width=max(1, round(width / 1200)))
    draw.text((x, round(height * 0.68)), "Write, plan and build your story.",
              font=tagline_font, fill=(65, 65, 65), anchor="lm")
    return image


def main() -> None:
    BRAND.mkdir(exist_ok=True)
    SITE_BRAND.mkdir(parents=True, exist_ok=True)
    tile = cut_tile()

    # -- the application icon ----------------------------------------------
    tile.save(BRAND / "icon.png", optimize=True)
    save_ico(tile, BRAND / "icon.ico", (16, 24, 32, 48, 64, 128, 256))

    # -- active monochrome marketing images ---------------------------------
    # The original blue banner remains in brand/originals, but is not active.
    banner = marketing_banner(1600, 800)
    banner.save(BRAND / "banner.jpg", quality=94, optimize=True, progressive=True)
    banner.save(SITE_BRAND / "banner.jpg", quality=92, optimize=True, progressive=True)
    marketing_banner(1200, 630).save(
        SITE_BRAND / "og-image.jpg", quality=92, optimize=True, progressive=True)

    # -- square mark for web references --------------------------------------
    logo = Image.open(ORIGINALS / "folded-book-mark.png").convert("RGB")
    logo.resize((720, 720), Image.LANCZOS).save(
        SITE_BRAND / "logo.jpg", quality=86, optimize=True, progressive=True)

    # -- favicons and touch icons ---------------------------------------------
    save_ico(tile, SITE / "favicon.ico", (16, 32, 48))
    for size in (16, 32, 48):
        small(tile, size).save(SITE_BRAND / f"favicon-{size}.png", optimize=True)
    for size in (96, 192, 512):
        small(tile, size).save(SITE_BRAND / f"icon-{size}.png", optimize=True)
    small(tile, 256).save(SITE_BRAND / "icon-256.png", optimize=True)
    full_bleed(tile, 180).save(SITE_BRAND / "apple-touch-icon.png", optimize=True)
    full_bleed(tile, 512, padding=0.17).save(SITE_BRAND / "maskable-512.png", optimize=True)

    manifest = {
        "name": "NovelForge",
        "short_name": "NovelForge",
        "description": "A free, local-first novel-writing studio for Windows.",
        "start_url": "./",
        "display": "browser",
        "theme_color": SITE_PAPER,
        "background_color": SITE_PAPER,
        "icons": [
            {"src": "assets/brand/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "assets/brand/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "assets/brand/maskable-512.png", "sizes": "512x512",
             "type": "image/png", "purpose": "maskable"},
        ],
    }
    (SITE / "site.webmanifest").write_text(json.dumps(manifest, indent=2) + "\n",
                                           encoding="utf-8")
    print("brand assets rebuilt")


if __name__ == "__main__":
    main()
