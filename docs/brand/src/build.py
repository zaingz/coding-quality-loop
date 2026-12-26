"""Regenerate every Proofmarks brand file, then verify them.

    python3 docs/brand/src/build.py           # build everything, then run the checks
    python3 docs/brand/src/build.py --check   # verify the committed files, build nothing
    uv run --no-project --with fonttools python3 docs/brand/src/build.py --wordmark
                                              # re-outline the name first (font or settings changed)

Needs Python 3.10+ and a headless Chrome or Chromium (set CHROME=/path/to/binary if it is not
found). Only --wordmark needs fontTools. Text in the diagrams comes from the real report printed
by `python3 examples/comparison/demo.py --later`, which this script runs every time.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from glob import glob
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand as B  # noqa: E402

BRAND = B.ROOT / "docs" / "brand"
IMAGES = B.ROOT / "docs" / "images" / "brand"
W_README = 1660            # 2x of GitHub's 830 px README column
FLOOR = 30                 # nothing meant to be read under 30 px at 2x

# ---- Headless Chrome ---------------------------------------------------------------------------


def chrome() -> str:
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    for name in ("chrome-headless-shell", "chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        if shutil.which(name):
            return shutil.which(name)
    shells = glob(str(Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/*/*/chrome-headless-shell"))
    if shells:
        return max(shells, key=lambda p: [int(n) for n in re.findall(r"\d+", Path(p).parent.parent.name)])
    for app in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Chromium.app/Contents/MacOS/Chromium"):
        if Path(app).exists():
            return app
    raise SystemExit("No headless Chrome found. Set CHROME=/path/to/chrome.")


def _chrome(args: list[str]) -> str:
    base = [chrome(), "--headless", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
            "--force-device-scale-factor=1", "--default-background-color=00000000",
            "--virtual-time-budget=6000", "--force-color-profile=srgb"]
    return subprocess.run(base + args, check=True, capture_output=True, text=True).stdout


def measure_pages(work: Path, sizes: dict[str, tuple[int, int]]) -> dict:
    """Load one page at a time, with its own viewport, in a single Chrome run."""
    loader = work / "read-reports.html"
    loader.write_text("""<!doctype html><body><script>
