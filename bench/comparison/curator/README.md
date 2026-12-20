# Curator materials

Do not give this checkout, case index, links or key to preparers or reviewers.
Use isolated packet folders. This key is open for audit and supplies scoped
historical labels for blind human scoring. It does not authorize advancement.
The study owner must confirm label quality before enrolling anyone.

The curator screened public GitHub history before seeing treatment results,
retaining cases with named native examples, attributable later corrections
or confirmation, explicit reversals or two live interpretations. All twelve
selected PRs eventually merged. Each pair in the index is a common ancestor
and candidate revision. The current PR base advanced in j9d5 and u2k6.
For e9i5 use the seventh patch before further review, never the final head.
For both ambiguous requests use the pre-clarification issue. Nine cases
include a prior linked decision. A later correction is evidence for that
case, never an estimate of an escape rate.

## Request index

| ID | Original request |
| --- | --- |
| q8m2 | [Original request](https://github.com/pallets/click/issues/2968) |
| f6p3 | [Original request](https://github.com/psf/black/pull/5039) |
| b7v4 | [Original request](https://github.com/pallets/werkzeug/issues/1536) |
| j9d5 | [Original request](https://github.com/pypa/packaging/pull/1547) |
| u2k6 | [Original request](https://github.com/pallets/click/issues/3802) |
| w5n7 | [Original request](https://github.com/pytest-dev/pytest/issues/14635) |
| h3r8 | [Original request](https://github.com/pytest-dev/pytest/issues/12592#issuecomment-2515100428) |
| z4t9 | [Original request](https://github.com/pytest-dev/pytest/pull/15145) |
| a8x3 | [Original request](https://github.com/pallets/click/issues/3384) |
| g6s2 | [Original request](https://github.com/pypa/packaging/pull/1117#issuecomment-4082557799) |
| e9i5 | [Original request](https://github.com/pypa/packaging/issues/943) |
| p3c7 | [Original request](https://github.com/pytest-dev/pytest/issues/8983) |

## Exclusions during screening

- Missing native regression for the behavior under review in
  python-poetry/poetry #9304, pytest-dev/pytest #3108 and #12313,
  pallets/werkzeug #3089 and psf/black #4930.
- No reliable post-head confirmation in pallets/click #2956, #3533 and #3137
  or python-attrs/attrs #1509. Retests in psf/black #5001 and pytest-dev/pytest
  #9236 could not establish the exact revision.
- The available squash for pallets/click #3404 followed the clarification.
  The earlier proposal could not be pinned.

## Native replay

These are curator checks on the frozen sample, separate from discovery and
review. Do not give this table or the lookup keys to participants. Each
row uses the candidate's own test file unchanged on both source snapshots.
The counts are passes divided by selected tests. No skips in these counts.

| ID | Base | Candidate | What happened on the base |
| --- | --- | --- | --- |
| a8x3 | 0/2 | 2/2 | The old constructor lacked the capture option. |
| b7v4 | 0/1 | 1/1 | The test's two-second limit expired inside traceback construction. |
| e9i5 | 82/108 | 108/108 | Filtering raised an invalid version error for `foobar`. |
| f6p3 | 0/1 | 1/1 | No `format_code` interface on the base. |
| g6s2 | 12/14 | 14/14 | The selected archive name came from the other path. |
| h3r8 | 0/1 | 1/1 | The inner run could not import `data` from the namespace module. |
| j9d5 | 0/2 | 2/2 | Missing public exception attributes including `message`. |
| p3c7 | 0/1 | 1/1 | A backslash at column one raised a parse error. |
| q8m2 | 0/4 | 4/4 | Readline received a space instead of the full prompt. |
| u2k6 | 2/5 | 5/5 | A second interrupt escaped the command in three cases. |
| w5n7 | 0/1 | 1/1 | The inner collection lost a fixture parameter. |
| z4t9 | 10/19 | 19/19 | At 0.00099996 seconds the display read `1000.0us` instead of `1.000ms`. |

For reproduction, export the GitHub source archives at both commits in the
index. Check the ZIP comment and root prefix against the exact commit.
Use fresh, isolated directories with the project's source, tests and
conftest files. Copy the candidate test file onto the base. Put `src`
and the project root first on the Python path and verify the imported
package location on each side. Run the test file in the index under pytest
with `-k` and the exact test name in that row. For two names use `or`.
Use `-s -p no:cacheprovider -c pytest.ini --tb=short -q`, an empty
`[pytest]` section, no plugin autoload, explicit `-p pytester` for pytest's
own cases and `-p pytest_timeout` for Werkzeug. No changes to assertions.

Recorded on macOS with Python 3.11.15, pytest 9.2.0 for non-pytest projects,
pytest-timeout 2.4.0, pluggy 1.7.0, py 1.11.0, aiohttp 3.14.3, pytokens
0.4.1, pretend 1.0.9 and tomli-w 1.2.0. For pytest itself use its own
checked-out runner. Source archives omit generated version files. Supply
the same local build metadata (`0.0.0+local`) in `src/_pytest/_version.py`
or `src/_black_version.py` as appropriate. Only the Black test fixture
needed a local listener and process pool. Outbound network was disabled.
Setup errors from missing packages, build metadata and fixture permissions
were excluded and the whole set rerun. The final 24 processes took 9.58 s
in total, excluding downloads, setup and extraction.

These regressions exercise the selected behavior on each candidate. An
absent old API cannot establish a bug repair. The tests do not rule out
other consequences. Keep the common template strong and have the curator
check for new assumptions, answer leaks and adequate native coverage
before allocation. The counts above must never be used as votes.
