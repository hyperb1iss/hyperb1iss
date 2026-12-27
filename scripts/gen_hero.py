# /// script
# requires-python = ">=3.12"
# dependencies = ["fonttools==4.60.1"]
# ///
"""Draw the profile hero: rings that radiate from the @ and bend around the handle.

Two families of concentric rings slide across each other to make the moire. The
handle sits inside its own contour lines, which are strokes of the letters
stacked from widest to narrowest, with color running outward through them.

GitHub serves README SVGs as <img>: CSS animation works, scripts and external
resources do not, so the lettering is drawn as outlines. The fonts are fetched
only to trace them. Nothing here depends on live data; rerun it by hand after a
change with `uv run scripts/gen_hero.py`.
"""

from __future__ import annotations

import io
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FONTS = "https://raw.githubusercontent.com/google/fonts/d50d12f162efc7bde4ce60f64b03949c56c9f317/ofl"
HANDLE, NAME = "@hyperb1iss", "Stefanie Jane"
ABOUT = ["creative technologist", "open-source maker"]

# SilkCircuit Neon
BG = "#0a0812"
PURPLE = "#e135ff"
CORAL = "#ff6ac1"
CYAN = "#80ffea"
INDIGO = "#7a4dff"
TEXT = "#f8f8f2"

# Coral and cyan are near-complements and turn grey where they meet, so the
# rings travel between them through purple and indigo, and the letters through white.
RINGS = [PURPLE, CORAL, PURPLE, INDIGO, CYAN, INDIGO, PURPLE]
LETTERS = [TEXT, CYAN, CYAN, TEXT, CORAL, CORAL, TEXT]

CYCLE = 9  # seconds for a color to run through the contour lines
STAGGER = 0.075  # share of that cycle between one contour line and the next


@dataclass
class Layout:
    width: int
    height: int
    handle: int  # width of the handle
    baseline: int
    contours: int
    name: tuple[int, int]  # size, baseline
    about: list[tuple[str, int, int]]  # text, size, baseline
    drift: float  # how far the second ring family wanders, relative to the wide hero


class Face:
    def __init__(self, path: str, weight: int) -> None:
        with urllib.request.urlopen(f"{FONTS}/{path}", timeout=30) as resp:
            font = TTFont(io.BytesIO(resp.read()))
        self.glyphs = font.getGlyphSet(location={"wght": weight})
        self.cmap = font.getBestCmap()
        self.em = font["head"].unitsPerEm

    def width(self, text: str, size: float, track: float) -> float:
        advance = sum(self.glyphs[self.cmap[ord(c)]].width for c in text)
        return advance * size / self.em + track * (len(text) - 1)

    def outline(self, text: str, size: float, x: float, y: float, track: float) -> str:
        scale, path = size / self.em, ""
        for char in text:
            glyph = self.glyphs[self.cmap[ord(char)]]
            pen = SVGPathPen(self.glyphs, ntos=number)
            glyph.draw(TransformPen(pen, (scale, 0, 0, -scale, x, y)))
            path += pen.getCommands()
            x += glyph.width * scale + track
        return path


def number(value: float) -> str:
    return f"{value:.1f}".removesuffix(".0")


def blend(colors: list[str], at: float) -> str:
    index, share = divmod(at % 1 * (len(colors) - 1), 1)
    pair = [[int(c[i : i + 2], 16) for i in (1, 3, 5)] for c in colors[int(index) :][:2]]
    return "#" + "".join(f"{round(a + (b - a) * share):02x}" for a, b in zip(*pair, strict=True))


def stops(colors: list[str]) -> str:
    return "".join(
        f'<stop offset="{i / (len(colors) - 1):.3f}" stop-color="{c}"/>' for i, c in enumerate(colors)
    )


def rings(x: float, y: float, pitch: int, reach: int, color: str) -> str:
    circles = "".join(
        f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}"/>' for r in range(8, reach, pitch)
    )
    return f'<g fill="none" stroke="{color}" stroke-width="8">{circles}</g>'


def contours(count: int) -> str:
    lines = ""
    for i in range(count, 0, -1):
        width, phase = 14 + i * 22, i * STAGGER
        lines += (
            f'<use href="#handle" stroke="{BG}" stroke-width="{width}"/>'
            f'<use href="#handle" class="contour" stroke-width="{width - 11}"'
            f' style="stroke:{blend(RINGS, 0.62 - phase)};animation-delay:{CYCLE * (phase - 1):.2f}s"/>'
        )
    return lines + f'<use href="#handle" stroke="{BG}" stroke-width="16"/>'