(async () => {
  const reports = {};
  for (const [name, [width, height]] of Object.entries(%s)) {
    const frame = document.createElement("iframe");
    frame.width = width;
    frame.height = height;
    await new Promise(done => {
      frame.onload = done;
      frame.src = name + ".html";
      document.body.append(frame);
    });
    const doc = frame.contentDocument;
    await doc.fonts.ready;
    const value = doc.body.getAttribute("data-measure");
    if (!value) break;
    reports[name] = JSON.parse(value);
    frame.remove();
  }
  document.body.dataset.reports = JSON.stringify(reports);
})();
</script>""" % json.dumps(sizes))
    dom = _chrome(["--window-size=200,200", "--dump-dom", loader.as_uri()])
    found = re.search(r'data-reports="([^"]*)"', dom)
    reports = json.loads(html.unescape(found.group(1))) if found else {}
    for name in sizes:
        if name not in reports:
            raise SystemExit(f"{name}.html: the page did not report its measurements")
    return reports


def screenshot(page: Path, w: int, h: int, png: Path) -> None:
    png.parent.mkdir(parents=True, exist_ok=True)
    _chrome([f"--window-size={w},{h}", f"--screenshot={png}", page.as_uri()])


# ---- The real report ------------------------------------------------------------------------------
STATES = [w for _, w, _, _ in B.VERDICTS]


def real_report(work: Path) -> str:
    """Keep the printed verdicts and the underlying observations from the same run."""
    return subprocess.run([sys.executable, str(B.ROOT / "examples/comparison/demo.py"),
                           "--later", "--out", str(work / "demo")], cwd=work,
                          check=True, capture_output=True, text=True).stdout


def chart_data(report: str, work: Path) -> dict:
    # The console omits matching values. Read those from the saved reports,
    # keyed by revision and effect, so a reordered comparison can't swap rows.
    names = {sha: name for name, sha in re.findall(r"^(\w+) = ([0-9a-f]{9})$", report, re.M)}
    data = {}
    for example in ("missing", "undo", "queue"):
        result = json.loads((work / "demo" / f"{example}.json").read_text())
        for comparison in result["comparisons"]:
            name = names[comparison["candidate"][:9]]
            data[name] = {o["effect"]: (claim, o) for claim in comparison["claims"] for o in claim["observations"]}
    return data


def parse(report: str) -> dict:
    """Split the report into revisions and claims. Every string stays verbatim."""
    names, revisions, cur = {}, {}, None
    lines = report.splitlines()
    for i, line in enumerate(lines):
        if m := re.fullmatch(r"(\w+) = ([0-9a-f]{9})", line):
            names[m[2]] = m[1]
        elif m := re.fullmatch(r"([0-9a-f]{9}) → ([0-9a-f]{9}) · (.+)", line):
            cur = dict(name=names.get(m[2], m[2]), state=m[3], claims=[], notes=[], next=None)
            revisions.setdefault(cur["name"], cur)
        elif line.startswith("Next · ") and cur:
            cur["next"] = line
        elif line.startswith("    ") and cur and cur["claims"]:
            cur["claims"][-1]["details"].append(line.strip())
        elif line.startswith("  ") and cur:
            parts = line.strip().split(" · ")
            if parts[0] in STATES:
                cur["claims"].append(dict(state=parts[0], kind=parts[1], criterion=parts[2],
                                          reason=" · ".join(parts[3:]) or None, details=[]))
            else:
                cur["notes"].append(line.strip())
    undo = [r for r in ("missed", "leak", "fixed") if r not in revisions]
    if undo:
        raise SystemExit(f"The report no longer has revisions {undo}; update the diagram.")
    captions = {}
    for i, line in enumerate(lines[1:], 1):
        if (m := re.fullmatch(r"(\w+) = [0-9a-f]{9}", line)) and not re.match(r"\w+ = |Replay|Evidence", lines[i - 1]):
            captions[m[1]] = lines[i - 1]
    shadow = lines.index("CQL shadow · advisory only · legacy gates separate")
    decision = next(i for i, line in enumerate(lines) if line.startswith("Decision · "))
    return dict(revisions=revisions, captions=captions, shadow=lines[shadow], goal=lines[shadow + 1],
                why=lines[decision + 1])


DETAIL = re.compile(r"^(\w+): (.+?) → (.+?) \(want (.+?)\)(?: through (\d+) ms)?$")


def story(rep: dict) -> dict:
    """The promise whose verdict changes: unknown when missed, then contradicted, then supported."""
    revs = rep["revisions"]
    focus = next((c for c in revs["missed"]["claims"] if c["state"] == "unknown"), None)
    if focus is None:
        raise SystemExit("missed has no unknown promise, so the art's story no longer holds; update build.story()")
    rows = []
    for name in ("missed", "leak", "fixed"):
        claim = next(c for c in revs[name]["claims"] if c["criterion"] == focus["criterion"])
        detail = claim["details"][0]
        m = DETAIL.match(detail)
        if not m:
            raise SystemExit(f"{name}: unexpected detail {detail!r}; update build.story()")
        seen = m[3]
        rows.append(dict(name=name, claim=claim, detail=detail, effect=m[1], seen=seen,
                         events=json.loads(seen) if seen.startswith("[") else None,
                         through=int(m[5]) if m[5] else None, notes=revs[name]["notes"]))
    span = max(r["through"] or 0 for r in rows)
    cancel = re.search(r"at ([\d,]+) ms", focus["criterion"])[1]
    judgment = next((c for c in revs["fixed"]["claims"] if c["state"] == "decision needed"), None)
    if judgment is None:
        raise SystemExit("fixed has no decision-needed promise; update build.story()")
    return dict(focus=focus, rows=rows, span=span, cancel=cancel, cancel_ms=int(cancel.replace(",", "")),
                judgment=judgment)


# ---- Page shell -------------------------------------------------------------------------------------
MEASURE_JS = """<script>
function measure(){
  const panel = document.querySelector('.panel');
  const box = e => { const r = e.getBoundingClientRect();
    return [Math.floor(r.left), Math.floor(r.top), Math.ceil(r.right), Math.ceil(r.bottom)]; };
  const sizes = [], words = [];
  const walk = document.createTreeWalker(panel, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) { const n = walk.currentNode;
    if (n.textContent.trim() && !n.parentElement.closest('svg')) {
      sizes.push(parseFloat(getComputedStyle(n.parentElement).fontSize)); words.push(n.textContent); } }
  document.body.setAttribute('data-measure', JSON.stringify({
    height: Math.ceil(panel.getBoundingClientRect().height),
    overflow: panel.scrollHeight > panel.clientHeight + 1 || panel.scrollWidth > panel.clientWidth + 1,
    clipped: [...panel.querySelectorAll('*')].filter(e => !e.closest('svg') && e.clientWidth &&
      e.scrollWidth > e.clientWidth + 1).map(e => e.tagName.toLowerCase() + (e.className ? '.' + e.className : '')),
    minFont: sizes.length ? Math.min(...sizes) : null,
    red: [...document.querySelectorAll('[data-glyph=con]')].map(box),
    blue: [...document.querySelectorAll('[data-glyph=dec],[data-blue]')].map(box),
    mono: [...document.querySelectorAll('.mono')].map(e => e.textContent),
    cells: [...document.querySelectorAll('[data-state]')].map(e => { const g = e.querySelector('[data-glyph]');
      const r = g.getBoundingClientRect();
      return {rev: e.dataset.rev, crit: e.dataset.crit, state: e.dataset.state, glyph: g.dataset.glyph,
              rect: [r.left, r.top, r.width, r.height]}; }),
    gates: [...document.querySelectorAll('[data-gate]')].map(e => { const g = e.querySelector('[data-glyph]');
      const r = g.getBoundingClientRect();
      return {word: e.dataset.gate, overall: 'overall' in e.dataset, glyph: g.dataset.glyph,
              rect: [r.left, r.top, r.width, r.height]}; }),
    mark: (m => m && [m.getBoundingClientRect().left, m.getBoundingClientRect().top])(document.querySelector('[data-mark]')),
    verbatim: [...document.querySelectorAll('[data-v]')].map(e => e.textContent),
    words,
    svgText: panel.querySelectorAll('svg text, svg tspan, svg foreignObject, svg foreignobject').length,
    text: panel.innerText,
    fonts: [...document.fonts].map(f => f.family + ' ' + f.status)
  }));
}
document.fonts.ready.then(measure);
</script>"""


def page(title: str, w: int, h: int | None, t: dict, body: str, css: str, radius: int = 0) -> str:
    tokens = "".join(f"--{k}:{v};" for k, v in t.items())
    height = f"height:{h}px;" if h else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>
@font-face{{font-family:"Mona Sans";src:url("{B.SANS_FILE.as_uri()}") format("truetype");font-weight:200 900;font-stretch:75% 125%}}
@font-face{{font-family:"Monaspace Neon";src:url("{B.MONO_FILE.as_uri()}") format("woff2");font-weight:200 800;font-stretch:100% 125%}}
:root{{{tokens}}}
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{background:transparent;width:{w}px}}
body{{font-family:"Mona Sans",sans-serif;font-weight:500;color:var(--ink);-webkit-font-smoothing:antialiased;font-kerning:normal}}
.panel{{position:relative;width:{w}px;{height}background:var(--ground);border-radius:{radius}px;overflow:hidden}}
.mono{{font-family:"Monaspace Neon",monospace;font-weight:420;font-feature-settings:"calt" 0,"liga" 0}}
svg{{display:block;flex:none}}
.ink2{{color:var(--ink2)}} .ink3{{color:var(--ink3)}} .blue{{color:var(--blue)}}
{css}
</style></head><body><div class="panel">{body}</div>{MEASURE_JS}</body></html>"""


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def mono(text: str, cls: str = "") -> str:
    """Monospace is verbatim: every mono string is checked against the real report."""
    return f'<span class="mono {cls}">{esc(text)}</span>'


# ---- README hero ------------------------------------------------------------------------------------
LEGEND = [
    ("sup", "matches what we agreed"),
    ("con", "breaks what we agreed"),
    ("unk", "no evidence, never a pass"),
    ("dec", "the call stays with people"),
]
HERO_CELL = 32             # the hero mark's cell at 2x: 16 px cells and 2 px strokes on GitHub


def hero(theme: str) -> str:
    t = B.theme(theme)
    lockup, g = B.lockup_px(t, HERO_CELL)
    rows = "".join(
        f'<div class="lr">{B.glyph(k, 48, t)}<div>{mono(B.VERDICTS[i][1], "lw")}'
        f'<div class="lm">{m}</div></div></div>' for i, (k, m) in enumerate(LEGEND))
    body = f"""
<main>
  <section class="left">
    <div class="lockup">{lockup}</div>
    <h1 class="q">Did we deliver the intended behavior and preserve what matters?</h1>
    <p class="sub">An open-source skill for AI coding agents. MIT licensed.</p>
  </section>
  <section class="legend">
    <div class="lh">A verdict for every promise</div>
    {rows}
  </section>
</main>"""
    # The mark must start on even pixels (checked), so it stays crisp when GitHub halves the art.
    css = f"""
main{{display:grid;grid-template-columns:{g["width"]}px 1fr;column-gap:72px;padding:72px 76px 76px 76px}}
.left,.legend{{border-top:3px solid var(--ink)}}
.left{{display:flex;flex-direction:column;padding-top:45px}}
.q{{font-weight:650;font-size:66px;line-height:72px;letter-spacing:-0.024em;margin-top:50px;text-wrap:balance}}
.sub{{font-size:32px;line-height:42px;color:var(--ink2);margin-top:auto;padding-top:44px}}
.legend{{padding-top:22px}}
.lh{{font-size:30px;line-height:40px;color:var(--ink3);padding-bottom:10px}}
.lr{{display:grid;grid-template-columns:48px 1fr;column-gap:28px;align-items:center;padding:20px 0;border-bottom:2px solid var(--rule)}}
.lr:last-child{{border-bottom:0;padding-bottom:0}}
.lw{{display:block;font-size:36px;line-height:44px;font-weight:500}}
.lm{{font-size:30px;line-height:38px;color:var(--ink2)}}
"""
    return page(f"README hero ({theme})", W_README, None, t, body, css, radius=28)


