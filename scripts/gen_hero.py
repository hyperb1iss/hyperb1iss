# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Generate the profile hero: a year of contributions as an LED wall.

One gradient sweeps across the whole canvas, and a mask decides what it lights:
the wordmark at full brightness, and one LED per day at a brightness set by that
day's contribution count. Today is the blinking cursor, so the picture only
changes once a day.

The counts come from the public calendar GitHub shows under the README, not from
GraphQL, whose totals depend on what the calling token is allowed to see.

GitHub serves README SVGs as <img>: CSS animation and embedded fonts work,
scripts and external resources do not. Run with `uv run scripts/gen_hero.py`.
"""

from __future__ import annotations

import re
import sys
import urllib.request
from base64 import b64encode
from datetime import date, timedelta
from pathlib import Path

OWNER = "hyperb1iss"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
CALENDAR = f"https://github.com/users/{OWNER}/contributions"

# SilkCircuit Neon
BG = "#0a0812"
UNLIT = "#1a162a"
PURPLE = "#e135ff"
CORAL = "#ff6ac1"
CYAN = "#80ffea"
INDIGO = "#7a4dff"
TEXT = "#f8f8f2"
MUTED = "#a99fd0"

CELL, PITCH = 18, 22


def fetch_days() -> dict[date, int]:
    req = urllib.request.Request(
        CALENDAR,
        headers={"X-Requested-With": "XMLHttpRequest", "User-Agent": f"{OWNER}-profile-builder"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        html = resp.read().decode()

    dates = {}
    for cell in re.findall(r"<td\b[^>]*\bdata-date=[^>]*>", html):
        day = re.search(r'data-date="([\d-]+)"', cell)
        ref = re.search(r'\bid="([\w-]+)"', cell)
        if day and ref:
            dates[ref[1]] = date.fromisoformat(day[1])

    days = {}
    for ref, count in re.findall(r'<tool-tip\b[^>]*\bfor="([\w-]+)"[^>]*>\s*([\d,]+|No) contribution', html):
        if ref in dates:
            days[dates[ref]] = 0 if count == "No" else int(count.replace(",", ""))

    if len(days) < 360:
        sys.exit(f"parsed {len(days)} days from {CALENDAR}; the calendar markup has changed")
    return days


def font_face(weight: int, name: str) -> str:
    data = b64encode((ASSETS / f"fonts/jetbrains-mono-{name}.subset.woff2").read_bytes()).decode()
    return (
        f'@font-face{{font-family:"JBM";font-weight:{weight};'
        f'src:url(data:font/woff2;base64,{data}) format("woff2")}}'
    )


def wall(days: dict[date, int], weeks: int, x0: int, y0: int) -> tuple[str, str, str]:
    """Return the unlit panel, the mask that lights it, and today's cursor."""
    today = max(days)
    sunday = today - timedelta(days=(today.weekday() + 1) % 7)
    start = sunday - timedelta(weeks=weeks - 1)
    busy = sorted(days.values())[int(len(days) * 0.95)] or 1

    lit, cursor = [], ""
    for i in range(weeks * 7):
        day = start + timedelta(days=i)
        x, y = x0 + i // 7 * PITCH, y0 + i % 7 * PITCH
        if day == today:
            cursor = f'<rect class="cursor" x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3"/>'
        elif count := days.get(day, 0):
            level = 0.4 + 0.6 * min(1, count / busy) ** 0.6
            lit.append(f'<use href="#led" x="{x}" y="{y}" opacity="{level:.2f}"/>')

    panel = (
        f'<rect x="{x0}" y="{y0}" width="{weeks * PITCH}" height="{7 * PITCH}" fill="url(#panel)"/>'
    )
    return panel, "".join(lit), cursor


