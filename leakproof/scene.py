"""The demo game scene: shared background plus 32 spots, each with two visibly
different versions (A and B). Every version is a small SVG fragment drawn inside
its own 100 x 105 cell, padded to the same length before encryption."""

from __future__ import annotations

import html
import re

N_SPOTS = 32
COLS, CELL_W, CELL_H, TOP = 8, 100, 105, 92
PAD = 700  # every fragment is padded to exactly this many bytes

_COLORS = {"red": "#d62828", "blue": "#1d4ed8", "green": "#15803d", "orange": "#ea580c", "black": "#111827",
           "white": "#f9fafb", "yellow": "#eab308", "purple": "#7e22ce", "grey": "#6b7280", "pink": "#db2777"}


def _mug(c):
    return (f'<rect x="32" y="36" width="34" height="40" rx="5" fill="{_COLORS[c]}" stroke="#111" stroke-width="2"/>'
            f'<path d="M66 46 q14 0 14 12 q0 12 -14 12" fill="none" stroke="#111" stroke-width="4"/>')


def _sign(word):
    return (f'<rect x="12" y="38" width="76" height="30" rx="4" fill="#fde68a" stroke="#92400e" stroke-width="2"/>'
            f'<text x="50" y="59" font-size="15" font-weight="700" text-anchor="middle" font-family="Arial" fill="#111">{word}</text>'
            f'<rect x="47" y="68" width="6" height="18" fill="#92400e"/>')


def _clock(hour):
    import math
    a = math.radians(hour * 30 - 90)
    hx, hy = 50 + 14 * math.cos(a), 58 + 14 * math.sin(a)
    return (f'<circle cx="50" cy="58" r="24" fill="#fff" stroke="#111" stroke-width="3"/>'
            f'<line x1="50" y1="58" x2="50" y2="40" stroke="#111" stroke-width="2"/>'
            f'<line x1="50" y1="58" x2="{hx:.1f}" y2="{hy:.1f}" stroke="#d62828" stroke-width="4" stroke-linecap="round"/>')


def _flag(orientation, c):
    stripes = ('<rect x="30" y="34" width="44" height="10" fill="{c}"/><rect x="30" y="54" width="44" height="10" fill="{c}"/>'
               if orientation == "horizontal" else
               '<rect x="34" y="34" width="10" height="30" fill="{c}"/><rect x="56" y="34" width="10" height="30" fill="{c}"/>')
    return (f'<rect x="26" y="30" width="3" height="56" fill="#444"/><rect x="30" y="34" width="44" height="30" fill="#fff" stroke="#111"/>'
            + stripes.format(c=_COLORS[c]))


def _lamp(state):
    glow = '<circle cx="50" cy="46" r="26" fill="#fde047" opacity="0.55"/>' if state == "on" else ""
    bulb = "#facc15" if state == "on" else "#9ca3af"
    return (glow + f'<path d="M34 54 L66 54 L58 32 L42 32 Z" fill="{bulb}" stroke="#111" stroke-width="2"/>'
            '<rect x="47" y="54" width="6" height="24" fill="#111"/><rect x="36" y="78" width="28" height="5" fill="#111"/>')


def _book(c):
    return (f'<rect x="30" y="30" width="40" height="52" rx="3" fill="{_COLORS[c]}" stroke="#111" stroke-width="2"/>'
            '<rect x="36" y="38" width="28" height="6" fill="#fff" opacity="0.8"/>')


def _cat(c):
    fill = _COLORS[c]
    return (f'<ellipse cx="50" cy="66" rx="22" ry="14" fill="{fill}" stroke="#111" stroke-width="2"/>'
            f'<circle cx="50" cy="44" r="13" fill="{fill}" stroke="#111" stroke-width="2"/>'
            f'<path d="M39 37 L41 25 L48 33 Z M61 37 L59 25 L52 33 Z" fill="{fill}" stroke="#111" stroke-width="2"/>')


def _tag(n):
    return (f'<circle cx="50" cy="56" r="24" fill="#e0f2fe" stroke="#0c4a6e" stroke-width="3"/>'
            f'<text x="50" y="66" font-size="28" font-weight="700" text-anchor="middle" font-family="Arial" fill="#0c4a6e">{n}</text>')


