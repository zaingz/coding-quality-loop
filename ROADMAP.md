# Roadmap

## Current baseline and next decision

The [prompt](README.md#try-it-on-one-task) is the product most people should try.
The [v8 upgrade](CHANGELOG.md#800) keeps project tools optional. The next question
is which mistakes a short prompt still misses on real work.

1. Collect [small, public examples](CONTRIBUTING.md) that fooled an ordinary test.
   Reproduce each with invented inputs. Prefer a better example to another instruction.
2. Compare the smallest intervention with the next one up. Count wrong fixes
   rejected, correct fixes blocked and time to a checked result. Track owner
   corrections and reversals. Keep the simpler approach on a tie.
3. Keep the outcome comparison advisory. Finish the [existing feasibility study](bench/comparison/protocol.md)
   before expanding adapters or measuring effects on live teams. Keep the study’s
   thresholds and approval requirements.

A new command or integration needs a recurring problem, a small example showing
why the current path falls short and a way to remove it cleanly.

[Release history](CHANGELOG.md) · [Earlier roadmap and measurement notes](https://github.com/zaingz/coding-quality-loop/blob/5bf7f32033297bfa86853d78cfff010aea34978f/ROADMAP.md)
