"""Draws the icons of the app into `public`, and its logo and banner into `docs/assets`.

All come from one set of shapes. Run it after a change: `uv run python web/icons.py`.
`docs/assets/social-preview.png` is `social_preview()` in a browser at 1280 x 640: make that by hand.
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
ASSETS = Path(__file__).parent.parent / "docs" / "assets"
WORDMARK = "Boligradar"
TAGLINE = ("Finds and compares homes for sale in Denmark,", "for your household, on your own computer.")
FONT = "Inter, ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif"
# The word beside the mark, and the line under it: the colours of the page on each side.
LIGHT_GREY, DARK_GREY = "#525c66", "#a6aeb9"
BANNER = 1280, 320  # the picture at the top of the README
SOCIAL = 1280, 640  # the card that social sites show for the repository


def _point(radius: float, degrees: float) -> tuple[float, float]:
    angle = math.radians(degrees)
    return CENTRE[0] + radius * math.cos(angle), CENTRE[1] + radius * math.sin(angle)


def _shapes() -> str:
    """The radar rings, the house and the signal dot, inside the square of the icon."""
    start, end = ARC
    arcs = "".join(
        f'<path d="M{_point(r, start)[0]:.1f} {_point(r, start)[1]:.1f} A{r} {r} 0 0 1 '
        f'{_point(r, end)[0]:.1f} {_point(r, end)[1]:.1f}" />'
        for r in RINGS
    )
    roof = " ".join(f"{x},{y}" for x, y in ROOF)
    left, top, right, bottom = BODY
    return (
        f'<g fill="none" stroke="{SEA}" stroke-width="22" stroke-linecap="round">{arcs}</g>'
        f'<polygon points="{roof}" fill="{WHITE}" />'
        f'<rect x="{left}" y="{top}" width="{right - left}" height="{bottom - top}" fill="{WHITE}" />'
        f'<circle cx="{DOT[0]}" cy="{DOT[1]}" r="{DOT[2]}" fill="{SIGNAL}" />'
    )


def _mark(size: float, corner: float = 112) -> str:
    """The icon of the app, `size` square, at the origin."""
    square = f'<rect width="{SIZE}" height="{SIZE}" rx="{corner}" fill="{DEEP}" />'
    return f'<g transform="scale({size / SIZE})">{square}{_shapes()}</g>'


def _svg(inner: str, size: tuple[int, int]) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size[0]} {size[1]}">{inner}</svg>\n'


def _wordmark(x: float, size: float, baseline: float, ink: str) -> str:
    return (
        f'<text x="{x:.0f}" y="{baseline:.0f}" font-family="{FONT}" font-size="{size:.0f}" '
        f'font-weight="620" fill="{ink}">{WORDMARK}</text>'
    )


def _tagline(x: float, size: float, baselines: tuple[float, float], ink: str) -> str:
    return "".join(
        f'<text x="{x:.0f}" y="{baseline:.0f}" font-family="{FONT}" font-size="{size:.0f}" '
        f'font-weight="420" fill="{ink}">{line}</text>'
        for line, baseline in zip(TAGLINE, baselines, strict=True)
    )


def svg() -> str:
    return _svg(f'<rect width="{SIZE}" height="{SIZE}" rx="112" fill="{DEEP}" />{_shapes()}', (SIZE, SIZE))


def logo_svg() -> str:
    """The logo: the icon of the app, with its name beside it."""
    return _svg(_mark(SIZE) + _wordmark(600, 190, 324, DEEP), (1728, SIZE))


def banner_svg(dark: bool) -> str:
    """The banner of the README: the mark, the name and one line, on the background of GitHub."""
    ink = WHITE if dark else DEEP
    grey = DARK_GREY if dark else LIGHT_GREY
    inner = f'<g transform="translate(72,60)">{_mark(200)}</g>' + _wordmark(324, 118, 155, ink)
    return _svg(inner + _tagline(324, 31, (218, 260), grey), BANNER)


def social_preview() -> str:
    """The social card of the repository: the banner, with air around it."""
    inner = f'<rect width="{SOCIAL[0]}" height="{SOCIAL[1]}" fill="{WHITE}" />'
    inner += f'<g transform="translate(96,188)">{_mark(264)}</g>'
    inner += _wordmark(408, 160, 320, DEEP) + _tagline(408, 36, (400, 446), LIGHT_GREY)
    return _svg(inner, SOCIAL)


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
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / "logo.svg").write_text(logo_svg())
    (ASSETS / "banner-light.svg").write_text(banner_svg(dark=False))
    (ASSETS / "banner-dark.svg").write_text(banner_svg(dark=True))
    print(social_preview(), end="")  # make the PNG of it by hand, in a browser at 1280 x 640
