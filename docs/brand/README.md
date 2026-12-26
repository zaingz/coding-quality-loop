# Proofmarks: the Coding Quality Loop brand kit

```sh
python3 docs/brand/src/build.py           # rebuild every file below, then check them
python3 docs/brand/src/build.py --check   # check the committed files, build nothing
```

Neither command needs anything installed beyond Python 3.10+ and a headless Chrome. Only a
change to the font or to the wordmark's settings needs fontTools, and then only this once:

```sh
uv run --no-project --with fonttools python3 docs/brand/src/build.py --wordmark
```

The brand is the product's own output. CQL's compare report gives each agreed promise one
of four verdicts, and the brand draws those verdicts as marks. The logo is the four marks as
a 2 × 2 key, read in report order. The name stays "Coding Quality Loop".

- Tagline: **Unknown is not a pass.**
- Identity line: **A verdict for every promise.**

A green tick says "the tests passed". CQL says something narrower: this promise was observed
and held, this one broke, this one was never checked, and this one is a person's call. The
marks keep those four apart, so the brand never uses a tick.

## The four marks

| Mark | Report word | Meaning | Character | Colour |
| --- | --- | --- | --- | --- |
| ■ | supported | what happened matches what we agreed | U+25A0 | ink |
| ⊠ | contradicted | what happened breaks what we agreed | U+22A0 | red, the only red |
| □ | unknown | no evidence, so never counted as a pass | U+25A1 | ink, left empty and held |
| ◇ | decision needed | the call stays with people | U+25C7 | blue, people only |

They are plain Unicode, so the same marks work in a terminal, in Markdown and in a PR comment.
Always put the word next to the mark.

Drawn marks use the film's geometry (`media/explainer/assets/proofmarks.js`): a 24-unit box,
outer edge 2 to 22, stroke 2.5, mitred corners. The X stops at 5.75, half a stroke inside the
frame. The diamond is the frame turned 45° and scaled by 11.2 / 14.14, so its points overshoot
the squares a little and it looks the same size. `check.py` fails if the film and the kit drift
apart, in geometry or in the ink, red and blue hexes.

⊠ keeps the film's 2.5 stroke and 5.75 clip. The judges asked for a heavier ⊠ with the X
running to the corners; the kit keeps film parity instead. In art, red carries ⊠; in motion,
the two held strokes do. A heavier ⊠ must change `proofmarks.js` and `brand.py` together.

## The logo

■ ⊠ / □ ◇, cell c, gap 0.286 c. It is all ink except the blue diamond. The logo's ⊠ stays ink,
because a red corner in a logo reads as an error.

The wordmark is Mona Sans at weight 720, width 100, optical size 72, tracking −1.8%, sentence
case. It is set once and stored as outlines in `src/wordmark.json`, so the lockups need no font
and the build needs no fontTools. The mark is 0.86 em tall, centred on the capitals, 0.32 em
from the name.

