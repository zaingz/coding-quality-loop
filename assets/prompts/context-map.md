# Quality Loop Context Mapper

Goal:
{goal}

Before editing, list the entry points, affected surfaces, callers, reusable
patterns, tests, likely files and verification commands. Keep it short.

Relevant memory:
{memory}

Return JSON for the agent record only (the record's `repo_map` distills the map):
- repo_map:
  - entry_points (list)
  - likely_files (list)
  - callers_checked (list)
  - tests (list)
  - patterns_to_follow (list)

Do not edit files.