def cell_attrs(rev: str, state: str, crit: str = "") -> str:
    """Which verdict a drawn mark claims, so the check can compare it with the report."""
    return f'data-rev="{esc(rev)}" data-crit="{html.escape(crit)}" data-state="{esc(state)}"'


# ---- README charts --------------------------------------------------------------------------------
def chart(theme: str, name: str, data: dict, compact: bool) -> str:
    t = B.theme(theme)
    rows = []
    if name == "undo":
        headers = ("Sequences passed", "No push after Undo?") if compact else (
            "Undo simulation", "Sequences passed", "No push after Undo?")
        labels = {"missed": "Check chat", "leak": "Also check push", "fixed": "Fix delivery"}
    else:
        undo_ms = 5000
        headers = ("Push at recipient", "No leak on Undo?") if compact else (
            "Change", "Push at recipient", f"Undo at {undo_ms // 1000} s", "No leak on Undo?")
        labels = {"fast": "Faster push", "long": "Longer Undo", "combined": "Merged", "resolved": "Fixed"}
    for rev, label in labels.items():
        if name == "undo":
            claim, _ = data[rev]["push"]
            _, obs = data[rev]["sequences_passed"]
            passed, total = obs["candidate"]["actual"], obs["want"]
            plot = (f'<div class="bar"><i style="width:{100 * passed / total:.3f}%"></i></div>'
                    f'<strong>{passed} / {total}</strong>')
        else:
            claim, obs = data[rev]["disclosure"]
            reading = obs["candidate"]
            facts = reading["facts"]
            end = reading["window_ms"]
            times = facts["Push times for the 5 s attempt (ms)"]
            marker = "".join(f'<i style="left:{100 * ms / end:.3f}%">{ms / 1000:g} s</i>' for ms in times)
            accepted = "Accepted" if facts["Undo at 5 s accepted"] else "Refused"
            if compact:
                accepted = f"Undo {accepted.lower()} at {undo_ms // 1000} s"
            plot = (f'<div class="axis"><b style="left:{100 * undo_ms / end:.3f}%"></b>'
                    f'{marker or "<span>No push</span>"}</div><div>{accepted}</div>')
        state = claim["state"]
        rows.append(f'<div class="row"><strong>{label}</strong>{plot}'
                    f'<div class="result" {cell_attrs(rev, state, claim["criterion"])}>'
                    f'{B.glyph(B.KEY[state], 50, t)}{mono(state)}</div></div>')
    head = "".join(f"<div>{h}</div>" for h in headers)
    body = f'<main class="{name}"><header>{head}</header>{"".join(rows)}</main>'
    css = """
main{padding:22px 26px;font-size:42px;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
header,.row{display:grid;align-items:center;gap:34px;border-top:2px solid var(--rule);padding:24px 0}
header{font-size:36px;color:var(--ink2);border-top:4px solid var(--ink)}
.row:last-child{border-bottom:2px solid var(--rule)}
strong{font-weight:650}
.result{display:flex;align-items:center;gap:14px}
.mono{font-size:37px;font-weight:560}
.undo>*{grid-template-columns:400px 1fr 238px 385px}
.undo header div:nth-child(2){grid-column:span 2}
.undo strong:nth-child(3){text-align:right;padding-right:28px}
.bar{height:34px;background:var(--sheet2)}
.bar i{display:block;height:100%;background:var(--ink)}
.merge>*{grid-template-columns:315px 1fr 260px 385px}
.axis{position:relative;height:4px;background:var(--rule);margin-right:26px}
.axis b{position:absolute;top:-20px;height:44px;border-left:4px solid var(--ink2)}
.axis span,.axis i{position:absolute;top:2px;transform:translateY(-50%);background:var(--ground);
  padding:0 12px;font-style:normal;font-size:36px}
.axis span{right:8%;color:var(--ink2)}
.axis i{transform:translate(-50%,-50%);font-weight:700;border:3px solid var(--ink)}
"""
    if compact:
        css += """
main{zoom:2;font-size:36px;padding:20px 16px}
main.undo>*,main.merge>*{grid-template-columns:1fr 362px;gap:18px 28px}
header{font-size:34px}
.undo header div:nth-child(2){grid-column:auto}
.row .result{grid-row:1;grid-column:2}
.mono{font-size:34px}
.row>:nth-child(3){font-size:34px;color:var(--ink2)}
.axis{margin:0}
.axis i,.axis span{font-size:30px;padding:0 8px}
"""
    return page(headers[0], W_README, None, t, body, css, radius=28)


# ---- Verdict strip: one promise across three revisions (docs/outcomes.md) ------------------------------
STRIP_W = 1000


def strip(row: dict, s: dict, t: dict, ruler: bool, row_at: int) -> str:
    """The agreed window, 0 to the observed end, with the cancel line and any delivery tick."""
    x = lambda ms: STRIP_W * ms / s["span"]
    h, y0, wh = 64, 10, 44
    cx = x(s["cancel_ms"])
    seen = row["events"] is not None
    parts = [f'<svg width="{STRIP_W}" height="{h}" viewBox="0 0 {STRIP_W} {h}" aria-hidden="true">']
    if seen:
        parts.append(f'<rect x="1.5" y="{y0 + 1.5}" width="{STRIP_W - 3}" height="{wh - 3}" fill="none" stroke="{t["ink"]}" stroke-width="3"/>')
    else:
        parts.append(f'<rect x="1.5" y="{y0 + 1.5}" width="{STRIP_W - 3}" height="{wh - 3}" fill="none" stroke="{t["ink3"]}" stroke-width="3" stroke-dasharray="14 10"/>')
    parts.append(f'<rect x="{cx - 1.5:.1f}" y="0" width="3" height="{h}" fill="{t["ink2"]}"/>')
    for ms in row["events"] or []:
        parts.append(f'<rect x="{x(ms) - 4:.1f}" y="0" width="8" height="{h}" fill="{t["ink"]}"/>')
    parts.append("</svg>")
    labels = []
    if not seen:
        labels.append(f'<div class="in" style="left:24px">{mono(row["seen"], "ink3")}</div>')
    for ms in row["events"] or []:
        labels.append(f'<div class="in" style="left:{x(ms) + 18:.0f}px">{mono(json.dumps([ms]))}</div>')
    ruler_html = ""
    if ruler:
        ruler_html = (f'<div class="ruler">{mono("0", "ink3")}'
                      f'<span class="cl" style="right:{STRIP_W - cx + 14:.0f}px">cancel at {mono(s["cancel"] + " ms", "")}</span>'
                      f'{mono(str(s["span"]) + " ms", "ink3 end")}</div>')
    return f'{ruler_html}<div class="strip" style="grid-row:{row_at}">{"".join(parts)}{"".join(labels)}</div>'


