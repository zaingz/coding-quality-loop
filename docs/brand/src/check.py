"""Checks for the Proofmarks files. build.py runs them; each returns readable failures.

What they hold true:
- The committed pictures are current: each page's hash and each PNG's hash match manifest.json,
  every SVG file matches what the source writes, and wordmark.json matches its font and settings.
- Every drawn verdict is the report's: each mark's revision, promise and state are compared with
  the report parsed here on its own, and the pixels at its centre and edge must look like that mark.
- Monospace is verbatim: every mono string, and every element marked data-v, appears word for
  word in the real report, README.md or docs/outcomes.md.
- The explainer art (orchestrator, loop, gates) says only what the repo says: every text node is
  word for word from docs/guide.md, hosts/claude-code/installed-skill.md, references/agentic-orchestration.md or the helper
  scripts (a first letter may change case), and its mono strings are verbatim from those files.
- On the gates art each gate's mark matches its word (PASS is ■, FAIL is ⊠, in the pixels too),
  and the overall result is FAIL exactly when a gate fails.
- Nothing meant to be read is under 30 px at 2x, every font a page uses really loaded, nothing
  overflows, and no page draws text inside an inline SVG (the floor check cannot see it there).
- Colour carries meaning: red pixels only inside a contradicted mark, blue pixels only inside
  the diamond or the people's own words, and no other hue anywhere (no green, no amber).
  The logo files have no red at all.
- README art sits on GitHub's exact grounds (#FFFFFF, #0D1117) with transparent corners.
- The favicon is an opaque paper tile, so it reads on light and dark tabs.
  The expected grounds, floor and colours are written here, not read from the builder.
- SVG files draw text as outlines and fetch nothing, and the marks match the film's geometry.
- No tick glyphs, no glow (shadows, blur, gradients, SVG filters), no version numbers, no host or
  company names, no "guarantee".
"""
from __future__ import annotations

import base64
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import brand as B
import build

SOURCES = [B.ROOT / "README.md", B.ROOT / "docs" / "outcomes.md"]
EXPLAINER = ("orchestrator", "loop", "gates")
EXPLAINER_SOURCES = [B.ROOT / f for f in ("docs/guide.md", "hosts/claude-code/installed-skill.md", "references/agentic-orchestration.md",
                                          "scripts/quality_loop.py", "scripts/quality_loop_reality.py")]
GLOW = re.compile(r"(?i)<filter\b|feGaussianBlur|feDropShadow|drop-shadow\(")
GATE_MARK = {"PASS": "sup", "FAIL": "con"}
GATE_LOOK = {"PASS": "supported", "FAIL": "contradicted"}
BANNED_WORDS = re.compile(r"(?i)\b(guarantee\w*|anthropic|claude|codex|openai|droid|github|google|microsoft)\b")
TICKS = re.compile("[\u2713\u2714\u2705\u2611]")
VERSION = re.compile(r"\bv?\d+\.\d+\.\d+\b")
BAD_CSS = re.compile(r"(?i)gradient\(|box-shadow|text-shadow|blur\(|text-transform\s*:\s*uppercase|letter-spacing\s*:\s*(?!-)\d*\.?\d+(px|em)")
# Written out here on purpose: a wrong token in brand.py must not move the check with it.
GITHUB_GROUND = {"light": "#FFFFFF", "dark": "#0D1117"}
FLOOR = 30
RED = {"paper": "#D9363E", "graphite": "#F87171"}
BLUE = {"paper": "#1B5FC1", "graphite": "#7CC4FF"}
INK = {"paper": "#0B0E13", "graphite": "#E6E8EC"}
RED_HEX = {h.lower() for h in RED.values()}
MARK_FOR = {"supported": "sup", "contradicted": "con", "unknown": "unk", "decision needed": "dec"}
UNDO = ("missed", "leak", "fixed")
TABS = {"light": "#FFFFFF", "dark": "#202124"}   # Chrome's light and dark tab strips
STALE = "is stale: run python3 docs/brand/src/build.py"

