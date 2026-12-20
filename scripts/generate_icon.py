"""Generate crisp multi-resolution Material 3 icons for VaultPDF using Pillow."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw


def draw_vaultpdf_icon(size: int = 512) -> Image.Image:
    """Draw a rounded Material 3 indigo/teal layered-document shield emblem."""
    canvas_size = 1024
    img = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Outer Material 3 squircle container
    pad = 48
    draw.rounded_rectangle(
        (pad, pad, canvas_size - pad, canvas_size - pad),
        radius=230,
        fill=(67, 85, 185, 255),  # M3 Indigo primary
    )

    # Soft tonal highlight top arc overlay
    draw.rounded_rectangle(
        (pad + 14, pad + 14, canvas_size - pad - 14, canvas_size - pad - 14),
        radius=216,
        outline=(222, 225, 255, 70),
        width=12,
    )

    # Back document page
    draw.rounded_rectangle(
        (260, 210, 650, 720),
        radius=54,
        fill=(222, 225, 255, 220),
    )

    # Front merged document page
    draw.rounded_rectangle(
        (370, 300, 760, 810),
        radius=54,
        fill=(255, 255, 255, 255),
    )

    # Document lines inside front page
    line_color = (91, 93, 114, 180)
    for y, w in ((415, 250), (485, 200), (555, 230)):
        draw.rounded_rectangle((435, y, 435 + w, y + 24), radius=12, fill=line_color)

    # Privacy shield badge at bottom-right
    shield = [
        (680, 560),
        (830, 608),
        (830, 712),
        (760, 815),
        (680, 868),
        (600, 815),
        (530, 712),
        (530, 608),
    ]
    draw.polygon(shield, fill=(0, 106, 102, 255))  # M3 Teal accent shield
    draw.line(
        [(622, 708), (664, 750), (746, 658)],
        fill=(255, 255, 255, 255),
        width=32,
        joint="curve",
    )

    if size != canvas_size:
        img = img.resize((size, size), Image.Resampling.LANCZOS)
    return img


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    assets_dir = root / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    master = draw_vaultpdf_icon(512)
    master.save(assets_dir / "vaultpdf.png", format="PNG")
    master.save(
        assets_dir / "vaultpdf.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Generated icons in {assets_dir}")


if __name__ == "__main__":
    main()