def verdict(claim: dict, rev: str, t: dict, style: str = "") -> str:
    k = B.KEY[claim["state"]]
    reason = f'<div class="why">{mono(claim["reason"], "ink3")}</div>' if claim.get("reason") else ""
    return (f'<div class="verdict" style="{style}" {cell_attrs(rev, claim["state"], claim["criterion"])}>'
            f'{B.glyph(k, 52, t)}<div>{mono(claim["state"], "vw")}{reason}</div></div>')


def verdict_strip(theme: str, s: dict, rep: dict) -> str:
    t = B.theme(theme)
    f, j = s["focus"], s["judgment"]
    timed = next(i for i, row in enumerate(s["rows"]) if row["through"] is not None)
    blocks = []
    for i, row in enumerate(s["rows"]):
        cap = rep["captions"].get(row["name"])
        cap = f'<span class="cap ink3" data-v>{esc(cap)}</span>' if cap else ""
        r = 3 if i == timed else 2                   # the first observed block carries the time ruler
        note = "".join(f'<div class="note" style="grid-row:{r + 2}">{mono(n)}</div>'
                       for n in row["notes"] if n.startswith("All selected"))
        blocks.append(f"""
<div class="block">
  <div class="name">{mono(row["name"], "rn")}{cap}</div>
  {strip(row, s, t, ruler=i == timed, row_at=r)}
  {verdict(row["claim"], row["name"], t, f"grid-row:{r} / span 2")}
  <div class="detail" style="grid-row:{r + 1}">{mono(row["detail"], "ink2")}</div>
  {note}
</div>""")
    body = f"""
<main>
  <header>
    <div class="kick ink3">Undo example, three revisions</div>
    <h1>How a promise gets its verdict</h1>
  </header>
  <section class="agreed">
    <div class="label">What we agreed</div>
    <div class="people">
      <div class="rq blue" data-blue data-v>“Give me ten seconds to undo a message.”</div>
      <div class="dc"><span class="ink3">The owner decided: </span><span data-v>{esc(rep["why"])}</span></div>
    </div>
    <div class="promise">{mono(f["kind"], "kind ink3")}<span class="pt" data-v>{esc(f["criterion"])}</span></div>
  </section>
  <section class="rows">
    <div class="cols"><span>What happened: {esc(s["rows"][0]["effect"])} at the receiver</span><span>Verdict</span></div>
    {"".join(blocks)}
  </section>
  <section class="judge">
    <div class="label">What stays with people</div>
    <div class="promise">{mono(j["kind"], "kind ink3")}<span class="pt" data-v>{esc(j["criterion"])}</span></div>
    <div class="jgrid"><div class="jr ink2" data-v>{esc(j["reason"])}</div>{verdict(dict(j, reason=None), "fixed", t)}</div>
  </section>
  <footer>{mono("python3 examples/comparison/demo.py --later", "ink3")}<span class="ink3">Advisory only. It reports and never blocks a merge.</span></footer>
</main>"""
    css = f"""
main{{padding:60px 64px 50px}}
.kick{{font-size:30px;line-height:40px}}
h1{{font-weight:720;font-size:64px;line-height:72px;letter-spacing:-0.024em;margin-top:6px}}
header{{padding-bottom:34px}}
section{{border-top:3px solid var(--ink)}}
.label{{font-size:30px;line-height:40px;color:var(--ink3);padding-top:18px}}
.people{{display:grid;grid-template-columns:auto 1fr;column-gap:56px;align-items:start;padding-top:12px}}
.rq{{font-weight:620;font-size:38px;line-height:46px;letter-spacing:-0.01em;white-space:nowrap}}
.dc{{font-size:30px;line-height:40px;padding-top:3px}}
.promise{{display:grid;grid-template-columns:180px 1fr;align-items:baseline;padding:22px 0 26px}}
.kind{{font-size:30px}}
.pt{{font-weight:620;font-size:42px;line-height:52px;letter-spacing:-0.012em}}
.rows{{border-top:2px solid var(--rule)}}
.cols,.block,.jgrid{{display:grid;grid-template-columns:{STRIP_W}px 1fr;column-gap:48px}}
.cols{{font-size:30px;line-height:40px;color:var(--ink3);padding-top:18px}}
.block{{padding:20px 0 28px;border-bottom:2px solid var(--rule)}}
.block:last-child{{border-bottom:0;padding-bottom:30px}}
.name{{grid-column:1 / -1;display:flex;align-items:baseline;gap:28px;padding-bottom:12px}}
.rn{{font-size:34px;line-height:44px;font-weight:600}}
.cap{{font-size:30px;line-height:40px}}
.ruler{{grid-column:1;grid-row:2;position:relative;height:44px}}
.ruler .mono{{font-size:30px;line-height:40px;position:absolute;top:0}}
.ruler .end{{right:0}}
.ruler .cl{{position:absolute;top:0;font-size:30px;line-height:40px;color:var(--ink2);white-space:nowrap}}
.ruler .cl .mono{{position:static;color:var(--ink2)}}
.strip{{grid-column:1;position:relative;height:64px}}
.strip .in{{position:absolute;top:12px}}
.strip .in .mono{{font-size:30px;line-height:40px}}
.detail{{grid-column:1;margin-top:14px}}
.detail .mono,.note .mono{{font-size:30px;line-height:40px}}
.note{{grid-column:1 / -1;margin-top:4px}}
.verdict{{grid-column:2;display:grid;grid-template-columns:52px 1fr;column-gap:20px;align-items:start;padding-top:6px}}
.vw{{display:block;font-size:34px;line-height:44px;font-weight:600}}
.why .mono{{font-size:30px;line-height:40px}}
.judge .promise{{padding-bottom:12px}}
.jr{{font-size:30px;line-height:40px;padding-bottom:34px}}
.judge .verdict{{padding-top:0}}
footer{{display:flex;justify-content:space-between;align-items:baseline;padding-top:18px;border-top:2px solid var(--rule);font-size:30px;line-height:40px}}
footer .mono{{font-size:30px}}
"""
    return page(f"Verdict strip ({theme})", W_README, None, t, body, css, radius=28)


# ---- README diagram: every promise, three revisions ------------------------------------------------------
REVS = ("missed", "leak", "fixed")
COL_KIND, COL_REV, COL_GAP = 188, 128, 20


