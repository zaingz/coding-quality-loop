"""Proofmarks: tokens, the four verdict glyphs, the logo and the wordmark.

Every brand file is drawn from this module, so there is one source for the system.
The glyph geometry matches the film's marks in media/explainer/assets/proofmarks.js:
a 24-unit box, outer edge 2..22, stroke 2.5, mitred corners, the X clipped at 5.75,
and the diamond is that frame turned 45 degrees and scaled by 11.2 / 14.14.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]  # repository root: docs/brand/src -> docs/brand -> docs -> root
FONTS = ROOT / "media" / "explainer" / "assets" / "fonts"
SANS_FILE = FONTS / "MonaSans-VF.ttf"
MONO_FILE = FONTS / "MonaspaceNeon-VF.woff2"

# ---- Tokens (media/explainer/SPEC.md, "LOOK — Proofmarks") ---------------------------------
PAPER = dict(ground="#FFFFFF", sheet="#F3F4F6", sheet2="#E9ECF0", ink="#0B0E13", ink2="#4B5563",
             ink3="#646B78", rule="#D9DDE3", blue="#1B5FC1", red="#D9363E")
GRAPHITE = dict(ground="#0B0E13", sheet="#141921", sheet2="#1A202A", ink="#E6E8EC", ink2="#A3ABB8",
                ink3="#8A93A1", rule="#2A313B", blue="#7CC4FF", red="#F87171")
# README art sits on GitHub's own page grounds. The film keeps graphite #0B0E13.
README_GROUND = {"light": "#FFFFFF", "dark": "#0D1117"}


def theme(name: str) -> dict:
    """light/dark README art: paper or graphite tokens on GitHub's exact page ground."""
    base = PAPER if name == "light" else GRAPHITE
    return dict(base, ground=README_GROUND[name])


# ---- The four verdicts --------------------------------------------------------------------
VERDICTS = [  # key, report word, character, code point
    ("sup", "supported", "\u25A0", "U+25A0"),
    ("con", "contradicted", "\u22A0", "U+22A0"),
    ("unk", "unknown", "\u25A1", "U+25A1"),
    ("dec", "decision needed", "\u25C7", "U+25C7"),
]
KEY = {word: key for key, word, _, _ in VERDICTS}

# ---- Glyph masters on the 24-unit grid ------------------------------------------------------
SW = 2.5                                     # stroke
OUTER, INNER = 2.0, 2.0 + SW                 # frame outer edge 2..22, inner edge 4.5..19.5
XI = OUTER + SW + SW / 2                     # 5.75: the X stops half a stroke inside the frame
HALF = SW / 2 * math.sqrt(2)                 # a diagonal stroke's half-width along an axis
TURN = 11.2 / (10 * math.sqrt(2))            # proofmarks.js DIAMOND_SCALE
CENTRE_LINE = (12 - 3.25) * math.sqrt(2) * TURN   # 9.8: vertex of the turned frame's centre line


def _f(v: float) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".")


def _poly(points) -> str:
    return "M" + "L".join(f"{_f(x)} {_f(y)}" for x, y in points) + "Z"


def _square(a: float, b: float) -> str:
    return _poly([(a, a), (b, a), (b, b), (a, b)])


def _diamond(r: float, c: float = 12.0) -> str:
    return _poly([(c, c - r), (c + r, c), (c, c + r), (c - r, c)])


def _x_strokes() -> list[str]:
    a, b, d = XI, 24 - XI, HALF
    return [_poly([(a, a), (a + d, a), (b, b - d), (b, b), (b - d, b), (a, a + d)]),
            _poly([(b, a), (b, a + d), (a + d, b), (a, b), (a, b - d), (b - d, a)])]


FRAME = _square(OUTER, 24 - OUTER) + _square(INNER, 24 - INNER)            # even-odd ring
DIAMOND = _diamond(CENTRE_LINE + HALF) + _diamond(CENTRE_LINE - HALF)      # even-odd ring
SOLID = _square(OUTER, 24 - OUTER)


def glyph_parts(key: str) -> list[tuple[str, str]]:
    """(colour role, path) pairs on the 24-unit grid. Rings use fill-rule even-odd."""
    if key == "sup":
        return [("ink", SOLID)]
    if key == "unk":
        return [("ink", FRAME)]
    if key == "con":
        return [("red", FRAME)] + [("red", p) for p in _x_strokes()]
    if key == "dec":
        return [("blue", DIAMOND)]
    raise KeyError(key)