AUDIT_JS = """<script>
const spec = %s;
const img = new Image();
img.onload = () => {
  const c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight;
  const g = c.getContext('2d'); g.drawImage(img, 0, 0);
  const d = g.getImageData(0, 0, c.width, c.height).data;
  const at = (x, y) => { const i = (y * c.width + x) * 4; return [d[i], d[i+1], d[i+2], d[i+3]]; };
  const inside = (x, y, boxes) => boxes.some(b => x >= b[0] - 2 && x <= b[2] + 2 && y >= b[1] - 2 && y <= b[3] + 2);
  const bad = {red: [], blue: [], other: []}; const n = {red: 0, blue: 0, other: 0};
  for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) {
    const i = (y * c.width + x) * 4; if (d[i+3] < 128) continue;
    const r = d[i] / 255, gg = d[i+1] / 255, b = d[i+2] / 255;
    const mx = Math.max(r, gg, b), mn = Math.min(r, gg, b), v = mx, s = mx ? (mx - mn) / mx : 0;
    if (s < 0.3 || v < 0.2) continue;
    let h = mx === r ? ((gg - b) / (mx - mn)) %% 6 : mx === gg ? (b - r) / (mx - mn) + 2 : (r - gg) / (mx - mn) + 4;
    h = (h * 60 + 360) %% 360;
    const kind = (h < 20 || h > 340) ? 'red' : (h >= 190 && h <= 235) ? 'blue' : 'other';
    n[kind]++;
    const ok = kind === 'red' ? inside(x, y, spec.red) : kind === 'blue' ? inside(x, y, spec.blue) : false;
    if (!ok && bad[kind].length < 3) bad[kind].push([x, y, h | 0]);
    if (!ok) bad[kind].count = (bad[kind].count || 0) + 1;
  }
  document.body.setAttribute('data-audit', JSON.stringify({w: c.width, h: c.height, n,
    bad: {red: [bad.red.count || 0, bad.red], blue: [bad.blue.count || 0, bad.blue], other: [bad.other.count || 0, bad.other]},
    probes: spec.probes.map(([x, y]) => at(x, y))}));
};
img.src = "data:image/png;base64,%s";
</script>"""


def norm(s: str) -> str:
    s = s.replace("\u201c", '"').replace("\u201d", '"').replace("\u2018", "'").replace("\u2019", "'")
    return re.sub(r"\s+", " ", s).strip()


def plain(s: str) -> str:
    """Markdown emphasis and code ticks dropped, so prose lifted from a doc can be found in it."""
    return norm(re.sub(r"[`*]", "", s))


def said(s: str, source: str) -> bool:
    """Word for word in the source; only the first letter may change case (sentence case)."""
    return s in source or (s[:1].swapcase() + s[1:]) in source


def png_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:24]
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def audit(png: Path, red: list, blue: list, probes: list, work: Path) -> dict:
    """Read every pixel in headless Chrome (fast, no image library needed)."""
    page = work / f"audit-{png.stem}.html"
    data = base64.b64encode(png.read_bytes()).decode()
    page.write_text("<!doctype html><html><body>" + AUDIT_JS % (json.dumps(dict(red=red, blue=blue, probes=probes)), data)
                    + "</body></html>")
    dom = build._chrome(["--window-size=200,200", "--dump-dom", page.as_uri()])
    found = re.search(r'data-audit="([^"]*)"', dom)
    if not found:
        raise SystemExit(f"could not audit {png.name}")
    import html
    return json.loads(html.unescape(found.group(1)))


def hexrgb(h: str) -> list[int]:
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def close(px: list[int], want: str, tol: int = 2) -> bool:
    return px[3] == 255 and all(abs(a - b) <= tol for a, b in zip(px[:3], hexrgb(want)))