def matrix(theme: str, rep: dict) -> str:
    """Each agreed promise down the side, the three Undo revisions across, one mark per cell.
    Rows whose verdict changes show the report's own detail lines underneath."""
    t = B.theme(theme)
    revs = rep["revisions"]
    rows = []
    for claim in revs["missed"]["claims"]:
        cells = {}
        for name in REVS:
            hit = next((c for c in revs[name]["claims"] if c["criterion"] == claim["criterion"]), None)
            if hit is None:
                raise SystemExit(f"{name} has no verdict for {claim['criterion']!r}; update build.matrix()")
            cells[name] = hit
        marks = "".join(f'<div class="cell" {cell_attrs(n, c["state"], c["criterion"])}>{B.glyph(B.KEY[c["state"]], 44, t)}</div>'
                        for n, c in cells.items())
        lines = []
        if len({c["state"] for c in cells.values()}) > 1:
            for n, c in cells.items():
                for i, d in enumerate(c["details"]):
                    why = mono(c["reason"], "ink3 r") if c["state"] == "unknown" and i == 0 else ""
                    lines.append(f'<div class="evl">{mono(n, "evr") if i == 0 else "<span></span>"}'
                                 f'<div>{mono(d, "ink2")}{why}</div></div>')
        elif claim["state"] == "decision needed" and claim.get("reason"):
            lines.append(f'<div class="open ink2" data-v>{esc(claim["reason"])}</div>')
        evidence = f'<div class="ev">{"".join(lines)}</div>' if lines else ""
        rows.append(f'<div class="mrow">{mono(claim["kind"], "kind ink3")}<div class="pt" data-v>{esc(claim["criterion"])}</div>'
                    f'{marks}{evidence}</div>')
    overall = "".join(f'<div class="cell" {cell_attrs(n, revs[n]["state"])}>{B.glyph(B.KEY[revs[n]["state"]], 44, t)}</div>'
                      for n in REVS)
    notes = []
    for n in REVS:
        said = []
        if rep["captions"].get(n):
            said.append(f'<div class="ink2" data-v>{esc(rep["captions"][n])}</div>')
        said += [f'<div>{mono(x, "ink2")}</div>' for x in revs[n]["notes"] if x.startswith("All selected")]
        if said:
            notes.append(f'<div class="rv">{mono(n, "evr")}<div>{"".join(said)}</div></div>')
    legend = "".join(f'<span class="li">{B.glyph(k, 30, t)}{mono(w)}</span>' for k, w, _, _ in B.VERDICTS)
    body = f"""
<main>
  <header>
    <div class="kick ink3">Undo example, each agreed promise, three revisions</div>
    <h1>A verdict for every promise</h1>
  </header>
  <section class="ask">
    <div class="rq blue" data-blue data-v>“Give me ten seconds to undo a message.”</div>
    <div class="dc"><span class="ink3">The owner decided: </span><span data-v>{esc(rep["why"])}</span></div>
  </section>
  <section class="matrix">
    <div class="mrow head"><span class="ink3 agreed">What we agreed</span><span class="ink3 happened">What happened</span>
      {"".join(f'<span class="rev" style="grid-column:{i + 3}">{mono(n)}</span>' for i, n in enumerate(REVS))}</div>
    {"".join(rows)}
    <div class="mrow total"><span class="ink3">Verdict</span><div class="ink2 tx">One per revision. The most serious state wins.</div>{overall}</div>
  </section>
  <section class="notes">{"".join(notes)}</section>
  <footer>
    <div class="legend">{legend}</div>
    <div class="cmd">{mono("python3 examples/comparison/demo.py --later", "ink3")}<span class="ink3">Advisory only. It reports and never blocks a merge.</span></div>
  </footer>
</main>"""
    cols = f"{COL_KIND}px 1fr {COL_REV}px {COL_REV}px {COL_REV}px"
    css = f"""
main{{padding:60px 64px 50px}}
.kick{{font-size:30px;line-height:40px}}
h1{{font-weight:720;font-size:64px;line-height:72px;letter-spacing:-0.024em;margin-top:6px}}
header{{padding-bottom:34px}}
section{{border-top:3px solid var(--ink)}}
.ask{{display:grid;grid-template-columns:auto 1fr;column-gap:56px;align-items:start;padding:22px 0 30px}}
.rq{{font-weight:620;font-size:38px;line-height:46px;letter-spacing:-0.01em;white-space:nowrap}}
.dc{{font-size:30px;line-height:40px;padding-top:3px}}
.mrow{{display:grid;grid-template-columns:{cols};column-gap:{COL_GAP}px;align-items:start;padding:18px 0 20px;border-bottom:2px solid var(--rule)}}
.mrow.head{{grid-template-rows:auto auto;padding:18px 0 14px}}
.head .agreed{{grid-column:1 / 3;grid-row:1;font-size:30px;line-height:40px}}
.head .happened{{grid-column:3 / -1;grid-row:1;font-size:30px;line-height:40px}}
.head .rev{{grid-row:2;padding-top:6px}}
.head .rev .mono{{font-size:30px;line-height:44px;font-weight:600}}
.kind{{font-size:30px;line-height:44px}}
.pt{{font-weight:600;font-size:32px;line-height:44px;letter-spacing:-0.012em}}
.cell{{padding-top:0}}
.ev{{grid-column:2 / -1;padding-top:12px}}
.evl,.rv{{display:grid;grid-template-columns:136px 1fr;column-gap:12px}}
.evl .mono,.rv .mono{{font-size:30px;line-height:40px}}
.evr{{font-weight:600}}
.r{{margin-left:28px}}
.open{{font-size:30px;line-height:40px}}
.mrow.total{{border-top:3px solid var(--ink);border-bottom:0;margin-top:-2px;padding:18px 0 20px;align-items:center}}
.total > span,.total .tx{{font-size:30px;line-height:40px}}
.notes{{border-top:2px solid var(--rule);padding:18px 0 22px;display:grid;row-gap:10px}}
.rv{{grid-template-columns:{COL_KIND}px 1fr;column-gap:{COL_GAP}px;font-size:30px;line-height:40px}}
footer{{border-top:2px solid var(--rule);padding-top:20px;display:grid;row-gap:14px}}
.legend{{display:flex;gap:40px}}
.li{{display:flex;align-items:center;gap:12px;white-space:nowrap}}
.li .mono{{font-size:30px;line-height:40px}}
.cmd{{display:flex;justify-content:space-between;align-items:baseline;font-size:30px;line-height:40px}}
.cmd .mono{{font-size:30px}}
"""
    return page(f"Diagram ({theme})", W_README, None, t, body, css, radius=28)


# ---- Explainer art: the orchestrator, the loop and the gates (docs/guide.md) -----------------------------------
# Every word on these pages is lifted from docs/guide.md, SKILL.md, references/agentic-orchestration.md or
# the helper scripts, and check.py holds each text node to that word for word (only a first letter may
# change case, for sentence case). Mono strings are what the helper prints or a file names. Rewording
# the docs breaks the check, which is the point: change the words here to match, never the other way.
ARROW = '<svg width="22" height="26" viewBox="0 0 22 26" aria-hidden="true"><path fill="currentColor" d="M0 0L22 13L0 26Z"/></svg>'
ARROW_DOWN = '<svg width="26" height="22" viewBox="0 0 26 22" aria-hidden="true"><path fill="currentColor" d="M0 0L26 0L13 22Z"/></svg>'
EXPLAINER_CSS = """
main{padding:60px 64px 52px}
.kick{font-size:30px;line-height:40px;color:var(--ink3)}
h1{font-weight:720;font-size:64px;line-height:72px;letter-spacing:-0.024em;margin-top:6px}
.lede{font-size:32px;line-height:42px;color:var(--ink2);margin-top:12px;max-width:1300px}
header{padding-bottom:34px}
section{border-top:3px solid var(--ink)}
footer{border-top:2px solid var(--rule);padding-top:18px;font-size:30px;line-height:40px;color:var(--ink2)}
.ah{display:block;color:var(--ink)}
"""