def glyph_paths(key: str, colours: dict, dx: float = 0, dy: float = 0, tag: bool = False) -> str:
    move = f' transform="translate({_f(dx)} {_f(dy)})"' if (dx or dy) else ""
    mark = f' data-glyph="{key}"' if tag else ""
    body = "".join(f'<path fill="{colours[role]}" fill-rule="evenodd" d="{d}"/>' for role, d in glyph_parts(key))
    return f"<g{mark}{move}>{body}</g>"


def glyph(key: str, size: float, t: dict) -> str:
    """One verdict glyph as inline SVG. data-glyph lets the checks find where red and blue may sit."""
    return (f'<svg class="g" data-glyph="{key}" width="{_f(size)}" height="{_f(size)}" viewBox="0 0 24 24" '
            f'aria-hidden="true">{glyph_paths(key, t)}</svg>')


# ---- The logo: a 2 x 2 key read in report order ------------------------------------------------
CELL = 24 - 2 * OUTER                  # 20: a cell is the glyph's outer square
GAP = CELL * 2 / 7                     # 0.286 c
SPAN = 2 * CELL + GAP                  # 45.714: the four squares' box
PAD = 2.0                              # room for the diamond's optical overshoot (1.57)
MARK_BOX = SPAN + 2 * PAD
LOGO = [("sup", 0, 0), ("con", 1, 0), ("unk", 0, 1), ("dec", 1, 1)]


def logo_colours(t: dict) -> dict:
    """The logo is ink and one blue diamond. Its struck mark stays ink, never red."""
    return dict(ink=t["ink"], red=t["ink"], blue=t["blue"])


def mark_body(t: dict, gap: float = GAP) -> str:
    """The vector mark in a coordinate box from 0 to 2 CELL + gap (squares), overshoot outside it."""
    c = logo_colours(t)
    return "".join(glyph_paths(k, c, col * (CELL + gap) - OUTER, row * (CELL + gap) - OUTER, tag=k == "dec")
                   for k, col, row in LOGO)


# ---- Hand-hinted pixel cuts ---------------------------------------------------------------------
# 16 px: 7 px cells, 2 px gap (2/7 = 0.286 c). 24 px: 10 px cells, 3 px gap (0.3 c); its squares
# fill 0..22 and the last pixel row and column stay empty. Both use 1 px strokes and a stepped
# diamond. As in the master, the X stops short of the frame: an X inside a 1 px clear ring.
CUTS = {16: (7, 2), 24: (10, 3)}


def pixels(size: int = 16) -> list[tuple[int, int, str]]:
    n, gap = CUTS[size]
    far, mid = n - 1, n - 1 if n % 2 else n        # odd cells get one-pixel tips, even cells two
    px = []
    for y in range(n):
        for x in range(n):
            edge = x in (0, far) or y in (0, far)
            px.append((x, y, "ink"))                                                  # supported
            if edge or (2 <= x <= far - 2 and 2 <= y <= far - 2 and (x == y or x == far - y)):
                px.append((n + gap + x, y, "ink"))                                    # contradicted
            if edge:
                px.append((x, n + gap + y, "ink"))                                    # unknown
            if abs(2 * x - far) + abs(2 * y - far) == mid:
                px.append((n + gap + x, n + gap + y, "blue"))                         # decision needed
    return px


def pixels16() -> list[tuple[int, int, str]]:
    return pixels(16)


def pixel_path(role: str, size: int = 16) -> str:
    """Merge one colour's pixels into horizontal runs: a short, crisp path."""
    rows: dict[int, list[int]] = {}
    for x, y, r in pixels(size):
        if r == role:
            rows.setdefault(y, []).append(x)
    out = []
    for y in sorted(rows):
        xs = sorted(rows[y])
        start = prev = xs[0]
        for x in xs[1:] + [None]:
            if x is not None and x == prev + 1:
                prev = x
                continue
            out.append(f"M{start} {y}h{prev - start + 1}v1h{-(prev - start + 1)}z")
            if x is not None:
                start = prev = x
    return "".join(out)


# ---- The wordmark: Mona Sans 720, set once, converted to outlines ------------------------------
WORDMARK = dict(text="Coding Quality Loop", wght=720, wdth=100, opsz=72, tracking=-0.018)
WORDMARK_FILE = HERE / "wordmark.json"   # committed, so builds and checks need no fontTools