def film_geometry(fails: list[str]) -> None:
    source = B.ROOT / "media/explainer/assets/proofmarks.js"
    if not source.exists():
        print("note: media/explainer/assets/proofmarks.js not found, film geometry not compared")
        return
    js = source.read_text()
    sw = float(re.search(r"const SW = ([\d.]+);", js)[1])
    frame = [float(v) for v in re.findall(r"[\d.]+", re.search(r'const FRAME = "([^"]+)"', js)[1])]
    num, den = (float(v) for v in re.search(r"DIAMOND_SCALE = ([\d.]+) / ([\d.]+)", js).groups())
    if sw != B.SW:
        fails.append(f"film stroke {sw} != brand stroke {B.SW}")
    if abs(frame[0] - (B.OUTER + B.SW / 2)) > 1e-9 or abs(frame[2] - (24 - B.OUTER - B.SW / 2)) > 1e-9:
        fails.append(f"film frame {frame[:2]} does not match the brand frame")
    if abs(num / den - B.TURN) > 1e-3:
        fails.append(f"film diamond scale {num / den:.4f} != brand {B.TURN:.4f}")
    if "2 + SW + SW / 2" not in js or abs(B.XI - (2 + sw + sw / 2)) > 1e-9:
        fails.append("the X clip no longer matches proofmarks.js")
    for world, tokens in (("paper", B.PAPER), ("graphite", B.GRAPHITE)):
        found = re.search(world + r": \{([^}]*)\}", js)
        film = dict(re.findall(r'(\w+): "(#[0-9A-Fa-f]{6})"', found[1])) if found else {}
        for role in ("ink", "red", "blue"):
            if film.get(role, "").lower() != tokens[role].lower():
                fails.append(f"film {world} {role} {film.get(role)} != brand {tokens[role]}")


def tokens(fails: list[str]) -> None:
    """The builder's tokens must equal the values written in this file."""
    if B.README_GROUND != GITHUB_GROUND:
        fails.append(f"brand.README_GROUND is {B.README_GROUND}, GitHub's grounds are {GITHUB_GROUND}")
    if build.FLOOR != FLOOR:
        fails.append(f"build.FLOOR is {build.FLOOR}, the floor is {FLOOR} px at 2x")
    for world, t in (("paper", B.PAPER), ("graphite", B.GRAPHITE)):
        for role, want in (("red", RED), ("blue", BLUE), ("ink", INK)):
            if t[role].upper() != want[world].upper():
                fails.append(f"brand {world} {role} is {t[role]}, expected {want[world]}")


def svg_hygiene(fails: list[str]) -> None:
    for path in sorted(build.BRAND.glob("*.svg")):
        text = path.read_text()
        try:
            root = ET.fromstring(text)
        except ET.ParseError as exc:
            fails.append(f"{path.name}: not valid XML ({exc})")
            continue
        tags = {el.tag.split("}")[-1] for el in root.iter()}
        if tags & {"text", "tspan", "image", "use", "foreignObject"}:
            fails.append(f"{path.name}: uses {sorted(tags & {'text', 'tspan', 'image', 'use', 'foreignObject'})}")
        if re.search(r"(?i)@font-face|url\(|href=|https?:", text.replace('xmlns="http://www.w3.org/2000/svg"', "")):
            fails.append(f"{path.name}: refers to something outside the file")
        if "<title>" not in text:
            fails.append(f"{path.name}: no <title>")
        if any(h.lower() in RED_HEX for h in re.findall(r"#[0-9A-Fa-f]{6}", text)):
            fails.append(f"{path.name}: the logo must not use red")
    fav = ET.fromstring((build.BRAND / "favicon.svg").read_text())
    first = next((el for el in fav if el.tag.split("}")[-1] not in ("title", "desc")), None)
    tile = first is not None and first.tag.endswith("rect") and first.get("width") == "16" and \
        first.get("height") == "16" and (first.get("fill") or "").upper() == "#FFFFFF"
    if not tile:
        fails.append("favicon.svg: needs an opaque #FFFFFF tile under the marks, or it vanishes on one tab colour")
    if "prefers-color-scheme" in (build.BRAND / "favicon.svg").read_text():
        fails.append("favicon.svg: no colour-scheme switch; it follows the system theme, not the tab")


def report_verdicts(report: str) -> tuple[dict, dict]:
    """Parse the report here, apart from build.parse: {(revision, promise): state}, {revision: state}."""
    names = {h: n for n, h in re.findall(r"^(\w+) = ([0-9a-f]{9})$", report, re.M)}
    claims, overall, cur = {}, {}, None
    for line in report.splitlines():
        if m := re.match(r"^[0-9a-f]{9} → ([0-9a-f]{9}) · (.+)$", line):
            cur = names.get(m[1])
            overall.setdefault(cur, m[2])
        elif (m := re.match(r"^  (supported|contradicted|unknown|decision needed) · [a-z]+ · (.+?)(?: · .*)?$", line)) and cur:
            claims.setdefault((cur, m[2]), m[1])
    return claims, overall