def explainer(title: str, theme: str, kicker: str, h1: str, lede: str, body: str, css: str) -> str:
    t = B.theme(theme)
    lede = f'<p class="lede">{esc(lede)}</p>' if lede else ""
    doc = f'<main><header><div class="kick">{esc(kicker)}</div><h1>{esc(h1)}</h1>{lede}</header>{body}</main>'
    return page(f"{title} ({theme})", W_README, None, t, doc, EXPLAINER_CSS + css, radius=28)


def kv(rows: list[tuple[str, str]]) -> str:
    """Label and value rows. A list value wraps between its items, never inside one ("stop-if-unsafe")."""
    def items(v: str) -> str:
        parts = v.split(", ")
        return " ".join(f'<span class="nw">{esc(x)}{"," if i < len(parts) - 1 else ""}</span>' for i, x in enumerate(parts))
    return "".join(f'<span class="k">{esc(k)}</span><span>{items(v)}</span>' for k, v in rows)


def orchestrator(theme: str) -> str:
    """SKILL.md §Orchestrator Layer: the main session decides, and hands each worker a brief."""
    def box(cls: str, name: str, rows: list[tuple[str, str]], note: str = "") -> str:
        note = f'<div class="nt">{esc(note)}</div>' if note else ""
        return f'<div class="box {cls}"><div class="bt">{esc(name)}</div><div class="kv">{kv(rows)}</div>{note}</div>'

    def hand(col: int) -> str:
        return (f'<div class="hand" style="grid-column:{col}"><span class="ln"></span><span class="chip">brief</span>'
                f'<span class="ln"></span><span class="ah">{ARROW_DOWN}</span></div>')

    fields = [("Goal", "the single outcome this worker owns."),
              ("Contract slice", "only the acceptance criteria and constraints this task touches."),
              ("Files", "the paths in scope; nothing else."),
              ("Commands", "how to build, test, and verify."),
              ("Done-check", "the observable condition that ends the task.")]
    body = f"""
<section class="org">
  {box("orch", "Orchestrator (main session)", [
      ("Sees", "full skill, references, repo"),
      ("Owns", "task class, context map, contract, right-size rung, plan, model routing, verdict on findings, stop-if-unsafe"),
      ("Model", "frontier reasoning")])}
  {hand(1)}{hand(2)}
  {box("w1", "Implementer", [("Sees", "a one-screen brief only"), ("Owns", "one narrow execution task"),
                             ("Model", "strong code-specialized")])}
  {box("w2", "Reviewer", [("Sees", "a one-screen brief only"), ("Owns", "one narrow execution task"),
                          ("Model", "a different model family")],
       "The reviewer must be fresh context and cannot be the implementer.")}
</section>
<section class="brief">
  <div class="label">Brief, not context</div>
  <div class="defs">{"".join(f'<span class="term">{esc(k)}</span><span class="def">{esc(v)}</span>' for k, v in fields)}</div>
</section>
<footer>One screen max. No skill text, no references, no repository tour.</footer>"""
    css = """
.org{display:grid;grid-template-columns:1fr 1fr;column-gap:40px;padding:40px 0 44px}
.box{border:3px solid var(--ink);padding:24px 30px 28px}
.orch{grid-column:1 / -1}
.w1{grid-column:1}
.w2{grid-column:2}
.bt{font-weight:680;font-size:40px;line-height:48px;letter-spacing:-0.012em;padding-bottom:8px}
.kv{display:grid;grid-template-columns:96px 1fr;column-gap:18px;row-gap:10px;font-size:30px;line-height:40px}
.kv .k{color:var(--ink3)}
.nw{white-space:nowrap}
.nt{font-size:30px;line-height:40px;color:var(--ink2);margin-top:18px;padding-top:14px;border-top:2px solid var(--rule)}
.hand{grid-row:2;justify-self:center;display:flex;flex-direction:column;align-items:center;height:132px}
.hand .ln{flex:1;width:4px;background:var(--ink)}
.chip{border:3px solid var(--ink);padding:0 16px;font-size:30px;line-height:42px}
.label{font-size:30px;line-height:40px;color:var(--ink3);padding-top:18px}
.defs{display:grid;grid-template-columns:250px 1fr;row-gap:8px;padding:14px 0 24px}
.term{font-weight:620;font-size:32px;line-height:42px}
.def{font-size:30px;line-height:42px;color:var(--ink2)}
"""
    return explainer("Orchestrator layer", theme, "Orchestrator layer", "The main session is the orchestrator",
                     "It thinks hard and makes every decision; workers only execute.", body, css)


LOOP = [  # docs/guide.md §The loop, visualized: phase, machine sub-steps, what terminates it
    ("PLAN", ["INTAKE", "EXPLORE", "MINIMALITY_GATE", "PLAN"],
     "Terminates when the plan (and, for non-trivial work, the validation contract) exist and are checkable."),
    ("EXECUTE", ["IMPLEMENT_SLICE", "VERIFY"],
     "Terminates when the smallest sufficient checks pass with recorded evidence."),
    ("REVIEW", ["REVIEW", "PACKAGE", "RETROSPECT"],
     "Terminates when a fresh-context reviewer has checked the diff against the validation contract and, "
     "for non-trivial work, a completion record exists."),
]
LOOP_PAD, LOOP_TOP, TRACK_H = 64, 44, 64      # gutter for the return path, section top, track row height


