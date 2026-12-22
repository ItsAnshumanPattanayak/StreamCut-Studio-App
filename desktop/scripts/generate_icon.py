"""Generate the official StreamCut Studio Windows icon (.ico and .png) using Pillow."""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw


def make_icon(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    size = 1024
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    # Build smooth diagonal gradient rounded square matching StreamCut Studio violet -> fuchsia brand
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = grad.load()
    c1 = (124, 58, 237)   # #7C3AED violet-600
    c2 = (217, 70, 239)   # #D946EF fuchsia-500
    for y in range(size):
        ty = y / (size - 1)
        for x in range(size):
            tx = x / (size - 1)
            t = min(1.0, max(0.0, 0.55 * tx + 0.45 * ty))
            r = int(c1[0] + (c2[0] - c1[0]) * t)
            g = int(c1[1] + (c2[1] - c1[1]) * t)
            b = int(c1[2] + (c2[2] - c1[2]) * t)
            px[x, y] = (r, g, b, 255)

    mask = Image.new("L", (size, size), 0)
    m_draw = ImageDraw.Draw(mask)
    pad = 44
    m_draw.rounded_rectangle(
        [(pad, pad), (size - pad, size - pad)],
        radius=220,
        fill=255,
    )
    img.paste(grad, (0, 0), mask)

    # Subtle inner border highlight
    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    o_draw = ImageDraw.Draw(overlay)
    o_draw.rounded_rectangle(
        [(pad + 6, pad + 6), (size - pad - 6, size - pad - 6)],
        radius=214,
        outline=(255, 255, 255, 55),
        width=8,
    )
    img = Image.alpha_composite(img, overlay)

    # Draw crisp white cinema film frame + central play triangle (matching HeaderBar Film emblem)
    draw = ImageDraw.Draw(img)
    fx1, fy1, fx2, fy2 = 228, 258, 796, 766
    stroke = 40
    draw.rounded_rectangle(
        [(fx1, fy1), (fx2, fy2)],
        radius=68,
        outline=(255, 255, 255, 255),
        width=stroke,
    )

    # Left & right film perforation rails
    rail_l = fx1 + 126
    rail_r = fx2 - 126
    draw.line([(rail_l, fy1 + 18), (rail_l, fy2 - 18)], fill=(255, 255, 255, 255), width=32)
    draw.line([(rail_r, fy1 + 18), (rail_r, fy2 - 18)], fill=(255, 255, 255, 255), width=32)

    # Horizontal sprocket bars (top, middle, bottom on left and right strips)
    for y_bar in (fy1 + 168, fy2 - 168):
        draw.line([(fx1 + 18, y_bar), (rail_l, y_bar)], fill=(255, 255, 255, 255), width=28)
        draw.line([(rail_r, y_bar), (fx2 - 18, y_bar)], fill=(255, 255, 255, 255), width=28)

    # Center studio play triangle
    cx, cy = 522, (fy1 + fy2) // 2
    tri = [
        (cx - 72, cy - 92),
        (cx - 72, cy + 92),
        (cx + 98, cy),
    ]
    draw.polygon(tri, fill=(255, 255, 255, 255))

    png_path = out_dir / "icon.png"
    ico_path = out_dir / "icon.ico"
    img.save(png_path, format="PNG")
    img.save(
        ico_path,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )
    print(f"Generated {png_path} and {ico_path}")


if __name__ == "__main__":
    make_icon(Path(__file__).resolve().parents[1] / "assets")