def fresh(pages: dict, logos: dict, fails: list[str]) -> None:
    """Stale art: a page that would now draw something else, or a PNG changed by hand."""
    manifest = json.loads(build.MANIFEST.read_text()) if build.MANIFEST.exists() else None
    if manifest is None:
        fails.append(f"{build.rel(build.MANIFEST)} is missing: run python3 docs/brand/src/build.py")
        return
    for name, digest in build.inputs().items():
        if manifest["inputs"].get(name) != digest:
            fails.append(f"{name} changed since the art was drawn; the art {STALE}")
    docs = {build.IMAGES / f"{n}.png": d for n, (d, _, _) in pages.items()}
    docs.update({png: d for png, (d, _, _) in logos.items()})
    for png, doc in sorted(docs.items()):
        entry = manifest["files"].get(build.rel(png))
        if not png.exists():
            continue                                   # reported as missing elsewhere
        if entry is None or entry["page"] != build.fingerprint(doc) or entry["png"] != build.sha(png.read_bytes()):
            fails.append(f"{png.name} {STALE}")
    for path, text in build.svg_files().items():
        if not path.exists() or path.read_text() != text:
            fails.append(f"{path.name} {STALE}")
    wm = json.loads(B.WORDMARK_FILE.read_text())
    if wm["settings"] != B.WORDMARK or wm["font_sha256"] != build.sha(B.SANS_FILE.read_bytes()):
        fails.append("wordmark.json does not match the font or brand.WORDMARK: run "
                     "uv run --no-project --with fonttools python3 docs/brand/src/build.py --wordmark")


def cell_probes(cells: list) -> list:
    """Two pixels per drawn mark: its centre, and a quarter-stroke in from the left edge's middle."""
    out = []
    for c in cells:
        x, y, w, h = c["rect"]
        out += [[int(x + w / 2), int(y + h / 2)], [int(x + w * 3.25 / 24), int(y + h / 2)]]
    return out


def looks(state: str, centre: list, edge: list, world: str, ground: str) -> bool:
    ink, red, blue = INK[world], RED[world], BLUE[world]
    want = {"supported": (ink, ink), "unknown": (ground, ink), "contradicted": (red, red),
            "decision needed": (ground, blue)}[state]
    return close(centre, want[0], 12) and close(edge, want[1], 12)


def verdicts(name: str, m: dict, a: dict, report: str, fails: list[str]) -> None:
    claims, overall = report_verdicts(report)
    world = "graphite" if name.endswith("dark") else "paper"
    ground = GITHUB_GROUND["dark" if world == "graphite" else "light"]
    probes = a["probes"][3:]
    for i, c in enumerate(m["cells"]):
        where = f"{c['rev']} · {c['crit'] or 'revision'}"
        want = claims.get((c["rev"], c["crit"])) if c["crit"] else overall.get(c["rev"])
        if c["state"] != want:
            fails.append(f"{name}: {where} is drawn {c['state']!r}, the report says {want!r}")
        if c["glyph"] != MARK_FOR.get(c["state"]):
            fails.append(f"{name}: {where} uses mark {c['glyph']!r} for {c['state']!r}")
        if not looks(c["state"], probes[2 * i], probes[2 * i + 1], world, ground):
            fails.append(f"{name}: {where} does not look {c['state']!r} in the PNG ({probes[2 * i]}, {probes[2 * i + 1]})")
    if name.startswith("diagram"):
        drawn = {(c["rev"], c["crit"]) for c in m["cells"] if c["crit"]}
        missing = sorted(k for k in claims if k[0] in UNDO and k not in drawn)
        if missing:
            fails.append(f"{name}: promises with no drawn verdict: {missing}")
    if "unknown" not in {s for (rev, _), s in claims.items() if rev == "missed"}:
        fails.append("the report's missed revision has no unknown promise; the art's story no longer holds")