def loop(theme: str) -> str:
    """The three phases in reading order, each ending at its gate, with lessons carried back to PLAN."""
    track = "".join(f'<div class="ph">{mono(name, "pn")}<span class="ln"></span><span class="ah">{ARROW}</span>'
                    f'<span class="gate"></span></div>' for name, _, _ in LOOP)
    cols = "".join(f'<div class="col"><div class="steps">{"".join(mono(s) for s in steps)}</div>'
                   f'<div class="ends">{esc(ends)}</div></div>' for _, steps, ends in LOOP)
    mid = LOOP_TOP + TRACK_H // 2
    body = f"""
<section class="loop">
  <span class="ret"><span class="rl">durable lessons</span></span>
  <span class="tail"></span><span class="lead"></span><span class="ah in">{ARROW}</span>
  <div class="track">{track}</div>
  <div class="cols">{cols}</div>
</section>
<footer>The right-size gate runs twice: once in PLAN to choose the smallest approach, once in REVIEW to confirm nothing crept in.</footer>"""
    css = f"""
.loop{{position:relative;padding:{LOOP_TOP}px {LOOP_PAD}px 84px}}
.track,.cols{{display:grid;grid-template-columns:repeat(3,1fr)}}
.ph{{display:flex;align-items:center;height:{TRACK_H}px}}
.ph + .ph,.col + .col{{padding-left:28px}}
.pn{{font-size:40px;line-height:48px;font-weight:600;padding-right:22px}}
.ph .ln{{flex:1;height:4px;background:var(--ink)}}
.gate{{flex:none;width:10px;height:{TRACK_H}px;background:var(--ink)}}
.col{{padding-top:20px;padding-right:36px}}
.steps .mono{{display:block;font-size:30px;line-height:40px;color:var(--ink2)}}
.ends{{font-size:30px;line-height:40px;margin-top:18px}}
.ret{{position:absolute;left:12px;right:12px;top:{mid - 2}px;bottom:34px;border:4px solid var(--ink);border-top:0}}
.rl{{position:absolute;left:{LOOP_PAD + 8}px;bottom:-22px;padding:0 16px;background:var(--ground);font-size:30px;line-height:40px;color:var(--ink2)}}
.tail{{position:absolute;right:12px;width:{LOOP_PAD - 12}px;top:{mid - 2}px;height:4px;background:var(--ink)}}
.lead{{position:absolute;left:12px;width:20px;top:{mid - 2}px;height:4px;background:var(--ink)}}
.ah.in{{position:absolute;left:30px;top:{mid - 13}px}}
"""
    return explainer("The loop", theme, "The loop, visualized", "Verification is what terminates a phase",
                     "Three phases, smallest-safe-first, each closed by its own verification gate before the next may start.",
                     body, css)


VERIFY_CMD = "python3 scripts/quality_loop.py verify .quality-loop/agent-record.json --red-green"
GATES = [  # the sections `verify` prints, in its order; helper-integrity is informational, so not a gate
    ("PASS", "verify-gates (record + diff)", "record-shape gates, diff-grounded reality checks", None),
    ("PASS", "diff-audit", "flags secrets, including untracked files and test-weakening, dependency edits, "
                           "migrations, and oversized diffs", None),
    ("FAIL", "run-evidence (re-execution)", "re-executes recorded pass commands",
     "command passed against old source with the proposed tests"),
    ("PASS", "AC coverage", "each acceptance criterion names the check that proves it", None),
]
GATE_MARK = {"PASS": "sup", "FAIL": "con"}


def gates(theme: str) -> str:
    """The legacy gates do block: one failing section fails verify. Marks, never ticks."""
    t = B.theme(theme)

    def mark(word: str) -> str:
        return f'<div class="gm"><span class="bk">{B.glyph(GATE_MARK[word], 48, t)}</span></div>'

    rows = "".join(
        f'<div class="gr" data-gate="{word}"><span class="rail"></span>{mark(word)}{mono(word, "gw")}'
        f'<div class="gc">{mono(name, "gn")}<div class="gd">{esc(what)}</div>'
        f'{mono(detail, "gx") if detail else ""}</div></div>' for word, name, what, detail in GATES)
    overall = "FAIL" if any(word == "FAIL" for word, *_ in GATES) else "PASS"
    body = f"""
<section class="gates">
  <div class="entry"><div class="lab">Verify (one command)</div>{mono(VERIFY_CMD, "cmd")}</div>
  {rows}
  <div class="gr overall" data-gate="{overall}" data-overall><span class="rail"></span>{mark(overall)}
    <div class="gc">{mono("Overall: " + overall, "gn")}<div class="gd ink">A hollow test that stays green on both sides blocks the change.</div></div></div>
</section>
<footer><span>The opt-in compare report is advisory.</span> <span>The existing gates keep their own result.</span></footer>"""
    css = """
.gates{padding:8px 0 22px}
.entry{padding:20px 0 22px}
.gr{position:relative;display:grid;grid-template-columns:64px 104px 1fr;column-gap:24px;padding:20px 0 22px}
.gr::before{content:"";position:absolute;left:88px;right:0;top:0;border-top:2px solid var(--rule)}
.gr.overall::before{border-top:3px solid var(--ink)}
.rail{position:absolute;left:30px;width:4px;top:0;bottom:0;background:var(--ink)}
.overall .rail{bottom:auto;height:44px}
.lab{font-size:30px;line-height:40px;color:var(--ink3)}
.cmd{display:block;font-size:30px;line-height:44px}
.gm{position:relative;z-index:1;display:flex;justify-content:center;align-items:flex-start}
.bk{display:block;background:var(--ground)}
.gw{font-size:30px;line-height:48px;font-weight:600}
.gn{display:block;font-size:34px;line-height:48px;font-weight:600}
.gd{font-size:30px;line-height:40px;color:var(--ink2);margin-top:2px}
.gd.ink{color:var(--ink)}
.gx{display:block;font-size:30px;line-height:40px;color:var(--ink2);margin-top:6px}
.overall .gc{grid-column:2 / -1}
"""
    return explainer("The gates", theme, "What it enforces and what it does not", "The gates are executable, not advisory",
                     "", body, css)


# ---- Social card --------------------------------------------------------------------------------------
def social() -> str:
    t = B.theme("light")
    items = "".join(f'<span class="si">{B.glyph(k, 42, t)}{mono(w)}</span>' for k, w, _, _ in B.VERDICTS)
    body = f"""
<main>
  <div class="top"><div class="lockup">{B.lockup_svg(t, title="")}</div><span class="os ink3">Open source · MIT</span></div>
  <div class="mid">
    <h1>Unknown is not a pass.</h1>
    <p class="ink2">A verdict for every promise. Agree on what the change must do, then check what actually happened.</p>
  </div>
  <div class="foot">{items}</div>
</main>"""
    css = """
main{position:absolute;inset:0;padding:56px 76px 58px 80px;display:grid;grid-template-rows:auto 1fr auto;grid-template-columns:minmax(0,1fr)}
.top{display:flex;justify-content:space-between;align-items:center}
.lockup svg{height:96px;width:auto;margin-left:-11px}
.os{font-size:30px}
.mid{align-self:center}
h1{font-weight:780;font-size:110px;line-height:108px;letter-spacing:-0.03em;margin-left:-5px;white-space:nowrap}
p{font-size:34px;line-height:44px;font-weight:500;letter-spacing:-0.006em;margin-top:26px;max-width:1000px}
.foot{display:flex;gap:32px;border-top:3px solid var(--ink);padding-top:28px}
.si{display:flex;align-items:center;gap:12px;white-space:nowrap}
.si .mono{font-size:30px}
"""
    return page("Social preview", 1280, 640, t, body, css)


