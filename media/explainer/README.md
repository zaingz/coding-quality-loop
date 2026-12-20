# Unknown is not a pass

[Watch the film](../../README.md#six-tests-pass-the-message-still-gets-through) · [English captions (VTT)](cql-explainer.vtt) · [English captions (SRT)](cql-explainer.srt)

The 58-second film follows a real test case in the [Undo example](../../examples/comparison/undo).
The phones and messages illustrate the receiver logs. The optional `compare` report
reads observations from Python `unittest` and leaves merge decisions to people.

## Transcript

**0:00** You ask your agent for ten seconds to undo a message. Every test passes. Their phone still shows the preview.

**0:08** Agents now open pull requests faster than people can review them. So the question becomes: did it do what we agreed?

**0:15** Coding Quality Loop is an open-source skill for coding agents. First, you and your agent agree: Undo stops chat and push. It builds the smallest change. Tests record what reached the receiver.

**0:28** Six tests pass. None checks push after Undo. Unknown, not a pass.

**0:34** Your agent adds that check. A preview still lands. Contradicted.

**0:38** One line fixes it. No preview arrives. Supported.

**0:42** Countdown or pending list? That's taste. You decide.

**0:46** A typo just gets fixed. Payments get a plan and an independent review.

**0:51** Agree first. Build small. Prove it.

## Reproduce the result

From a checkout on Linux or macOS with Python 3.10+ and Git, run
`python3 examples/comparison/demo.py --later`. Compare the push observations
across `missed`, `leak` and `fixed`. The final revision still needs a design
decision. The [walkthrough](../../docs/outcomes.md) explains how to keep and inspect the projects.

## Credits

[Proofmarks](../../docs/brand/) with [Mona Sans](assets/fonts/OFL-MonaSans.txt) and
[Monaspace Neon](assets/fonts/OFL-Monaspace.txt). Narration uses Kokoro’s
`af_heart` voice. The GitHub cut includes [Pixabay sound effects](https://pixabay.com/service/license-summary/)
from HyperFrames mixed with the narration. The font licenses are bundled with the fonts.
