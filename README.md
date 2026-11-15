# VastPilot

VastPilot is a task-agnostic Vast.ai operator for opencode. It turns a compute request into a working result on rented GPUs: plan the job, find live offers, launch safely, get access, run the workload, deliver artifacts, and destroy the instance.

It is designed for any workload — video render, model serving, training, batch processing, transcription, generation — not a specific project.

## What is in the repo

```text
AGENTS.md                         operator instructions loaded by opencode
.opencode/skills/vastai-operator/ reusable Vast.ai operational skill
tools/                            preflight, watch, SSH, and cost scripts
tasks/_template/PLAN.md           generic task plan template
tasks/README.md                   task-folder convention
```

## Requirements

- [opencode](https://opencode.ai)
- Python 3.11+
- `vastai` CLI
- OpenSSH (`ssh`, `scp`, `ssh-keygen`)
- Git

## Quick start on a laptop

```bash
git clone https://github.com/taufiqsheikh1/vastpilot.git
cd vastpilot

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Configure the Vast.ai CLI with your own API key using its normal login flow. Do not put the key in this repo.

```bash
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519 -N ''
vastai create ssh-key ~/.ssh/id_ed25519.pub
python3 tools/vast_doctor.py
```

Then open the repo in opencode:

```bash
opencode
```

Restart opencode after first clone so it loads `AGENTS.md` and `.opencode/skills/vastai-operator/SKILL.md`.

## Workflow

1. Read `AGENTS.md`.
2. Create `tasks/<task-slug>/`.
3. Copy `tasks/_template/PLAN.md` and fill it in.
4. Search live offers, estimate total cost, and present 2–4 options.
5. Wait for approval before creating a paid resource.
6. Launch, verify access, run the probe or first unit, then scale.
7. Upload accepted artifacts as they are produced.
8. Destroy the instance and report actual runtime and spend.

## Tools

```bash
python3 tools/vast_doctor.py
python3 tools/vast_watch.py <instance_id> --interval 10 --timeout 900
python3 tools/vast_ssh.py <instance_id> --command 'nvidia-smi'
python3 tools/vast_cost.py
```

See `tools/README.md` for details.

## Safety

- No paid resource without explicit approval.
- No secrets in the repo. Use environment variables or the Vast.ai CLI's own credential store.
- Destroy instances when done, blocked, or rejected.
- Check invoices, not only `dph_total`; model downloads and storage can dominate a short job.

## Platform notes

- **Termux/Android:** shared storage is noexec. Run scripts through `python3`.
- **Linux/macOS:** use a virtualenv; scripts run normally.
- **Windows:** use WSL for the SSH/CLI workflow.

## License

No license has been added yet. Add one before distributing publicly.