# ---- Pages that draw the SVG files themselves (inlined, so a page's hash covers its picture) ---------------
def svg_page(svg: str, w: int, h: int, ground: str = "transparent", fit: float = 1.0) -> str:
    data = base64.b64encode(svg.encode()).decode()
    iw, ih = round(w * fit), round(h * fit)
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>*{{margin:0}}'
            f'html,body{{background:{ground};width:{w}px;height:{h}px;overflow:hidden}}'
            f'body{{display:flex;align-items:center;justify-content:center}}'
            f'img{{display:block;width:{iw}px;height:{ih}px}}</style></head><body>'
            f'<img src="data:image/svg+xml;base64,{data}" alt=""></body></html>')


# ---- Build ---------------------------------------------------------------------------------------------
def svg_files() -> dict[Path, str]:
    head = '<?xml version="1.0" encoding="UTF-8"?>\n'
    return {
        BRAND / "mark.svg": head + B.mark_svg(B.PAPER) + "\n",
        BRAND / "mark-dark.svg": head + B.mark_svg(B.GRAPHITE) + "\n",
        BRAND / "mark-24.svg": head + B.mark24_svg() + "\n",
        BRAND / "favicon.svg": head + B.favicon_svg() + "\n",
        BRAND / "lockup-light.svg": head + B.lockup_svg(B.PAPER, width=960) + "\n",
        BRAND / "lockup-dark.svg": head + B.lockup_svg(B.GRAPHITE, width=960) + "\n",
    }


def html_pages(rep: dict, data: dict) -> dict[str, tuple[str, int, int | None]]:
    """README art and the social card: measured in Chrome, then checked."""
    s = story(rep)
    return {
        **{f"{name}{size}-{theme}": (chart(theme, name, data, compact=bool(size)), W_README, None)
           for name in ("undo", "merge") for size in ("", "-mobile") for theme in ("light", "dark")},
        "readme-hero-light": (hero("light"), W_README, None),
        "readme-hero-dark": (hero("dark"), W_README, None),
        "diagram-light": (matrix("light", rep), W_README, None),
        "diagram-dark": (matrix("dark", rep), W_README, None),
        "verdict-strip-light": (verdict_strip("light", s, rep), W_README, None),
        "verdict-strip-dark": (verdict_strip("dark", s, rep), W_README, None),
        **{f"{name}-{theme}": (draw(theme), W_README, None)
           for name, draw in (("orchestrator", orchestrator), ("loop", loop), ("gates", gates))
           for theme in ("light", "dark")},
        "social": (social(), 1280, 640),
    }


def lockup_size(width: int = 1200) -> tuple[int, int]:
    _, _, vw, vh = B.lockup_geometry()["view"]
    return width, round(width * vh / vw)


AVATAR_FIT = 0.64          # the squares' box is 64% of the avatar, so a circle crop keeps every corner


def logo_pages() -> dict[Path, tuple[str, int, int]]:
    """PNG versions of the logo files, each drawn from the SVG text the build writes."""
    svg = svg_files()
    lw, lh = lockup_size()
    avatar = AVATAR_FIT * B.MARK_BOX / B.SPAN
    return {
        BRAND / "mark-512.png": (svg_page(svg[BRAND / "mark.svg"], 512, 512), 512, 512),
        BRAND / "mark-1024.png": (svg_page(svg[BRAND / "mark.svg"], 1024, 1024), 1024, 1024),
        BRAND / "avatar-1024.png": (svg_page(svg[BRAND / "mark.svg"], 1024, 1024, B.PAPER["ground"], avatar), 1024, 1024),
        BRAND / "favicon-32.png": (svg_page(svg[BRAND / "favicon.svg"], 32, 32), 32, 32),
        BRAND / "lockup-light.png": (svg_page(svg[BRAND / "lockup-light.svg"], lw, lh), lw, lh),
        BRAND / "lockup-dark.png": (svg_page(svg[BRAND / "lockup-dark.svg"], lw, lh), lw, lh),
        # Browser theme and GitHub appearance can differ. Keep mobile ink on its own ground.
        **{BRAND / f"header-{theme}.png": (svg_page(svg[BRAND / f"lockup-{theme}.svg"], lw, lh, ground), lw, lh)
           for theme, ground in B.README_GROUND.items()},
    }


MANIFEST = IMAGES / "manifest.json"


def sha(data: bytes | str) -> str:
    return hashlib.sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def fingerprint(doc: str) -> str:
    """A page's hash without the machine's own paths, so any checkout gets the same value."""
    return sha(doc.replace(B.SANS_FILE.as_uri(), "FONT").replace(B.MONO_FILE.as_uri(), "FONT"))


def rel(path: Path) -> str:
    return path.relative_to(B.ROOT).as_posix()


def inputs() -> dict[str, str]:
    """Files the pictures depend on that their pages only refer to."""
    return {rel(f): sha(f.read_bytes()) for f in (B.SANS_FILE, B.MONO_FILE)}


def write_manifest(renders: dict[Path, str]) -> None:
    files = {rel(png): dict(page=fp, png=sha(png.read_bytes())) for png, fp in sorted(renders.items())}
    MANIFEST.write_text(json.dumps(dict(
        about="Written by docs/brand/src/build.py. For each picture: the hash of the page that draws it "
              "and of the PNG itself. build.py --check fails when either no longer matches.",
        inputs=inputs(), files=files), indent=1) + "\n")


def build(report: str, work: Path, shoot: bool) -> tuple[dict, dict, dict]:
    """Write SVGs, render PNGs, return each page and its measurements for the checks."""
    rep = parse(report)
    if shoot:
        for path, text in svg_files().items():
            path.write_text(text)
    pages, logos = html_pages(rep, chart_data(report, work)), logo_pages()
    sizes = {}
    for name, (doc, w, h) in pages.items():
        (work / f"{name}.html").write_text(doc)
        sizes[name] = (w, h or 4000)
    results = measure_pages(work, sizes)
    if shoot:
        for name, (_, w, h) in pages.items():
            screenshot(work / f"{name}.html", w, h or results[name]["height"], IMAGES / f"{name}.png")
        for png, (doc, w, h) in logos.items():
            f = work / f"{png.name}.html"
            f.write_text(doc)
            screenshot(f, w, h, png)
        renders = {IMAGES / f"{name}.png": fingerprint(doc) for name, (doc, _, _) in pages.items()}
        renders.update({png: fingerprint(doc) for png, (doc, _, _) in logos.items()})
        write_manifest(renders)
    return results, pages, logos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="verify the committed files without rebuilding")
    ap.add_argument("--wordmark", action="store_true",
                    help="re-outline the name from the font first (needs fontTools), then build")
    args = ap.parse_args(argv)
    if args.check and args.wordmark:
        ap.error("--wordmark rebuilds; it cannot be combined with --check")
    if args.wordmark:
        B.write_wordmark()
    import check  # noqa: E402  (kept beside this file)
    with tempfile.TemporaryDirectory() as tmp:
        report = real_report(Path(tmp))
        results, pages, logos = build(report, Path(tmp), shoot=not args.check)
        failures = check.run(report, results, pages, logos, Path(tmp))
    for line in failures:
        print("FAIL", line)
    print(f"{'checked' if args.check else 'built and checked'}: {len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