# (kind, [(label A, label B, fragment A, fragment B) x 4 rows])
def _catalogue():
    rows = []
    mugs = [("red", "blue"), ("green", "orange"), ("black", "white"), ("yellow", "purple")]
    words = [("LEAVE", "GO"), ("LEFT", "RIGHT"), ("OPEN", "SHUT"), ("NORTH", "SOUTH")]
    hours = [(3, 9), (12, 6), (1, 7), (10, 4)]
    flags = [("red", "red"), ("blue", "blue"), ("green", "green"), ("orange", "orange")]
    books = [("green", "purple"), ("red", "blue"), ("yellow", "black"), ("pink", "grey")]
    cats = [("black", "white"), ("orange", "grey"), ("white", "orange"), ("grey", "black")]
    tags = [("7", "4"), ("2", "5"), ("8", "3"), ("1", "9")]
    for r in range(4):
        rows += [
            (f"mug: {mugs[r][0]}", f"mug: {mugs[r][1]}", _mug(mugs[r][0]), _mug(mugs[r][1])),
            (f"sign: {words[r][0]}", f"sign: {words[r][1]}", _sign(words[r][0]), _sign(words[r][1])),
            (f"clock: {hours[r][0]} o'clock", f"clock: {hours[r][1]} o'clock", _clock(hours[r][0]), _clock(hours[r][1])),
            (f"flag: horizontal {flags[r][0]}", f"flag: vertical {flags[r][0]}", _flag("horizontal", flags[r][0]), _flag("vertical", flags[r][0])),
            ("lamp: on", "lamp: off", _lamp("on"), _lamp("off")) if r % 2 == 0 else ("lamp: off", "lamp: on", _lamp("off"), _lamp("on")),
            (f"book: {books[r][0]}", f"book: {books[r][1]}", _book(books[r][0]), _book(books[r][1])),
            (f"cat: {cats[r][0]}", f"cat: {cats[r][1]}", _cat(cats[r][0]), _cat(cats[r][1])),
            (f"tag: {tags[r][0]}", f"tag: {tags[r][1]}", _tag(tags[r][0]), _tag(tags[r][1])),
        ]
    return rows


CATALOGUE = _catalogue()
assert len(CATALOGUE) == N_SPOTS


def pad(fragment: str) -> bytes:
    raw = fragment.encode()
    if len(raw) > PAD:
        raise ValueError("fragment too long")
    return raw + b" " * (PAD - len(raw))  # equal length: ciphertext size reveals nothing


def shared_content(title: str) -> bytes:
    """The part every tester sees: frame, title, spot numbers."""
    t = html.escape(title)
    cells = []
    for i in range(N_SPOTS):
        x, y = (i % COLS) * CELL_W + 20, (i // COLS) * CELL_H + TOP
        cells.append(f'<rect x="{x + 3}" y="{y + 3}" width="{CELL_W - 6}" height="{CELL_H - 6}" rx="8" fill="#eef3ff" stroke="#00f0ff" stroke-opacity="0.55"/>'
                     f'<text x="{x + 10}" y="{y + 20}" font-size="11" font-family="Arial" fill="#8a3ff2">#{i + 1}</text>')
    svg = (f'<rect width="840" height="530" fill="#0b1024"/><rect x="0" y="0" width="840" height="70" fill="#05060d"/>'
           f'<rect x="0" y="68" width="840" height="2" fill="#ff2bd6"/>'
           f'<text x="20" y="32" font-size="20" font-weight="700" font-family="Consolas, monospace" fill="#00f0ff">{t}</text>'
           f'<text x="20" y="56" font-size="12" font-family="Consolas, monospace" fill="#ff2bd6">CONFIDENTIAL PRE-RELEASE BUILD // DO NOT SHARE</text>'
           + "".join(cells))
    return svg.encode()


def render(shared: bytes, fragments: dict[int, bytes], covered: set[int] = frozenset(), tilt: float = 0.0) -> str:
    """Assemble the scene. `covered` spots are hidden (as if a thumb or the crop hid them in a photo)."""
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 530" width="840" height="530">',
             f'<g transform="rotate({tilt} 420 265)">', shared.decode()]
    for i in range(N_SPOTS):
        x, y = (i % COLS) * CELL_W + 20, (i // COLS) * CELL_H + TOP
        if i in covered:
            parts.append(f'<g id="spot-{i + 1}" transform="translate({x},{y})"><rect x="3" y="3" width="{CELL_W - 6}" height="{CELL_H - 6}" rx="8" fill="#1b1f3b" stroke="#ff2bd6"/>'
                         f'<text x="50" y="58" font-size="11" text-anchor="middle" font-family="Arial" fill="#ff2bd6">not visible</text></g>')
        elif i in fragments:
            parts.append(f'<g id="spot-{i + 1}" transform="translate({x},{y})">{fragments[i].decode().rstrip()}</g>')
    parts.append("</g></svg>")
    return "".join(parts)


def spot_contents(svg: str) -> dict[int, str]:
    """Pull each visible spot's drawing out of a leaked SVG (demo stand-in for reading a photo)."""
    out = {}
    for m in re.finditer(r'<g id="spot-(\d+)" transform="translate\([^)]*\)">(.*?)</g>(?=<g id="spot-|</g></svg>)', svg, re.S):
        body = m.group(2)
        if "not visible" not in body:
            out[int(m.group(1)) - 1] = body.strip()
    return out
