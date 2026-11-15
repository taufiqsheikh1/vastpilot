# Tasks

One folder per task. The plan is the source of truth across sessions.

## Convention

- Create `tasks/<task-slug>/` for every task.
- Copy `tasks/_template/PLAN.md` to `tasks/<task-slug>/PLAN.md`.
- Keep the plan self-contained: goal, inputs, deliverable, constraints, live prices, options, budget, execution checklist, risks, open questions, next action, and change log.
- Update the plan when assumptions, prices, or approval status change.
- Keep task files free of secrets.
- Do not create paid resources until the user approves the plan and budget.
- Destroy paid resources when done, blocked, or rejected.

## Status values

`planning` · `awaiting input` · `approved` · `running` · `blocked` · `done` · `cancelled`

## New task prompt

Ask: **"Plan a new task: <what you want>."** The agent will create the folder, research live options, and write `PLAN.md` before spending anything.