| File | Use |
| --- | --- |
| `mark.svg`, `mark-dark.svg` | the mark on light or dark grounds, 32 px and up |
| `mark-24.svg` | hand-hinted 24 px cut (10 px cells, 3 px gap, 1 px strokes), for light grounds |
| `favicon.svg` | hand-hinted 16 px cut (7 px cells, 2 px gap, 1 px strokes) on an opaque paper tile |
| `favicon-32.png` | the same favicon as PNG, at 32 px |
| `mark-512.png`, `mark-1024.png` | the mark as PNG, transparent |
| `avatar-1024.png` | the mark at 64% on paper, for avatars; a circle crop keeps every corner |
| `lockup-light.svg`, `lockup-dark.svg` (+ `.png`) | mark and name together |
| `header-light.png`, `header-dark.png` | Compact README header with an opaque background for phones |
| `../images/brand/readme-hero-{light,dark}.png` | README header, 1660 px wide (2x of GitHub's 830 px column) |
| `../images/brand/undo-{light,dark}.png` | Sequences passed and the separate promise about recipient notifications |
| `../images/brand/merge-{light,dark}.png` | Push times and the result of Undo on each branch, their merge and the correction |
| `../images/brand/diagram-{light,dark}.png` | Outcome guide diagram: every Undo promise across missed, leak and fixed |
| `../images/brand/verdict-strip-{light,dark}.png` | one promise's time window across the three revisions, for `docs/outcomes.md` and the film's leak beat |
| `../images/brand/orchestrator-{light,dark}.png` | Field guide orchestrator layer: the main session hands a brief to the implementer and to the reviewer, a different model family |
| `../images/brand/loop-{light,dark}.png` | Field guide loop: PLAN, EXECUTE and REVIEW in order, each ending at its gate, with durable lessons carried back to PLAN |
| `../images/brand/gates-{light,dark}.png` | Field guide enforcement: the sections `verify` prints, ■ PASS and ⊠ FAIL, where one failing gate fails the change |
| `../images/brand/social.png` | 1280 × 640 social preview |
| `../images/brand/manifest.json` | hashes that let `--check` spot stale art (written by the build) |

Sizes. Pixel cuts are sharp only at their own size or exactly twice it: `favicon.svg` at 16
or 32 px, `mark-24.svg` at 24 or 48 px. Between those sizes, and at 1.5x screens, they distort.
`mark.svg` blurs its X at 28 px and below, so use it from 32 px up.

The favicon sits on an opaque paper tile, so it reads on light and dark tabs alike. There is no
colour-scheme switch: that follows the system theme, not the tab colour, and drew a near-white
favicon on light tabs. On a dark tab the tile's edge meets the outer edges of the marks, so the
filled mark reads as a notch in the tile. A 1 px paper margin would fix that but shrinks the cells
to 6 px, where the X becomes a dot. At 16 px the X reads as a dice five; that is accepted.

The README hero draws its own lockup in pixels (`brand.lockup_px`): 32 px cells, 4 px strokes
and a 10 px gap at 2x, placed on even pixels, so the mark stays sharp when GitHub halves it.

## Tokens

| Token | Paper | Graphite | Carries |
| --- | --- | --- | --- |
| ground | `#FFFFFF` | `#0B0E13` (README art: `#0D1117`) | the frame |
| sheet | `#F3F4F6` | `#141921` | panels |
| sheet-2 | `#E9ECF0` | `#1A202A` | raised rows |
| ink | `#0B0E13` | `#E6E8EC` | every word to read, every line, ■ |
| ink-2 | `#4B5563` | `#A3ABB8` | secondary text |
| ink-3 | `#646B78` | `#8A93A1` | labels, kinds, times |
| rule | `#D9DDE3` | `#2A313B` | 2 px hairlines |
| blue | `#1B5FC1` | `#7CC4FF` | people only: the request, ◇ (and, in the film, the owner's decision) |
| red | `#D9363E` | `#F87171` | ⊠ only |

README art uses GitHub's own grounds, `#FFFFFF` and `#0D1117`, inside a panel with 28 px
corners. On GitHub's default themes the edge disappears. On dark-dimmed it reads as a card,
and opened on its own it is still readable. The film keeps graphite `#0B0E13`.

There is no green and no amber. Colour goes on the mark, never on the verdict word. Promise
text and the owner's decision are ink in README art, because regular-weight blue text on GitHub
looks like a link. The quoted request stays blue. Contrast on the README grounds: red 4.6:1 on
white and 6.8:1 on `#0D1117`; blue 6.1:1 and 10.1:1; ink-3 5.4:1 and 6.1:1.

The one green a visitor sees is the live evals badge. It is GitHub's own status, not brand
art, so it stays as GitHub draws it. (A shields.io status badge with `labelColor=0B0E13` would
match the others, but it is the owner's call.)

## Type

Mona Sans (variable) sets words. Monaspace Neon (variable) sets what the product printed, with
`calt` and `liga` off. Both are OFL and live in `media/explainer/assets/fonts/`.

Monospace is verbatim. Every mono string in the art is a real report line, a real command or a
real file, and `check.py` compares each one with the live report, `README.md` and
`docs/outcomes.md`. Use sentence case, no letter-spaced capitals, and left alignment (the film's
end-card lockup is the one centred thing). Nothing meant to be read goes under 30 px in 2x art,
which is 15 px on GitHub next to its 16 px body text.

## Motion

1. **Ink lands, it never glows.** Things arrive on long ease-outs, then stop dead.
2. **Empty is held.** An unknown box never moves toward a pass.
3. **Play in reading order.** Left to right, top to bottom, in the order the voice says it.

The verbs are in `proofmarks.js`: draw (a promise arrives empty), fill (supported), strike
(contradicted), nothing (unknown), turn (a person decides). For the film: the missed beat can cut
to the real test line `self.assertTrue(journey(9_999)[0])` beside the held empty box, the leak
beat can use the verdict strip's time window, and if the loop appears it is a plain ink ring with
no ticks. Promises may stay blue in the film, since nothing there is clickable.

## The README header

The [README](../../README.md) uses the compact lockup at all widths.
Each `<picture>` selects a light or dark version. GitHub can use a different
theme from the device. Keep the `version-X.Y.Z` badge in sync with the
release. The release parity check reads it.

The README charts use saved observations from the same demo run as the
verdict marks. At 600 px and below, the `-mobile` variants stack each row
to keep the labels readable. The bar length shows how many sequences satisfied the checks
in that revision. The verdict beside it concerns only the cancelled push.
The merge timeline plots push events over the observed window. Its vertical
line marks the five-second Undo attempt.

The [outcome guide](../outcomes.md) pairs the single promise strip with an
expandable matrix of all seven promises. The guide also tells the story in
text for readers using small screens or assistive technology.

## Explainer art

The orchestrator, loop and gates pictures in [the field guide](../guide.md) replaced three illustrations in the old
style (glow, ticks, green, letter-spaced capitals). Each uses the same `<picture>` block at
`width="830"`. They say only what the repo says: every text node on them is lifted word for word
from `docs/guide.md`, `SKILL.md`, `references/agentic-orchestration.md`, `scripts/quality_loop.py` or
`scripts/quality_loop_reality.py`, and only a first letter may change case. The pictures' own alt
text does not count as a source. When those files are reworded, the check fails and the words in
`build.py` change to match.

- Orchestrator: ink only. Agents are not people, so no blue, and the reviewer's difference is
  stated in words ("a different model family"), never in colour.
- Loop: a plain ink sequence. A gate is an ink bar, not a tick or a filled mark.
- Gates: the legacy gates do block, so a failing gate may stop a change. A passing gate is ■ next
  to `PASS`, a failing one is ⊠ next to `FAIL`, and the overall result is `FAIL` when any gate
  fails. The compare report is named only as advisory; it never blocks anything here.

## Do and don't

Do:

- Put README art in a `<picture>` so each theme gets its own file, as above.
- In a terminal, if the CLI adopts the marks: the mark goes before the existing word, colour only
  on a TTY, honour `NO_COLOR`, and use ANSI 16-colour blue so light terminals stay readable.
  This is not built yet.

Don't:

- Use a tick, green, amber, gradients, glow, shadows on paper, pills or letter-spaced capitals.
- Colour a verdict word, a promise or the logo's ⊠.
- Animate an empty box toward full.
- Put company or host names, version numbers, speed or bug counts, or "guarantee" in the art.
  The one exception: the launch film may name the supported hosts once, as a compatibility line,
  `Claude Code · Codex · Droid`, set in mono and ink-3. README art and the kit's files never do.
- Show the report blocking a merge. It is advisory and never blocks.
- Copy report text into the art by hand. Change the generator instead.

## Regenerate

`python3 docs/brand/src/build.py` runs `python3 examples/comparison/demo.py --later --out`
with a temporary destination. It reads the printed report and the saved JSON,
builds the pages and SVGs, renders them with headless Chrome, writes every file above plus `manifest.json`, and runs
the checks. Two rebuilds give byte-identical files, also from another checkout path. If the
report loses the `missed`, `leak` or `fixed` revisions, a promise's verdict, the unknown promise
in `missed` or an expected detail line, the build stops and says what to update.

It looks for Chrome as `chrome-headless-shell`, `chromium`, `google-chrome`, in the HyperFrames
cache and at `/Applications/Google Chrome.app`; set `CHROME=/path/to/binary` to choose. Fonts are
found from the script's own folder, so the repo can live anywhere.

- `src/brand.py`: tokens, glyph geometry, the logo, the 16 and 24 px cuts, the hinted hero
  lockup, the wordmark.
- `src/wordmark.json`: the name's outlines, with the font's hash and the settings used.
- `src/build.py`: report parsing, the pages, rendering, the manifest.
- `src/check.py`: the checks.

## Verify

`python3 docs/brand/src/build.py --check` builds nothing. It reruns the demo, rebuilds each page
in memory, measures it in Chrome and reads every pixel of the committed PNGs.
Chrome measures the layouts in one run, loading one fresh frame at a time
with the original viewport size. Every page must report its measurements.
Pixel scans and screenshots still run separately so Chrome can release each
decoded image. After changing layout measurement, rebuild in a clean checkout
and check that `git diff -- docs/images/brand docs/brand` shows no generated
file changes.

The checks fail when

- a picture is stale: its page now hashes differently from `manifest.json`, the PNG was changed
  by hand, a font changed, an SVG file differs from what the source writes, or `wordmark.json`
  no longer matches the font or `brand.WORDMARK`
- a drawn verdict is not the report's: each mark's revision, promise and state are compared with
  the report, parsed in `check.py` on its own, and the pixels at the mark's centre and left edge
  must look like that mark; the diagram must draw every promise of the three revisions
- a mono or verbatim string is not in the report, `README.md` or `docs/outcomes.md`
- an explainer picture has a word that is not in `docs/guide.md`, `SKILL.md`,
  `references/agentic-orchestration.md` or the helper scripts, or a mono string that is not
  verbatim from them
- a gate's mark does not match its word (■ for `PASS`, ⊠ for `FAIL`, in the pixels too), or the
  overall result does not follow from the gates
- any text is under 30 px, a font the page uses did not load, or content overflows the frame or
  any box inside it
- a page draws text inside an inline SVG, where the size floor cannot see it
- a red pixel is outside a ⊠, a blue pixel is outside ◇ or the people's own words, or any
  other hue appears
- a logo file has any red at all
- README art is not on `#FFFFFF` or `#0D1117` with transparent corners, or a size is wrong
- the hero's mark does not start on even pixels
- the favicon has no opaque paper tile, has a colour-scheme switch, or lets a light or dark tab
  show through at 16 px
- an SVG uses text, fonts or outside references, or has no title
- the glyph geometry or the ink, red and blue hexes no longer match `proofmarks.js`
- the builder's grounds, floor or colours differ from the values written in `check.py`
- the art shows a tick, a version number, a company name or "guarantee", or a page uses glow
  (shadows, blur, gradients or SVG filters)

Run it in CI on changes to `docs/brand/**`, `docs/images/brand/**`, `examples/comparison/**`,
`scripts/**`, `skills/**`, `README.md`, `SKILL.md`, `references/agentic-orchestration.md`,
`docs/outcomes.md`, `docs/guide.md` and `media/explainer/assets/**`.
It needs only Python and Chrome. Page heights are measured in Chrome, so pilot it once on the CI
machine before relying on it.

Then look. Open the README art at 830 px on white and on `#0D1117`, the favicon at 16 px in a
light and a dark tab, and the social card at 400 px. The checks catch broken rules, not bad taste.
