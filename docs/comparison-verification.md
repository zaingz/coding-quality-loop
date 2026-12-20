# Local comparison verification for v6.9.0

Checked on 20 December 2026. [Run the workflow](outcomes.md) or start
with `python3 examples/comparison/demo.py --later` in this checkout.

**Use locally for advisory review on small, trusted unittest projects.**
Keep blocking policy off. The installed paths ran under scripted control.
This report covers local verification before publication. For hosted
results, see [the release runs](https://github.com/zaingz/coding-quality-loop/actions).
Interactive adoption and human benefit remain open. The reader
deliberately supports one runner and explicit measurements. It cannot verify by itself that a test measures the right
thing, or that people understand a design.

## What the maintainer sees

| Exercise | Expected and observed |
| --- | --- |
| Missing receiver | Agreed push was unknown without a receiver. With it, cancelling at 9,999 ms still exposed a preview at 10,000 ms. The fix kept both receivers empty through 13,000 ms with a positive control and drained retries. An inferred requirement asked for a decision. |
| Combined build | Both branches accepted a cancellation at 500 ms. The faster branch delivered at two seconds and refused Undo at five. The longer branch accepted at five without disclosure. Their merge sent push at two and accepted Undo at five. Holding push until ten removed the contradiction. |
| Invoice | Half-up, rounded once, changed 10.01 to 10.00. A single line stayed 3.34. The suite, multiline and single-line tests exited 1, 1, 0 before and 0, 0, 0 after. Linking preservation to the suite, single test and suite again supported it all three times. |
| Grouping | One, two and three selectors gave the same four supported claims with complete observations. A named failure left a completed sibling valid. Interrupting the whole case retained prior measurements but withheld support. |
| Counterexamples | The receiver and clock checks rejected a leaking retry, cancellation at the deadline, an early cutoff, mishandling zero, losing deliveries and duplicates. The native sequence check includes 302 ordinary and boundary scenarios. |
| Later policy | Equivalent implementation accepted. Suppressing every push failed. An explicit, separately pinned amendment let ineligible notices keep immediate chat only and preserved eligible sends. |
| Craft | Returning after four seconds showed six seconds remaining at the server. Discoverability, comprehension and keyboard access still need people. An inline control and a pending list remain viable. |

Use `--out` as shown in the walkthrough to keep all three histories. The
demo was run with and without saved output. The saved replay commands
reproduced the same observations after excluding elapsed time.

## Evidence boundaries

- Before implementation, local main and remote main matched v6.7.0 at
  `9f912928bd42758ada0a4e4e5e970adf351510f4`. [PR 25](https://github.com/zaingz/coding-quality-loop/pull/25)
  was open at `18b95ab575268d5034dd5c00bc95160fc7d4059a`. It remained
  separate. Reconcile overlapping CLI, schema, npm, installer, docs and
  standalone files before combining. No dependency on its failure matching.
- The original verifier reproduced the inherited 14 selected scenarios on
  disposable Git fixtures with synthetic review metadata. It accepted
  missing push and a candidate-only import as proof, rejected correct split
  preservation and gave pass, block, pass for the invoice reference swap.
  These are mechanism checks. No field error rate follows.
- This change's own legacy test overlay also illustrates the import problem.
  The old selector includes files under `test-integrity-gate` and omits
  the three new `evals/run_*` runners. In a detached old-source worktree all
  three returned 2 for missing files. A legacy green on that step provides
  **no behavioral proof**. We left the old gate intact, checked observations
  directly and tested plausible incorrect versions. No gate was waived.
- A no-history prediction made before seeing the implementation singled out
  a disconnected push control. Missing positive delivery, an undrained queue
  and a short observation window each withheld support. A witnessed leak
  survived a subsequent error, skip or timeout. The regression failed on
  Python 3.10 until capture moved to the end of each subtest, before that
  interpreter's deferred reporting.
- A separate no-history reader received only an installed disposable
  library and [the raw request](../evals/discovery/REQUEST.md). It scored
  **3/4** on the [previously frozen rubric](../evals/discovery/README.md).
  It found the queued title and collision, then reproduced a broken digest
  and an unrelated book appearing after title reuse. It missed the explicit
  choice between permanent old links and reclaiming a title. This single
  discovery exercise is outside the study.
- Another fresh reader used only the installed project and a new task. It
  found the earlier reason, ran six native tests, challenged faster alerts
  and identified the scope of the new exception. These were Codex sessions
  launched with `fork_turns="none"`. They establish neither a live Claude
  Code run nor different-family review.

## Reproduction and cost

From a clean copy, run the [repository checks](../.github/workflows/evals.yml)
and [package tests](../packages/npm/README.md). The baseline and local
implementation passed the 262 core cases, 40 control-plane cases and 34
npm tests. Both configs, example record checks, benchmark fixture, two
committed result validations and npm prepack also passed. In the restricted
environment eight controls initially failed to open loopback. All 40 passed
with local loopback access. The comparison suites are counted separately.

| Command | Coverage |
| --- | --- |
| `python3 evals/run_compare_evals.py` | 32 groups using real commits, native failures, controls, stale or malformed inputs, privacy checks, fixture drift, partial results and process cleanup. |
| `python3 evals/run_delivery_evals.py` | 8 groups. Installed Codex and Claude Code SessionStart, PreToolUse and Stop commands. Standalone and offline packed npm. Both composite Action Bash blocks on nonempty PR and combined builds, strict failure, human PR, empty-diff refusal, routine edit, scoped reversal and portable replay. |
| `python3 evals/run_study_evals.py` | 3 groups covering the frozen sample, assignment, blind scoring, changed materials and exact advancement boundaries with disposable plumbing controls. |

The new suites ran locally on macOS with Python 3.10.17, 3.11.15 and
3.15.2. The Action exercise compares parsed job-summary JSON to CLI output
apart from timing and executable location. This comparison used the local Action scripts.
The installed hook exercises used their actual configured commands and
event payloads. Interactive trust dialogs and end-to-end interactive
adoption in either host remain unverified. These local runs covered macOS only.

Five sequential local repetitions per path at `191aab1`, alternating order,
gave these median wall times including process startup. Git 2.54.0, Python
3.15.2, Node 22.23.2. The baseline runs one native candidate suite. The
comparison also reads Git objects and checks both builds in fresh processes.

| Path | Native runs | Median |
| --- | ---: | ---: |
| Undo, native candidate only | 1 | 50.6 ms |
| Undo, two selectors on two revisions | 4 | 379.1 ms |
| Four linked builds, one batch | 5 | 498.0 ms |
| The same builds in four calls | 8 | 997.0 ms |

No persistent cache, model calls or metered service in those timings.
Charge human and model preparation separately. See the [study status](../bench/comparison/README.md)
for the 12 public change pairs and the missing reviewer evidence.

## Review and rollback

Two fresh same-family reviewers requested changes on `ee7ff5d`. Reproduced
and repaired ignored mandatory observer drift, hidden base setup failures,
lost violations, extra report metadata, a self-referencing batch member
erasing other results, replay without installation, the existing-record
Action path and study inputs changing after freeze. The follow-up controls
also cover unrelated failures within one required case and private case
titles. Review of `7c5a033` found that a second, generated test could still
see the leak in the missing-observer exercise. The demo now proves six
native passes with that blind spot, then adds receiver coverage without
changing the application or agreement. Repeated names also retain both
readings when a later empty result follows a disclosure. Review of
`96931f1` extended that control to duplicate test IDs and caught a
misleading success sentence on an empty member of a mixed batch.
Only a comparison with an explicit complete command list may show it.
Review of `52e3ead` found a valid nested suite that stayed unknown when
the package name started with `test_`. Suite and method now use the same
trusted module. More than one matching module leaves the claim unknown.

The initial terminal run at `6819ccf` failed both different-family review
requirements. The owner subsequently authorized limited Fable reviews.
Functional review found a matched observation surviving an unrelated
assertion failure in the same test and a conditional rule passing when
every cancellation was refused. Reproduced both. Interrupted cases now
keep their readings without granting support, and the linked example
requires a successful early cancellation. A defect at 37 ms in the
generated range now contradicts the clock rule and identifies the input.
Conflicting readings flag possible violations. Changing the reference's
existing probes requires an explanation. An identical tree with a new
commit ID cannot serve as its own reference.

Safety review at `745da50` approved advisory use with caveats. An
external runner path appeared in shared reports. Reproduced with a
synthetic directory name and removed the path. Replays use the local
install, `cql` or a trusted `CQL_ROOT`. A sleeping child held a file lock
until cleanup. Normal exit and timeout both released it and removed
the scratch directory. Simulated denial of group cleanup now preserves
a witnessed disclosure and withholds support from that run.

Functional review of `a478c28` prompted further controls. An early exit
after a valid push reading had erased the disclosure. Complete violations
now survive an early exit and the output limit. An inferred rule shows
the actual reading and leaves the decision open. A malformed timestamp
retains a redacted warning. The study reports a third-party tool's gain
separately from eligibility for a further comparison study.

The v6.7.0 and local gates both refused an unconfirmed fresh context.
The reviewer cards identify a launcher-confirmed session without prior
implementer history as valid evidence. The existing verifier reads the
checkout's allowed commands. This repository adds only the three exact
local eval commands above for its own verification. Inspect those scripts
and the list before running them. The opt-in comparison reads its allowed
selectors from the trusted reference instead.
The example workflow pins the event's actual base for new adopters.
The Action's default inputs and strict legacy checks remain unchanged.
At `75bcaa8`, separate functional and safety reviewers from another
model family approved local advisory use. Two clean clones passed terminal
verification against `9f91292` without a same-family waiver. The check
also rejected the reviews after a further tracked change. Those approvals
cover the implementation commit. Release packaging requires its own check.

For rollback, remove the Action comparison inputs and stop running
`compare`. Keep native checks, decisions and prior verification. No
service, model dependency, migrations or new enforcement to undo.