def render(spec: Layout, display: Face, bold: Face, medium: Face) -> str:
    size = (spec.handle + 10) / display.width(HANDLE, 1, 0)
    left = (spec.width - spec.handle) / 2
    handle = display.outline(HANDLE, size, left, spec.baseline, -1)
    # The @ is already a set of rings, so the pattern starts at its center.
    x, y = left + display.width("@", size, 0) / 2, spec.baseline - size * 0.33
    reach, far, d = spec.width, x + 300 * spec.drift, spec.drift

    def centered(face: Face, text: str, size: int, baseline: int, track: float) -> str:
        start = (spec.width - face.width(text, size, track)) / 2
        return face.outline(text, size, start, baseline, track)

    name = centered(bold, NAME, *spec.name, 0.5)
    about = "".join(centered(medium, *line, 0.4) for line in spec.about)
    keyframes = "".join(f"{i / 24:.2%}{{stroke:{blend(RINGS, i / 24)}}}" for i in range(25))
    # One period of the letter gradient, measured along x.
    period = (1100**2 + 260**2) / 1100

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {spec.width} {spec.height}" width="{spec.width}" height="{spec.height}" role="img" aria-labelledby="title">
<title id="title">{HANDLE}: {NAME}, {ABOUT[0]} and {ABOUT[1]}</title>
<defs>
<style>
@media (prefers-reduced-motion:no-preference){{
  .drift{{animation:drift 26s ease-in-out infinite alternate}}
  .contour{{animation:contour {CYCLE}s linear infinite}}
  .flow{{animation:flow 14s linear infinite}}
}}
@keyframes drift{{from{{transform:translate({-190 * d:.0f}px,{-50 * d:.0f}px)}}50%{{transform:translate({60 * d:.0f}px,{60 * d:.0f}px)}}to{{transform:translate({260 * d:.0f}px,{-40 * d:.0f}px)}}}}
@keyframes flow{{to{{transform:translateX({period:.1f}px)}}}}
@keyframes contour{{{keyframes}}}
</style>
<linearGradient id="field" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{spec.width}" y2="{spec.height}"><stop offset="0" stop-color="{CORAL}"/><stop offset=".3" stop-color="{PURPLE}"/><stop offset=".68" stop-color="{INDIGO}"/><stop offset="1" stop-color="{CYAN}"/></linearGradient>
<linearGradient id="letters" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="1100" y2="260" spreadMethod="repeat">{stops(LETTERS)}</linearGradient>
<path id="handle" d="{handle}"/>
<clipPath id="inside"><use href="#handle"/></clipPath>
</defs>
<rect width="{spec.width}" height="{spec.height}" fill="{BG}"/>
{rings(x, y, 15, reach, "url(#field)")}
<g class="drift">{rings(far, spec.height / 2, 16, reach, BG)}</g>
<g fill="none" stroke-linejoin="round">{contours(spec.contours)}</g>
<g clip-path="url(#inside)"><rect class="flow" x="-1300" width="{spec.width + 1400}" height="{spec.height}" fill="url(#letters)"/></g>
<path d="{about}{name}" fill="{BG}" stroke="{BG}" stroke-width="30" stroke-linejoin="round"/>
<path d="{about}" fill="{TEXT}"/>
<path d="{name}" fill="{CYAN}"/>
</svg>
'''


def main() -> None:
    faces = (
        Face("unbounded/Unbounded%5Bwght%5D.ttf", 900),
        Face("spacegrotesk/SpaceGrotesk%5Bwght%5D.ttf", 700),
        Face("spacegrotesk/SpaceGrotesk%5Bwght%5D.ttf", 500),
    )
    heroes = {
        "hero.svg": Layout(
            width=1200, height=400, handle=1010, baseline=192, contours=7, drift=1,
            name=(42, 278), about=[(" · ".join(ABOUT), 24, 320)],
        ),
        "hero-narrow.svg": Layout(
            width=600, height=390, handle=520, baseline=140, contours=6, drift=0.6,
            name=(46, 246), about=[(ABOUT[0], 30, 298), (ABOUT[1], 30, 338)],
        ),
    }
    for filename, spec in heroes.items():
        svg = render(spec, *faces)
        (ASSETS / filename).write_text(svg)
        print(f"wrote assets/{filename} ({len(svg) / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
