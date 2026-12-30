"""Draws the icons of the app into `public`, as SVG and PNG, from one set of shapes.

Run it after a change: `uv run python web/icons.py`.
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw

DEEP, SEA, WHITE, SIGNAL = "#0b5570", "#bfe3ee", "#ffffff", "#c40d6b"
SIZE = 512
CENTRE = (256, 330)
RINGS = (170, 230)  # the radar, around the house
ARC = (205, 335)  # degrees, clockwise from the right, as PIL counts them
ROOF = ((256, 178), (362, 272), (150, 272))
BODY = (182, 266, 330, 372)
DOT = (372, 150, 26)
OUT = Path(__file__).parent / "public"


def _point(radius: float, degrees: float) -> tuple[float, float]:
    angle = math.radians(degrees)
    return CENTRE[0] + radius * math.cos(angle), CENTRE[1] + radius * math.sin(angle)


def svg() -> str:
    start, end = ARC
    arcs = "".join(
        f'<path d="M{_point(r, start)[0]:.1f} {_point(r, start)[1]:.1f} A{r} {r} 0 0 1 '
        f'{_point(r, end)[0]:.1f} {_point(r, end)[1]:.1f}" />'
        for r in RINGS
    )
    roof = " ".join(f"{x},{y}" for x, y in ROOF)
    left, top, right, bottom = BODY
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}">'
        f'<rect width="{SIZE}" height="{SIZE}" rx="112" fill="{DEEP}" />'
        f'<g fill="none" stroke="{SEA}" stroke-width="22" stroke-linecap="round">{arcs}</g>'
        f'<polygon points="{roof}" fill="{WHITE}" />'
        f'<rect x="{left}" y="{top}" width="{right - left}" height="{bottom - top}" fill="{WHITE}" />'
        f'<circle cx="{DOT[0]}" cy="{DOT[1]}" r="{DOT[2]}" fill="{SIGNAL}" />'
        "</svg>\n"
    )


def png(size: int, *, is_maskable: bool = False, corner: int = 112) -> Image.Image:
    """Drawn four times larger, and then made smaller, for smooth edges.

    A maskable icon fills the square, and keeps its shapes in the middle 80 %, as the system cuts the rest.
    """
    scale = 4 * size / SIZE
    big = Image.new("RGBA", (round(SIZE * scale),) * 2, (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    draw.rounded_rectangle((0, 0, *big.size), radius=0 if is_maskable else round(corner * scale), fill=DEEP)
    shrink = 0.8 if is_maskable else 1.0

    def at(x: float, y: float) -> tuple[float, float]:
        return ((SIZE / 2 + (x - SIZE / 2) * shrink) * scale, (SIZE / 2 + (y - SIZE / 2) * shrink) * scale)

    for r in RINGS:
        cx, cy = at(*CENTRE)
        radius = r * shrink * scale
        draw.arc(
            (cx - radius, cy - radius, cx + radius, cy + radius),
            *ARC,
            fill=SEA,
            width=round(22 * shrink * scale),
        )
    draw.polygon([at(x, y) for x, y in ROOF], fill=WHITE)
    draw.rectangle((*at(BODY[0], BODY[1]), *at(BODY[2], BODY[3])), fill=WHITE)
    dx, dy = at(DOT[0], DOT[1])
    dr = DOT[2] * shrink * scale
    draw.ellipse((dx - dr, dy - dr, dx + dr, dy + dr), fill=SIGNAL)
    return big.resize((size, size), Image.Resampling.LANCZOS)


if __name__ == "__main__":
    (OUT / "icon.svg").write_text(svg())
    png(192).save(OUT / "icon-192.png")
    png(512).save(OUT / "icon-512.png")
    png(512, is_maskable=True).save(OUT / "icon-maskable-512.png")
    png(180, is_maskable=True).save(OUT / "apple-touch-icon.png")  # Safari rounds the corners itself.