def gate_marks(name: str, m: dict, probes: list, fails: list[str]) -> None:
    """The gates art: ■ for a passing gate, ⊠ for a failing one, and the overall result follows."""
    world = "graphite" if name.endswith("dark") else "paper"
    ground = GITHUB_GROUND["dark" if world == "graphite" else "light"]
    for i, g in enumerate(m["gates"]):
        where = "overall" if g["overall"] else f"gate {i + 1}"
        if g["word"] not in GATE_MARK:
            fails.append(f"{name}: {where} says {g['word']!r}; a gate is PASS or FAIL")
            continue
        if g["glyph"] != GATE_MARK[g["word"]]:
            fails.append(f"{name}: {where} is {g['word']} but drawn with mark {g['glyph']!r}")
        if not looks(GATE_LOOK[g["word"]], probes[2 * i], probes[2 * i + 1], world, ground):
            fails.append(f"{name}: {where} does not look {g['word']} in the PNG ({probes[2 * i]}, {probes[2 * i + 1]})")
    steps = [g["word"] for g in m["gates"] if not g["overall"]]
    totals = [g["word"] for g in m["gates"] if g["overall"]]
    if name.startswith("gates"):
        if len(totals) != 1 or not steps:
            fails.append(f"{name}: needs gates and one overall result, found {len(steps)} and {len(totals)}")
        elif totals[0] != ("FAIL" if "FAIL" in steps else "PASS"):
            fails.append(f"{name}: overall is {totals[0]}, but the gates are {steps}")


def favicon_tabs(work: Path, fails: list[str]) -> None:
    """The favicon at 16 px on a light and a dark tab: opaque, so the tab never shows through."""
    svg = (build.BRAND / "favicon.svg").read_text()
    every = [[x, y] for y in range(16) for x in range(16)]
    for tab, colour in TABS.items():
        page = work / f"tab-{tab}.html"
        png = work / f"tab-{tab}.png"
        page.write_text(build.svg_page(svg, 16, 16, colour))
        build.screenshot(page, 16, 16, png)
        a = audit(png, [], [[9, 9, 16, 16]], every, work)
        through = sum(1 for px in a["probes"] if close(px, colour, 6) and colour != "#FFFFFF")
        if through:
            fails.append(f"favicon.svg: {through} pixels show the {tab} tab through it")
        if not close(a["probes"][7 * 16 + 7], "#FFFFFF") or not close(a["probes"][3 * 16 + 3], INK["paper"]):
            fails.append(f"favicon.svg on a {tab} tab: expected paper in the gap and ink in the filled mark")


