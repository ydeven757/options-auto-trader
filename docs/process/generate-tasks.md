# Prompt: Generate Tasks from PRD

Given `docs/process/PRD-<feature>.md`, generate an implementation checklist.

## Output file
`docs/process/TASKS-<feature>.md`

## Rules
- Break into numbered sections and subtasks (1.1, 1.2...).
- Each subtask must include:
  - files to change
  - exact command(s) to validate
  - expected result
- Keep each subtask small enough for one review cycle.
- Include rollback notes for risky changes.
- End with a final verification block.