def _sha256(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _kerning(font) -> dict:
    """Pair kerning from the instanced font's GPOS 'kern' feature (formats 1 and 2)."""
    gpos = font["GPOS"].table
    wanted = sorted({i for fr in gpos.FeatureList.FeatureRecord if fr.FeatureTag == "kern"
                     for i in fr.Feature.LookupListIndex})
    by_lookup: dict[int, list] = {}
    for i in wanted:
        subtables = [getattr(st, "ExtSubTable", st) for st in gpos.LookupList.Lookup[i].SubTable]
        pairs = [st for st in subtables if type(st).__name__ == "PairPos"]
        if pairs:
            by_lookup[i] = pairs

    def value(left: str, right: str) -> float:
        total = 0.0
        for subtables in by_lookup.values():
            for st in subtables:
                cov = st.Coverage.glyphs
                if left not in cov:
                    continue
                if st.Format == 1:
                    pairs = st.PairSet[cov.index(left)].PairValueRecord
                    hit = next((p for p in pairs if p.SecondGlyph == right), None)
                    if hit is None:
                        continue
                    total += getattr(hit.Value1, "XAdvance", 0) or 0
                    break
                c1 = st.ClassDef1.classDefs.get(left, 0)
                c2 = st.ClassDef2.classDefs.get(right, 0)
                total += getattr(st.Class1Record[c1].Class2Record[c2].Value1, "XAdvance", 0) or 0
                break
        return total

    return value


def outline_wordmark() -> dict:
    """Set the name in Mona Sans and return its outlines. The only code that needs fontTools:
    `uv run --no-project --with fonttools python3 docs/brand/src/build.py --wordmark`."""
    try:
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.pens.transformPen import TransformPen
        from fontTools.ttLib import TTFont
        from fontTools.varLib import instancer
    except ImportError as exc:  # pragma: no cover - environment guard
        raise SystemExit("--wordmark needs fontTools: uv run --no-project --with fonttools "
                         "python3 docs/brand/src/build.py --wordmark") from exc

    w = WORDMARK
    font = instancer.instantiateVariableFont(TTFont(SANS_FILE),
                                             {"wght": w["wght"], "wdth": w["wdth"], "opsz": w["opsz"]})
    upm = font["head"].unitsPerEm
    cmap, glyphs, hmtx = font.getBestCmap(), font.getGlyphSet(), font["hmtx"]
    names = [cmap[ord(ch)] for ch in w["text"]]
    kern = _kerning(font)
    pen, bounds = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip(".")), BoundsPen(glyphs)
    x = 0.0
    for i, name in enumerate(names):
        glyphs[name].draw(TransformPen(pen, (1, 0, 0, -1, x, 0)))
        glyphs[name].draw(TransformPen(bounds, (1, 0, 0, -1, x, 0)))
        x += hmtx[name][0] + w["tracking"] * upm
        if i + 1 < len(names):
            x += kern(name, names[i + 1])
    return dict(settings=dict(w), font=SANS_FILE.relative_to(ROOT).as_posix(), font_sha256=_sha256(SANS_FILE),
                upm=upm, cap=font["OS/2"].sCapHeight, advance=x, ink=list(bounds.bounds), d=pen.getCommands())


def write_wordmark() -> None:
    import json
    WORDMARK_FILE.write_text(json.dumps(outline_wordmark(), indent=1) + "\n")
    wordmark.cache_clear()


@lru_cache(maxsize=1)
def wordmark() -> dict:
    """Outlines of the name in font units (1000 per em), baseline at y 0, y pointing down."""
    import json
    if not WORDMARK_FILE.exists():
        raise SystemExit(f"{WORDMARK_FILE.name} is missing: uv run --no-project --with fonttools "
                         "python3 docs/brand/src/build.py --wordmark")
    wm = json.loads(WORDMARK_FILE.read_text())
    return dict(wm, ink=tuple(wm["ink"]))


def lockup_geometry() -> dict:
    """Mark beside the name, in font units. The squares' box is 0.86 em tall and centred on the
    cap band, so it overshoots the capitals evenly above and below."""
    wm = wordmark()
    em = wm["upm"]
    box = 0.86 * em
    scale = box / SPAN
    top = -wm["cap"] / 2 - box / 2
    gap = 0.32 * em
    text_x = box + gap - wm["ink"][0]
    pad = 0.12 * em
    over = PAD * scale
    x0, y0 = -over - pad, min(top - over, wm["ink"][1]) - pad
    x1 = text_x + wm["ink"][2] + pad
    y1 = max(top + box + over, wm["ink"][3]) + pad
    return dict(scale=scale, top=top, text_x=text_x, view=(x0, y0, x1 - x0, y1 - y0),
                diamond=(scale * (CELL + GAP) - over, top + scale * (CELL + GAP) - over, box + over, top + box + over))


