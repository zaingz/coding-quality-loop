# What did the change actually do?

The comparison answers a small question. Given the same accepted examples,
what reached the user on each revision? The host investigates the journey
and chooses the checks. Ordinary tests collect values. CQL reads only the
named observations and reports gaps. Owners decide what matters and whether
to merge. The comparison is opt-in, local and advisory. See the
[verification record](comparison-verification.md) for results and limits.

## Try a real change

From a checkout of this revision with Git and Python 3.10+ on Linux or
macOS, run the following command for full reports. Omit `--later` for a short
preview. The demo runs in temporary Git repositories and needs no model, account
or network connection. Only `--out` installs the project helpers in the copies you keep.

```sh
python3 examples/comparison/demo.py --later
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/brand/verdict-strip-dark.png">
  <img src="images/brand/verdict-strip-light.png" width="830" alt="How a promise gets its verdict, Undo example. Agreed: Give me ten seconds to undo a message. Absence promise: cancellation at 9,999 ms prevents push, including retries. missed: push unobserved, so unknown (missing observation), although all selected candidate commands passed. leak: push at 10000 ms, so contradicted. fixed: no push through 13000 ms, so supported. Can people find and understand Undo after returning? stays decision needed.">
</picture>

To keep the projects and JSON, use a new output directory. From the CQL
checkout run

```sh
work=$(mktemp -d)
python3 examples/comparison/demo.py --later --out "$work/builds"
cd "$work/builds/undo"
python3 scripts/quality_loop.py brief
python3 scripts/quality_loop.py compare --base gap_base --candidate missed
python3 scripts/quality_loop.py compare --base start --candidate leak --candidate fixed --json
python3 -m unittest test_messages
```

The installed path and the source path use the same reader. Replace the
candidate with your own commit to rerun. Uncommitted files are excluded.
The replay line pins the Git IDs. A project install uses its local script.
For a packaged command put the reviewed `cql` binary on `PATH`. For an
external Python runner or an Action report, set `CQL_ROOT` once to the
trusted CQL checkout so the command can run without publishing local
paths or relying on a script supplied by the candidate. For example,
run `export CQL_ROOT="$PWD"` in the CQL checkout before moving to the
project. Use the same version for replay. The JSON includes individual cases,
observations, time windows, commands, decision and observer hashes, runtime
and environment. Use `--output new.json` for a new evidence file alongside
the human view. Keep evidence outside the checkout. It is disposable.
`--summary` prints the same result as a GitHub job summary.

To inspect the saved evidence, run `npx coding-quality-loop@8.0.0 dashboard`
in the disposable project. Open the printed address, choose **Outcomes** and
select the JSON file. Opening the report runs no project code. Starting the
[dashboard](control-plane.md) indexes local session metadata.

## Why start with a decision?

"Give me ten seconds to undo a message." A hidden sender bubble might look
right while a recipient has already read a preview. Withholding both
channels until the server deadline prevents that disclosure and delays
ordinary delivery. We recommend withholding. If unresolved, ask whether
the delay is acceptable. Here the owner already chose it.

- The server starts the clock on acceptance. At 9,999 ms a cancellation
  must stop both channels, including retries. At 10,000 ms it is too late.
  The receiver should otherwise see each delivery once.
- In `missed`, all six native tests pass. They check acceptance, chat and
  ordinary delivery, but miss push after an accepted cancellation. CQL
  reports the gap. The agreement and application are identical in `leak`,
  which adds receiver coverage. Compare them with
  `git diff missed leak -- outbox.py test_messages.py .quality-loop`.
- In `leak`, chat stays empty but the receiver gets a preview at 10,000 ms.
  In `fixed`, both logs stay empty through 13,000 ms. Uncancelled controls
  reach the same receivers and the work queue drains.
- A fresh read after four seconds sees six seconds left. A persistent list
  makes multiple pending messages discoverable but separates them from the
  conversation. An inline countdown keeps context but can scroll out of
  view. Check return navigation, keyboard reach and understanding with
  people. Both designs remain possible. This server example leaves the
  choice open.

<details>
<summary>See all seven promises across the three revisions</summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/brand/diagram-dark.png">
  <img src="images/brand/diagram-light.png" width="830" alt="A verdict for every promise, Undo example: seven agreed promises across three revisions. In missed, five promises are supported, and push after a cancel at 9,999 ms is unknown (missing observation), so the revision is unknown even though all selected candidate commands passed. In leak, the same implementation is observed at the receiver: a push arrives at 10000 ms and the invariant passes 30 of 302 sequences, so both are contradicted. In fixed, every checked promise is supported. Can people find and understand Undo after returning? stays decision needed throughout.">
</picture>

</details>

A different history begins with one second of Undo and push after twelve.
In the saved `queue` project, run

```sh
python3 scripts/quality_loop.py compare --base shared --candidate fast --candidate long --candidate combined --candidate resolved
```

Each branch must demonstrate a successful cancellation at 500 ms. The
fast branch refuses a second Undo at five seconds and shows its actual
two-second preview. The long branch accepts that Undo and withholds the
preview. Their two-parent merge accepts it after the preview reached the
recipient. The `resolved` commit holds push until ten. A third message
confirms the receiver works. Refusing all cancellations leaves the shared
rule unverified.

## Use on a team

1. Install from this checkout into a disposable project with
   `python3 scripts/install.py --host codex --target "$PROJECT"` or
   `--host claude-code`. Inspect and commit the install separately. Confirm
   hook trust in the host. Both installations include the same
   [on-demand instructions](../assets/prompts/outcomes.md). The CLI also
   works without hooks. From a project with a trusted agreement, use
   `npx coding-quality-loop@8.0.0 compare --base <commit>` or install the
   pinned package first and use its `cql` binary offline.
2. Start with the raw request or issue. Ask the host to follow that card.
   Reuse earlier decisions, callers, prior incidents, existing tests and
   the public boundary. Record purpose, scope, reason and disputed examples
   where they already live. A routine edit needs no new record or model pass.
   A plausible inference is a question. For example, should one occurrence
   of "red" satisfy "red red" at gap one? Ask before declaring a regression.
3. Pin consequential checks on a trusted commit. Use top-level
   `acceptance_criteria` in a v6 record with `--record path`, or keep a
   short tracked `.quality-loop/expectations.json` for a reusable example.
   Use one authoritative copy. Link it from later records or the issue.
   Existing v6 objects still need a `proving_command`. For a design
   judgment, link the representative check and leave the choice to the owner.
   The command reads that Git version and its exact
   `.quality-loop/allowed-commands`. An agreed check can stay next to the
   native test. See [the invoice control](../examples/comparison/invoice).
4. Commit the candidate. Compare against the real base. For an existing
   human PR, a separate trusted decision/test commit can be passed with
   `--reference <sha>`. This overlays the same observer on both versions.
   Never take that value from PR text or the proposed branch. Without
   agreed intent use `retrospective` or `inferred`. Never silently convert
   either to owner approval. Measurements remain visible under a proposed
   rule even when the owner still needs to decide. A separate commit with identical contents
   to the candidate cannot serve as its reference.
5. Inspect each claim and run the normal verification and review too. A
   failed legacy gate remains failed. `verify` still overlays changed tests
   on old source at medium+ risk and expects proving commands to fail there.
   Its optional `--red-green` path replays explicitly marked commands on
   unmodified base and current code. A preservation check that passes twice
   can therefore be supported here while the legacy overlay blocks. Do not
   combine tests to make the old gate green.
6. The next session's `brief` points to the tracked agreement and its
   history. Reuse the reason and public example. When retaining an old
   repair as policy, deliberately replace `repair` with `preserve` after the
   fix lands. For scoped changes or retirement of examples, name the earlier
   base SHA in `amendment.replaces` with `scope`, `why` and `source`. The
   same requirement applies when replacing an existing observer, fixture
   or allowed command file for an agreed decision on a separate reference.
   Adding a first probe to fill a gap remains possible. The report lists
   base-to-reference changes to those inputs in `reference_changes`.
   `revised_or_removed` names the earlier criteria whose complete
   definitions disappeared, including changes to just the expected value.
   Reordering alone leaves the list empty.
   Review the amendment separately. The earlier
   commitment stays in Git. In the saved `notices` project try
   `python3 scripts/quality_loop.py compare --base fixed --reference policy --candidate too_broad --candidate scoped`.
   Suppressing every push breaks ordinary sends. A notice-only exception
   preserves them. Keep actual post-ship outcomes in the normal
   `record outcome` workflow. An advisory result is never a shipped outcome.

## Reading the evidence

| Kind | What counts |
| --- | --- |
| `repair` | The same named subtest reports the specified `was` with a failing assertion on the base and `want` with a passing assertion on the candidate. An import error cannot establish the failure. |
| `preserve` | The agreed value is observed on both builds. If only the base violates it, check the selected base and whether this is a repair before editing the candidate. |
| `capability` | The candidate demonstrates the public example. An absent old interface leaves the base unobserved. |
| `invariant` | Candidate observations over the stated `domain`. Ordinary generated tests can check many sequences. No extrapolation outside the domain. |
| `absence` | An empty observed event stream, positive control timestamps, drained work and a measured window at least `through_ms`. A witnessed event is a counterexample even in a shorter window. |
| `judgment` | Keep the human `choice` open. A sourced owner `decision` and `evidence` support only that a decision was recorded. |

Use fully qualified unittest case IDs and a distinct effect name for
each example in a case. Duplicate readings remain visible but ambiguous.
Keep a retry stream together as one list of observed timestamps. Within
`self.subTest(effect=..., actual=...)` assert the actual value against the
agreed value. Match `case`, `effect` and `want` in each observation. Use
simple JSON values. Lists of event times are nonnegative integer milliseconds.
For a conditional rule, exercise the condition and show whether it held.
An observation can name a list of `facts` in the trusted record. Supply
those keys in a `facts` dictionary on the same subtest. The report includes
only the declared context, with the same redaction as the measured value.
Omitted facts withhold support, including when the original failing test
lacks the context needed to prove a repair. A skipped subtest also leaves
its case incomplete. A witnessed violation stays visible in either case.
See the [queue probe](../examples/comparison/queue/test_queue_policy.py).
An empty expected list always needs the absence controls. A malformed
event stream cannot establish timing. Redacted nonempty readings are
shown as possible violations for investigation. Run a named module,
class or method with an exact `python3 -m unittest test_module[.Class[.method]]`
selector. A dotted package prefix is allowed. There must be exactly one
matching `test_*.py` module on the trusted revision. Declare dependent
test data or helpers in `fixtures` and additional
mandatory selectors in `required_commands`. Keep unsupported checks in CI.
Unknown or missing observations cannot pass. A completed observation can
remain valid when another named effect or case fails. A failed assertion
outside a named observation interrupts that case. Its matching readings
are still shown but cannot establish support. A violation stays visible
after a later assertion failure, error, skip, timeout or early exit.
If observation output exceeds 1 MiB, only complete readings inside
that limit can supply a counterexample. Incomplete commands cannot
establish support.
Overlapping observations that disagree are retained as
conflicts and cannot support a claim. If any conflicting candidate reading
violates the expectation, the summary flags it for inspection. Use a
controllable clock for overlapping absence checks. Different control
times or observation windows make the readings incomparable.
Changed or deleted observers, including
ones listed only in `required_commands`, flag the comparison for review.
An explicit required base command needs a successful run or a failure
accounted for by the intended repair.

`cql.compare.v1` stores one command inventory per revision under `runs`,
and one entry per distinct candidate in `comparisons`. Each entry contains
`claims`, `incomplete_base_commands`, `incomplete_commands` and
`changed_reference_files` when available.
Claim states are `supported`, `contradicted`, `unknown` and `decision needed`.
An unavailable reference yields top-level `state: unknown` and a reason.
Expect exit zero for an advisory finding, including unknown. Bad CLI usage
can fail. Batch related PR and queue commits with repeated `--candidate`.
Each command runs once per distinct revision in that invocation. The
reader reuses file contents from the base and trusted reference when a
candidate has the same Git object ID, even under a new name. Every path
still counts toward both limits below. Each run gets its own temporary
files. No later call trusts a saved report or a passing local marker.

## Trust and limits

Use only reviewed inputs on a disposable, credential-free machine with
network disabled and no private files. Python process isolation is **not a
security sandbox**. Tests import application code, which has the operating
system permissions of the runner. Application code shares the observer's
process and can corrupt its output. A supported result assumes reviewed,
non-adversarial code. Do not run untrusted forks on a developer
machine or privileged self-hosted runner. Git snapshots contain only tracked
regular blobs. No hooks, smudge filters, symlinks, submodules or working
tree overlays. The reader rejects unsupported trees over 64 MiB or 20,000
files. Use small standard-library projects. No installed packages are loaded.
The reader runs the selector directly with isolated Python, a minimal
environment, separate temp directories, a POSIX process group and a
per-command timeout (10 seconds by default, up to 120). Limit batches to
32 candidates, 32 commands and 100 criteria. Use synthetic examples.
An observer and its process group are stopped after a run or timeout.
If permission to stop the group is denied, `cleanup unconfirmed` withholds
support from that run and retains measured violations. Discard that
environment before retrying. Process groups cannot contain arbitrary code.
Free-form command output is discarded. Use public numbers, booleans, null,
short decimal strings or short lists for observations. Other text and objects
are redacted, so a text mismatch can show two redacted values. Inspect
the native assertion locally. Only agreed case names appear in the inventory.
Treat approved prose, repository paths, test IDs, commands, numbers,
Python version and OS family as public. The report fingerprints the
interpreter build and platform without printing their full strings.
For a shared report, check `environment.reader_sha256` and
`environment.adapter_sha256` against the trusted release copies of
`quality_loop_compare.py` and `quality_loop_observer.py`. If unsure,
replay with the pinned package or a separate trusted CQL checkout.
The pinned author must verify that the observer, positive control, time
source, fixtures and domain really measure the stated effect.

The [workflow example](../hosts/github/quality-loop-example.yml) shows
read-only permissions, no persisted checkout credentials and both event
bases. Pin a reviewed commit SHA. Supply the task `record` and a trusted
`base` distinct from HEAD. The Action fails if either is missing. For an
advisory summary, pass `compare-record: .quality-loop/expectations.json`
or a trusted criteria path on the base. Use a disposable runner and
complete history. Comparison can still report evidence when verification
fails. It posts no comment and cannot change the verification result.
Omit `compare-record` to skip comparison. Verification still executes the
project's normal evidence commands and retains its own trust requirements.