def run(report: str, results: dict, pages: dict, logos: dict, work: Path) -> list[str]:
    fails: list[str] = []
    tokens(fails)
    fresh(pages, logos, fails)
    sources = norm(report) + " " + " ".join(norm(p.read_text()) for p in SOURCES)
    # The pictures' own alt text is left out, so the art cannot vouch for itself.
    docs = [re.sub(r"<picture>.*?</picture>", " ", p.read_text(), flags=re.S) for p in EXPLAINER_SOURCES]
    repo = " ".join(norm(d) for d in docs)
    repo_plain = " ".join(plain(d) for d in docs)
    for name, m in results.items():
        doc = pages[name][0]
        explainer = name.split("-")[0] in EXPLAINER
        for s in m["mono"] + m["verbatim"]:
            if norm(s) and norm(s) not in (repo if explainer else sources):
                fails.append(f"{name}: not verbatim from the {'repo docs or source' if explainer else 'report or docs'}: {norm(s)!r}")
        if explainer:
            for s in {norm(w) for w in m["words"]}:
                if re.search(r"\w", s) and not said(s, repo_plain):
                    fails.append(f"{name}: not word for word from docs/guide.md, hosts/claude-code/installed-skill.md, the orchestration "
                                 f"reference or the helper scripts: {s!r}")
        if m["minFont"] is None or m["minFont"] < FLOOR:
            fails.append(f"{name}: smallest text is {m['minFont']} px, floor is {FLOOR} px at 2x")
        loaded = {f.rsplit(" ", 1)[0] for f in m["fonts"] if f.endswith(" loaded")}
        needed = {"Mona Sans"} | ({"Monaspace Neon"} if m["mono"] else set())
        if needed - loaded:
            fails.append(f"{name}: fonts did not load: {m['fonts']}")
        if m["svgText"]:
            fails.append(f"{name}: {m['svgText']} text element(s) inside an inline SVG; set words in HTML")
        if hit := GLOW.search(doc):
            fails.append(f"{name}: glow {hit[0]!r}; ink lands, it never glows")
        if m["overflow"]:
            fails.append(f"{name}: content overflows the frame")
        if m["clipped"]:
            fails.append(f"{name}: content overflows its box: {m['clipped'][:4]}")
        if TICKS.search(m["text"]):
            fails.append(f"{name}: has a tick mark")
        if hit := BANNED_WORDS.search(m["text"]):
            fails.append(f"{name}: banned word {hit[0]!r}")
        if hit := VERSION.search(m["text"]):
            fails.append(f"{name}: hard-coded version {hit[0]!r}")
        css = "".join(re.findall(r"<style>(.*?)</style>", doc, re.S))
        if hit := BAD_CSS.search(css):
            fails.append(f"{name}: banned style {hit[0]!r}")
        if m["mark"] and any(v != int(v) or int(v) % 2 for v in m["mark"]):
            fails.append(f"{name}: the mark starts at {m['mark']}, not on even pixels, so it blurs at 1x")
        png = build.IMAGES / f"{name}.png"
        if not png.exists():
            fails.append(f"{png.name}: missing")
            continue
        w, h = png_size(png)
        want = (1280, 640) if name == "social" else (build.W_README, m["height"])
        if (w, h) != want:
            fails.append(f"{png.name}: {w}x{h}, expected {want[0]}x{want[1]}")
        ground = GITHUB_GROUND["dark" if name.endswith("dark") else "light"]
        a = audit(png, m["red"], m["blue"],
                  [[w // 2, 4], [4, h // 2], [0, 0]] + cell_probes(m["cells"]) + cell_probes(m["gates"]), work)
        if not close(a["probes"][0], ground) or not close(a["probes"][1], ground):
            fails.append(f"{png.name}: ground is {a['probes'][:2]}, expected {ground}")
        if name != "social" and a["probes"][2][3] != 0:
            fails.append(f"{png.name}: corners should be transparent")
        for kind, (count, where) in a["bad"].items():
            if count:
                fails.append(f"{png.name}: {count} {kind} pixels where that colour is not allowed, e.g. {where}")
        if m["cells"]:
            verdicts(name, m, a, report, fails)
        if m["gates"] or name.startswith("gates"):
            gate_marks(name, m, a["probes"][3 + 2 * len(m["cells"]):], fails)
    # The logo files: no red, blue only in the diamond's cell.
    lw, lh = build.lockup_size()
    g = B.lockup_geometry()
    vx, vy, vw, vh = g["view"]
    dx0, dy0, dx1, dy1 = g["diamond"]
    dbox = [[(dx0 - vx) * lw / vw, (dy0 - vy) * lh / vh, (dx1 - vx) * lw / vw, (dy1 - vy) * lh / vh]]
    clear, paper = None, "#FFFFFF"
    logos_spec = [("mark-512.png", 512, 512, None, [0, 0], clear), ("mark-1024.png", 1024, 1024, None, [0, 0], clear),
                  ("avatar-1024.png", 1024, 1024, None, [0, 0], paper),
                  ("favicon-32.png", 32, 32, None, [15, 1], paper),  # the gap between the top two cells
                  ("lockup-light.png", lw, lh, dbox, [0, 0], clear), ("lockup-dark.png", lw, lh, dbox, [0, 0], clear)]
    for theme, ground in GITHUB_GROUND.items():
        logos_spec.append((f"header-{theme}.png", lw, lh, dbox, [0, 0], ground))
    for file, w, h, blue, empty, ground in logos_spec:
        png = build.BRAND / file
        if not png.exists():
            fails.append(f"{file}: missing")
            continue
        if png_size(png) != (w, h):
            fails.append(f"{file}: {png_size(png)}, expected {(w, h)}")
        a = audit(png, [], blue or [[w / 2, h / 2, w, h]], [empty], work)
        if ground is None and a["probes"][0][3] != 0:
            fails.append(f"{file}: background should be transparent")
        if ground is not None and not close(a["probes"][0], ground):
            fails.append(f"{file}: background should be opaque {ground}, found {a['probes'][0]}")
        if a["n"]["red"]:
            fails.append(f"{file}: the logo has {a['n']['red']} red pixels")
        for kind, (count, where) in a["bad"].items():
            if count:
                fails.append(f"{file}: {count} {kind} pixels outside the diamond, e.g. {where}")
    svg_hygiene(fails)
    favicon_tabs(work, fails)
    film_geometry(fails)
    return fails