def lockup_svg(t: dict, width: float | None = None, title: str = "Coding Quality Loop") -> str:
    g, wm = lockup_geometry(), wordmark()
    vx, vy, vw, vh = g["view"]
    size = f' width="{_f(width)}" height="{_f(width * vh / vw)}"' if width else ""
    head = f"<title>{title}</title>" if title else ""
    label = f'role="img" aria-label="{title}"' if title else 'aria-hidden="true"'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_f(vx)} {_f(vy)} {_f(vw)} {_f(vh)}"{size} '
            f'{label}>{head}'
            f'<g transform="translate(0 {_f(g["top"])}) scale({_f(g["scale"])})">{mark_body(t)}</g>'
            f'<path fill="{t["ink"]}" transform="translate({_f(g["text_x"])} 0)" d="{wm["d"]}"/></svg>')


def mark_svg(t: dict, size: int = 512, title: str = "Coding Quality Loop") -> str:
    head = f"<title>{title}</title>" if title else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_f(-PAD)} {_f(-PAD)} {_f(MARK_BOX)} {_f(MARK_BOX)}" '
            f'width="{size}" height="{size}" role="img" aria-label="{title}">{head}{mark_body(t)}</svg>')


def lockup_px(t: dict, cell: int = 32, title: str = "") -> tuple[str, dict]:
    """The lockup drawn in output pixels, hinted for README art at 2x. A cell is `cell` px, the
    stroke cell / 8 px and the gap rounded to an even number of pixels, so every square edge
    lands on a whole pixel at 2x and, placed at even coordinates, at 1x too. The name keeps the
    master's proportions: the squares' box is 0.86 em, centred on the capitals, 0.32 em away.
    Returns the SVG and the squares' box inside it, for the check that it sits on even pixels."""
    wm = wordmark()
    k = cell / CELL                                   # px per glyph unit
    gap = 2 * round(GAP * k / 2)                      # 9.14 -> 10 at a 32 px cell
    box = 2 * cell + gap
    s = box / 0.86 / wm["upm"]                        # px per font unit
    over = math.ceil(PAD * k)                         # the diamond's overshoot below the squares
    base = box / 2 + wm["cap"] * s / 2                # baseline, measured from the squares' top
    oy = max(0, math.ceil(-(base + wm["ink"][1] * s)))
    oy += oy % 2
    text_x = box + 0.32 * box / 0.86 - wm["ink"][0] * s
    w = math.ceil(text_x + wm["ink"][2] * s) + 2
    h = math.ceil(max(oy + box + over, oy + base + wm["ink"][3] * s)) + 2
    head = f"<title>{title}</title>" if title else ""
    label = f'role="img" aria-label="{title}"' if title else 'aria-hidden="true"'
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" {label}>{head}'
           f'<g data-mark transform="translate(0 {oy}) scale({_f(k)})">{mark_body(t, gap / k)}</g>'
           f'<path fill="{t["ink"]}" transform="translate({_f(text_x)} {_f(oy + base)}) scale({s:.6f})" '
           f'd="{wm["d"]}"/></svg>')
    return svg, dict(width=w, height=h, mark=(0, oy, box, oy + box), cell=cell, gap=gap)


def mark24_svg(t: dict = PAPER) -> str:
    """Hand-hinted 24 px cut, for 24 px (or 48 px) only. Transparent, for light grounds."""
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" '
            'shape-rendering="crispEdges" role="img" aria-label="Coding Quality Loop">'
            '<title>Coding Quality Loop</title>'
            f'<path fill="{t["ink"]}" d="{pixel_path("ink", 24)}"/>'
            f'<path fill="{t["blue"]}" d="{pixel_path("blue", 24)}"/></svg>')


def favicon_svg() -> str:
    """16 px hinted cut on an opaque paper tile, so it reads on light and dark tabs alike.
    No colour-scheme switch: that follows the system theme, not the tab's colour."""
    p = PAPER
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="16" height="16" '
            'shape-rendering="crispEdges" role="img" aria-label="Coding Quality Loop">'
            f'<title>Coding Quality Loop</title><rect width="16" height="16" fill="{p["ground"]}"/>'
            f'<path fill="{p["ink"]}" d="{pixel_path("ink")}"/>'
            f'<path fill="{p["blue"]}" d="{pixel_path("blue")}"/></svg>')