def render(days: dict[date, int], *, width: int, weeks: int, size: int, lines: list[str], text: int, note: str = "") -> str:
    margin = (width - (weeks * PITCH - (PITCH - CELL))) // 2
    base = margin + round(size * 0.86)
    leading = round(text * 1.45)
    first = base + round(text * 2.1)
    top = first + leading * (len(lines) - 1) + round(text * 1.5)
    height = top + 7 * PITCH - (PITCH - CELL) + margin
    panel, lit, cursor = wall(days, weeks, margin, top)
    tagline = "".join(
        f'<text class="tag" x="{margin}" y="{first + i * leading}">{line}</text>'
        for i, line in enumerate(lines)
    )
    # Coral and cyan are near-complements and turn grey where they meet, so the
    # loop always travels between them through purple and indigo.
    loop = [PURPLE, CORAL, PURPLE, INDIGO, CYAN, INDIGO, PURPLE]
    stops = "".join(
        f'<stop offset="{i / (len(loop) - 1):.3f}" stop-color="{c}"/>' for i, c in enumerate(loop)
    )
    span = 1200
    caption = (
        f'<text class="note" x="{width - margin}" y="{first}">{note}</text>' if note else ""
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="title desc">
<title id="title">hyperb1iss</title>
<desc id="desc">Stefanie Jane, creative technologist and open-source maker. The wall of lights is a year of GitHub contributions, one light per day.</desc>
<defs>
<style>
{font_face(700, "bold")}
{font_face(400, "regular")}
text{{font-family:"JBM","JetBrains Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}}
.name{{font-weight:700;font-size:{size}px;letter-spacing:{-size * 0.035:.1f}px}}
.tag{{font-size:{text}px;fill:{TEXT}}}
.note{{font-size:19px;fill:{MUTED};text-anchor:end}}
.cursor{{fill:{TEXT}}}
@media (prefers-reduced-motion:no-preference){{
  .sweep{{animation:sweep 14s linear infinite}}
  .wave{{animation:sweep 8s linear infinite}}
  .cursor{{animation:blink 1.1s steps(2,jump-none) infinite}}
}}
@keyframes sweep{{to{{transform:translateX({span}px)}}}}
@keyframes blink{{to{{opacity:.15}}}}
</style>
<linearGradient id="silk" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{span * 0.9:.0f}" y2="{span * 0.3:.0f}" spreadMethod="repeat">
{stops}
</linearGradient>
<linearGradient id="veil" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{span * 0.45:.0f}" y2="{span * -0.15:.0f}" spreadMethod="repeat"><stop offset="0" stop-color="{BG}" stop-opacity=".2"/><stop offset=".55" stop-color="{BG}" stop-opacity=".2"/><stop offset=".8" stop-color="{BG}" stop-opacity="0"/><stop offset="1" stop-color="{BG}" stop-opacity=".2"/></linearGradient>
<rect id="led" width="{CELL}" height="{CELL}" rx="3" fill="#fff"/>
<pattern id="panel" x="{margin}" y="{top}" width="{PITCH}" height="{PITCH}" patternUnits="userSpaceOnUse"><rect width="{CELL}" height="{CELL}" rx="3" fill="{UNLIT}"/></pattern>
<mask id="lights" maskUnits="userSpaceOnUse" x="0" y="0" width="{width}" height="{height}"><text class="name" x="{margin - round(size * 0.06)}" y="{base}" fill="#fff">hyperb1iss</text>{lit}</mask>
</defs>
<rect width="{width}" height="{height}" fill="{BG}"/>
{panel}
<g mask="url(#lights)"><rect class="sweep" x="{-span * 2}" width="{width + span * 3}" height="{height}" fill="url(#silk)"/><rect class="wave" x="{-span * 2}" y="{top}" width="{width + span * 3}" height="{height - top}" fill="url(#veil)"/></g>
{cursor}
{tagline}{caption}
</svg>
'''


def main() -> None:
    days = fetch_days()
    heroes = {
        "hero.svg": render(
            days, width=1200, weeks=53, size=132, text=27,
            lines=["creative technologist · open-source maker"],
            note="one light per day · today blinking",
        ),
        "hero-narrow.svg": render(
            days, width=600, weeks=26, size=98, text=27,
            lines=["creative technologist", "open-source maker"],
        ),
    }
    for name, svg in heroes.items():
        (ASSETS / name).write_text(svg)
        print(f"wrote assets/{name} ({len(svg) / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
