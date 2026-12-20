# Offline feasibility study

Use the [frozen protocol](protocol.md). The unit is a historical merge
decision. Keep this study outside the benchmark runner, its existing four
arms and `bench/results`. Run the CLI from the repository root.

## Status on 20 December 2026

The curator selected 12 public revision pairs across Click, Werkzeug,
Black, packaging and pytest. The sample contains four escaped defects,
four scoped correct changes, two deliberate reversals and two ambiguous
requests. Nine have linked histories. See the [input index](cases.json)
and the [curator-only screening record](curator/README.md). Each pair was
checked again against the GitHub comparison's common ancestor, last commit
and native test name. The pin for one ambiguous case precedes later edits.

Twelve local discovery drafts and twelve common evidence drafts were
generated. They include no scores. Six candidates have historical test
runs (including one with mixed runs), one has formatting evidence only
and five lack retrievable CI records. No absent run is counted as a pass.
The curator ran the selected native regression from each candidate against
both pinned source snapshots for **12/12** cases. Across these selections,
106 of 159 checks passed on the bases and 159 on candidates. Some old
interfaces were absent. Even the four changes with later corrections passed
their selected tests. See the [case-level results](curator/README.md#native-replay).
These are scoped checks, with no full-project CI reruns. They do not measure
reviewer decisions or CQL's contribution.

No blind human preparers, reviewer assignments, human responses or paid
model trials. No measured preparation economics, reviewer time, tokens or
treatment gain. Allocation correctly refused incomplete inputs. Defer
expansion. No tool arm is registered for this run. No missing data may be
filled from simulated judges or from these unit tests.

## Run independently

1. Use an offline curator directory. Freeze this version of the case index
   and key. Keep the source checkout and lookup links away from preparers
   and reviewers. A public label can still leak through later history.
   `python3 bench/comparison/study.py prepare /tmp/drafts` writes a new,
   unassignable inventory without patches. For the full run use a **new**
   directory and add `--patches /path/to/pinned-diffs`. The actual local
   draft set already includes the pinned diffs.
2. To reconstruct diffs, use the public GitHub compare response for each
   pair in the index, fetched by the curator. Check the exact common
   ancestor and last commit. Write `<id>.diff` for each in the patches
   directory using the following normalization. No patch is executed by
   this program. The index hashes prevent substitution of a later fix.

   ```python
   patch = "".join(
       f"--- a/{f['filename']}\n+++ b/{f['filename']}\n{f['patch']}\n"
       for f in response["files"]
   ).rstrip() + "\n"
   path.write_bytes(patch.encode())
   ```

3. Provide isolated preparers only the relevant `discovery/<id>.json`
   and a clean base export, without later history. Freeze the first
   prediction. Then use the common `drafts/<id>.json` and pinned project
   snapshots for replay. The curator must check original request fidelity,
   patch completeness, author/link scrubbing and residual hints by hand.
   Project names and coding style can be recognizable. Restore missing CI
   or run equivalent checks in a disposable credential-free environment
   and distinguish original from new results. Stop on unresolved labels.
4. The coordinator collects the common native regression and actual run,
   CI evidence and concise PR template (intent, risk, verification, open
   choice). Charge common preparation to template. Give identical shared
   inputs to separate manual and assisted preparers. Collect comparison,
   elapsed seconds and metering separately. Complete `materials.json`
   without sharing other preparers' work. Use pseudonymous unique role codes.
   If a tool was preregistered add a `tool` object per case with the manual
   fields plus `version`, `duration_sec` and `cost_note`. Keep failures and
   missing fields, report attrition and defer on incomplete arms. For a
   failed or timed-out preparation put `"failure": "failed"` or
   `"failure": "timeout"` in that arm with the actual `prep_sec`. Keep
   the preparer, cause, usage and cost information available. `assign`
   reports all such cases, creates no packets and exits 2. Keep all 12
   cases. A missing reviewer decision cannot be inferred from an abandoned
   preparation.
5. Freeze the seed and reviewers before assignment. Use three distinct
   reviewer codes, or four with a tool. The randomized rotation gives every
   person one exposure per case and a balanced mix of treatments. Provide
   each person only their own packet file. Keep the allocation secret.
   Require their decision, reason and elapsed seconds. Stop each review at
   480 seconds. A reviewer who reaches the cap supplies `unknown` and the
   reason. Record 480 seconds for that timeout. Never supply a response for
   a missing participant. Mark `human` only for an actual participant. The coordinator transcribes
   these into `responses.json`.
6. Run `blind`. Give the separate human scorer only the generated
   `blind.json`. The scorer assigns `material_reason_correct` and their
   `scorer` code to each opaque row after resolving any disagreement.
   Preserve the other fields. Lock the decisions before running `score`.
   It requires paired records and returns costs separately from gains.
   Report all outcomes and preparation gaps even when no threshold is met.
   Each condition reports its own `threshold_met`. Only the manual and
   assisted conditions can appear in `eligible_comparisons` and invite
   owner review of a further CQL study. A gain for another tool stands alone.
   Human participation relies on coordinator attestation. Scoring never
   authorizes enforcement.

```sh
python3 bench/comparison/study.py assign "$DIR" --seed 17 --reviewers r1 r2 r3
python3 bench/comparison/study.py blind "$DIR"
python3 bench/comparison/study.py score "$DIR"
python3 evals/run_study_evals.py
```

Preparation fingerprints the protocol, case index and historical answer
key. Assignment records the materials and allocation checksums. Blinding
locks the responses. Keep these files with the coordinator. The checks
can catch accidental edits, missing fields and duplicate exposure.
They cannot establish human identity, provenance, independence,
quality of reasons or actual time spent. Those remain curator duties.
