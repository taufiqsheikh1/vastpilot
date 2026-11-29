# VastPilot

A global [opencode](https://opencode.ai) skill for operating
[Vast.ai](https://vast.ai) GPU rentals on any project.

VastPilot turns an arbitrary job — render a video, train or serve a model, run a
batch pipeline, transcribe audio, generate images — into a working result on
rented GPUs. It estimates duration and cost, waits for budget approval, finds
the best-value spot hardware, guards the clock and spend while the instance is
billing, delivers artifacts through Google Drive, and destroys the instance.

## What it does

- **Estimate first.** Produces a duration and cost range with a stated basis
  before any paid action.
- **Spot by default.** Searches interruptible offers and ranks them by
  **70% estimated total cost / 30% estimated wall time**.
- **Approval gate.** Shows 2–4 real options and a budget cap. No paid resource
  until the user approves.
- **Probe then scale.** Measures the first real unit and re-estimates before
  running the whole batch.
- **Time and spend guard.** Polls the instance, tracks `elapsed / estimate` and
  projected spend, and bounces stalled or over-budget instances.
- **Drive delivery.** Copies artifacts with `vastai cloud copy` to
  `vast-dumps/<task-slug>/` instead of slow SSH downloads.
- **Owns teardown.** Destroys the instance and reconciles actual spend.

## Install

```bash
git clone https://github.com/taufiqsheikh1/vastpilot.git
cd vastpilot
python install.py
```

The installer copies `.opencode/skills/vastai-operator/` to
`~/.config/opencode/skills/vastai-operator/`. Restart opencode if the skill does
not appear. Use `python install.py --force` to replace an existing install.

## Requirements

- Python 3.9+
- `vastai` CLI (`python -m pip install --user vastai`)
- OpenSSH (`ssh`, `scp`, `ssh-keygen`)
- A Vast.ai account with credit and an SSH key
- A Google Drive cloud connection in the Vast.ai console

The tools find the `vastai` executable themselves, so it does not need to be on
`PATH`. Set `VASTAI_BIN` to override.

```bash
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519 -N ""
vastai create ssh-key ~/.ssh/id_ed25519.pub
python ~/.config/opencode/skills/vastai-operator/tools/vast_doctor.py
```

## Usage

Ask opencode to do a job that needs rented GPU compute. The skill will:

1. Read the project and identify the workload.
2. Estimate duration and cost.
3. Search spot offers and rank them.
4. Show a report and wait for approval.
5. Launch, probe, run, and guard the instance.
6. Copy artifacts to Google Drive.
7. Destroy the instance and report actual spend.

Example prompts:

- "Plan and run this render on Vast.ai; show me the estimate first."
- "Find the best-value spot GPU for this training run and tell me the cost."
- "Render these clips on Vast.ai and put the output in my Drive."

## Drive layout

```text
<Drive root>/vast-dumps/<task-slug>/
```

`vast-dumps` is the default root. The task slug is short and descriptive, such
as `2026-11-29-doc-eng-render`. The skill resolves the Drive connection with
`vastai show connections --raw`; it does not hardcode one.

## Structure

```text
.opencode/skills/vastai-operator/
├── SKILL.md                 the operator playbook
├── references/
│   ├── estimation.md        duration/cost method and value ranking
│   └── plan-template.md     report and plan format
└── tools/
    ├── vastlib.py           shared helpers
    ├── vast_cli.py          run vastai without PATH
    ├── vast_doctor.py       preflight
    ├── vast_watch.py        provisioning, one-shot, and monitor/guard
    ├── vast_ssh.py          SSH endpoint and small uploads
    └── vast_cost.py         actual charges
```

## Platform notes

- **Windows:** use `python`; OpenSSH is built in.
- **Linux / WSL / macOS:** use `python3`.
- **Termux:** run the scripts through `python3`; shared storage is noexec.

## Safety

- No paid resource without an approved estimate and budget.
- Keep the Vast.ai API key in the CLI's credential store, never in the repo.
- Stage artifacts under `/workspace/`, never `/` or `/root`.
- Destroy instances when done, blocked, rejected, or over budget.
