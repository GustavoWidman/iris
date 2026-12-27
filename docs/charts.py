"""Draws the two color charts. Needs a C++ compiler and nothing else. Run from anywhere:

    python3 docs/charts.py [folder]

What the strip looked like comes from the table in docs/color.md. What the correction sends
comes from the firmware's own code, through tools/show-color-profile.cpp.
Writes {looks,correction}-{light,dark}.svg to docs/img, or to the folder.
"""

import csv
from html import escape
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else DOCS / "img"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"
THEMES = {
    "light": {
        "ink": "#1f2328",
        "muted": "#59636e",
        "line": "#d1d9e0",
        "track": "#e4e8ec",
        "channels": ("#c22f2f", "#2a9d6a", "#2f6fdb"),
    },
    "dark": {
        "ink": "#f0f6fc",
        "muted": "#9198a1",
        "line": "#3d444d",
        "track": "#262c34",
        "channels": ("#d5413c", "#45b483", "#5a8bea"),
    },
}
WIDTH = 600
LOOKS = [(128, 0, 0), (128, 0, 1), (128, 8, 0), (120, 18, 0), (128, 16, 4), (0, 0, 1)]
LEVEL = 128
CORRECTED = ["red", "orange", "yellow", "white", "magenta", "cyan"]


def text(x, y, content, color, weight=400, font=SANS, size=14, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" fill="{color}" font-family="{font}" font-size="{size}"'
        f' font-weight="{weight}" text-anchor="{anchor}">{escape(content)}</text>'
    )


def swatch(x, y, width, height, rgb, line):
    return (
        f'<rect x="{x + 0.5}" y="{y + 0.5}" width="{width - 1}" height="{height - 1}" rx="4"'
        f' fill="rgb{rgb}" stroke="{line}"/>'
    )


def write(name, theme, height, spoken, parts):
    path = OUT / f"{name}-{theme}.svg"
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}"'
        f' viewBox="0 0 {WIDTH} {height}" role="img"><title>{escape(spoken)}</title>'
        + "".join(parts)
        + "</svg>\n"
    )


def observed():
    """What each exact color looked like, from the table in docs/color.md."""
    rows = re.findall(
        r"^\| `\((\d+),(\d+),(\d+)\)` \| ([^|]+) \|$", (DOCS / "color.md").read_text(), re.M
    )
    return {tuple(map(int, row[:3])): row[3].split(",")[0].strip() for row in rows}


def corrected():
    """What the firmware sends with the correction on, as {name: (asked, sent)}."""
    with tempfile.TemporaryDirectory() as temporary:
        report = Path(temporary) / "report"
        source = ROOT / "tools/show-color-profile.cpp"
        subprocess.run(
            [os.environ.get("CXX", "c++"), "-std=c++17", source, "-o", report], check=True
        )
        lines = subprocess.run([report], check=True, capture_output=True, text=True).stdout
    found = {}
    for row in csv.reader(lines.splitlines()[1:]):
        numbers = tuple(map(int, row[1:]))
        if max(numbers[:3]) == LEVEL:
            found[row[0].removesuffix("_source")] = (numbers[:3], numbers[3:])
    return found


def looks(theme, ink):
    words, row, top = observed(), 40, 32
    parts = [
        text(0, 18, "the numbers", ink["muted"]),
        text(150, 18, "on a screen", ink["muted"]),
        text(340, 18, "on the strip", ink["muted"]),
    ]
    for line, rgb in enumerate(LOOKS):
        y = top + line * row
        parts += [
            text(0, y + 21, ", ".join(map(str, rgb)), ink["ink"], font=MONO),
            swatch(150, y, 160, row - 8, rgb, ink["line"]),
            text(340, y + 21, words[rgb], ink["ink"], 600),
        ]
    spoken = "; ".join(f"{rgb}: {words[rgb]} on the strip" for rgb in LOOKS)
    write("looks", theme, top + row * len(LOOKS), spoken, parts)


def correction(theme, ink):
    rows, row, top = corrected(), 40, 56
    left, gap, bar = 176, 142, 88
    parts = [
        text(0, 18, "home asks for", ink["muted"]),
        text(left, 18, "iris sends", ink["muted"]),
        f'<rect x="{WIDTH - 232}" y="7" width="26" height="12" rx="3" fill="{ink["track"]}"/>',
        text(WIDTH - 200, 18, "what was asked for, in grey", ink["muted"], size=13),
    ]
    for channel, name in enumerate(("red", "green", "blue")):
        parts.append(text(left + channel * gap, 44, name, ink["muted"], size=13))
    for line, name in enumerate(CORRECTED):
        asked, sent = rows[name]
        y = top + line * row
        parts += [
            swatch(0, y, 40, row - 12, asked, ink["line"]),
            text(52, y + 19, name, ink["ink"]),
        ]
        for channel in range(3):
            x = left + channel * gap
            for value, color in (
                (asked[channel], ink["track"]),
                (sent[channel], ink["channels"][channel]),
            ):
                if value:
                    width = max(2, bar * value / LEVEL)
                    parts.append(
                        f'<rect x="{x}" y="{y + 8}" width="{width:.1f}" height="12"'
                        f' rx="{min(3, width / 2):.1f}" fill="{color}"/>'
                    )
            parts.append(
                text(x + bar + 8, y + 19, str(sent[channel]), ink["ink"], font=MONO, size=13)
            )
    spoken = "; ".join(f"{name} {rows[name][0]} is sent as {rows[name][1]}" for name in CORRECTED)
    write("correction", theme, top + row * len(CORRECTED) - 8, spoken, parts)


OUT.mkdir(exist_ok=True)
for name, colors in THEMES.items():
    looks(name, colors)
    correction(name, colors)
