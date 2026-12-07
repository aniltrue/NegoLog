@AGENTS.md

## Claude Code

- Project skills are in `.claude/skills` (a symlink to `.agents/skills/`); they load automatically when relevant, or
  call them by name (e.g. `/negolog-agent`).
- For structural questions use the `negolog-graph` skill (`.agents/graph/negolog.json`) before reading many files.
