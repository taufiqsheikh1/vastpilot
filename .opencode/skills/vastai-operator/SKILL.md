---
name: Vast.ai Operator
description: Rent, run, monitor, and tear down Vast.ai GPU instances for any project job (render, train, serve, batch, transcribe, generate). Use when a task needs rented GPU compute, spot/interruptible offers, a cost and duration estimate before spending, live time/spend guarding, or Google Drive delivery of artifacts. Covers best-value spot selection, the approval gate, probe-then-scale, stall detection, cloud-copy delivery, and teardown.
---

# Vast.ai Operator

A general-purpose Vast.ai operator. It works for any project and contains no
project-specific logic. The job can be anything: render a video, train or serve
a model, run a batch pipeline, transcribe audio, generate images, and so on.

Read `references/estimation.md` before writing an estimate, and
`references/plan-template.md` for the report format.

## The contract

1. **Estimate before spending.** The first time a job is seen, produce a
   duration and cost estimate and show it to the user. No paid action before
   the user approves a budget.
2. **Own the credit burn.** You are responsible for destroying the instance.
   Never end a turn with an instance running unless the user explicitly asked
   to keep it.
3. **Spot first, value over sticker price.** Prefer interruptible offers and
   rank by **70% estimated total cost / 30% estimated wall time**.
4. **Deliver through Google Drive.** Large artifacts leave the instance via
   `vastai cloud copy` to the Drive connection, not via SSH/SCP. SSH downloads
   are slow and can consume most of the rental time.
5. **Abort on significant overrun.** If the projected cost will clearly exceed
   the approved estimate or budget, stop and ask. If the user is not available
   and the standing instruction is to abort, upload partials and destroy.
6. **Bounce bad instances fast.** A cheap instance that stalls during boot,
   image pull, or model download is a loss. Destroy it and move to the next
   candidate instead of debugging it.
7. **Probe, then scale.** Measure the first real unit before running the whole
   batch. Re-estimate from measured throughput.

## Runtime

When this skill loads, opencode provides its base directory. Use that absolute
path wherever `<SKILL>` appears below.

- Windows: use `python`.
- Linux, WSL, macOS, Termux: use `python3`.
- The tools resolve the `vastai` executable themselves, so the CLI does not
  need to be on `PATH`. If discovery fails, install it with
  `python -m pip install --user vastai` or set `VASTAI_BIN`.
- All tools are standard-library Python. No virtualenv is required.

Short form used below:

```text
V = python "<SKILL>/tools/vast_cli.py"
```

`V` is documentation shorthand only. Expand it to the full command before
running anything.

## The loop

### 0. Understand the job

Read the project before touching Vast.ai:

- README, AGENTS/instructions, config, and the script(s) that produce the result.
- Inputs: files, sizes, resolutions, durations, row counts, model names.
- Outputs: exact files and formats the user needs back.
- Dependencies: Python packages, models, weights, system tools, CUDA version.
- Restartability: can the job resume from a checkpoint, or must it restart?
- Bottleneck: VRAM, compute, video encode/decode, CPU, disk, or network.

If a fact is missing and cannot be inferred, ask only the few questions that
change the hardware or the estimate. Otherwise state the assumption explicitly.

Write the plan to `~/.vastpilot/tasks/<slug>/PLAN.md` using
`references/plan-template.md`. `<slug>` is short and descriptive, e.g.
`2026-11-29-doc-eng-render`.

### 1. Estimate duration and cost

Use `references/estimation.md`.

- Define the unit of work (frames, items, tokens, steps, minutes of audio).
- State the throughput basis: a benchmark, a model card, a similar past run, or
  a paid probe. Never invent a number without saying where it comes from.
- Give a range: optimistic / expected / pessimistic, with a confidence level.
- Build the total cost from GPU + storage + downloads + Drive transfer time +
  setup + a spot retry buffer.
- If confidence is low, include a probe in the estimate: run one real unit on
  the chosen offer, measure it, then re-estimate before the full run.

### 2. Search spot offers and rank by value

```bash
V search offers -i --raw --limit 60 --storage <GB> \
  "rentable=true verified=true reliability>0.98 cuda_max_good>=12.1 \
   disk_space>=<GB> num_gpus=<N> gpu_ram>=<MB> dph_total<=<CAP>"
```

Pass `--storage <GB>` so `dph_total` prices the disk you will actually rent.
The default is 5 GiB and understates the bill for larger jobs.

Add filters only when the workload justifies them:

- `gpu_name in [<names>]` for a known-good architecture.
- `inet_down>=<Mbps>` for model/data download-heavy jobs.
- `disk_bw>=<MB/s>` for image pulls and large local I/O.
- `geolocation in [<...>]` when latency or data residency matters.

For each shortlisted offer, estimate:

- **Wall time** = work / throughput + setup + transfer. Use the closest proxy:
  `dlperf` for DL throughput, `total_flops` for compute-bound work,
  `gpu_mem_bw` for memory-bound work, `inet_down` for download-bound work,
  `disk_bw` for I/O-bound work.
- **Total cost** = `dph_total` × wall hours + storage + download + upload time
  + retry buffer. `dph_total` already includes the disk size used in the search.
- **Risk**: `reliability`, `is_bid`, `min_bid`, preemption exposure, and whether
  the job can resume.

Rank with:

```text
value = 0.7 × normalized_total_cost + 0.3 × normalized_wall_time   (lower is better)
```

Add a risk penalty for reliability below 0.98, for a spot job with no
checkpoint, and for a host whose disk/network is far below the workload's need.
Show the cheapest, fastest, and balanced options. Keep 2–4.

### 3. Report and wait for approval

Use the table in `references/plan-template.md`. The report must include:

- What will run, on what hardware, spot or on-demand.
- Expected wall time, total cost, and the basis for both.
- Assumptions and confidence.
- Recommended option and why.
- Budget cap and credit floor.
- Drive destination (`vast-dumps/<slug>/`) and connection name.
- Teardown plan.
- One clear approval question.

**Do not create, stop, or destroy anything paid until the user approves.**

After approval, the budget is the contract. You may switch offers or relaunch
within that budget without asking again, as long as the job and scope are the
same. A new job, new inputs, or a larger scope needs a new estimate.

### 4. Preflight and launch

```bash
V show user --raw
V show instances --raw
V show ssh-keys --raw
python "<SKILL>/tools/vast_doctor.py"
```

Create and register `~/.ssh/id_ed25519` if missing:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519 -N ""
V create ssh-key ~/.ssh/id_ed25519.pub
```

Launch a spot instance:

```bash
V create instance <offer_id> \
  --image <image> \
  --disk <GB> \
  --label <slug>-<YYYYMMDD> \
  --ssh --direct \
  --cancel-unavail \
  --bid_price <price>
```

- Use `--template_hash <hash>` instead of `--image` when a template matches
  the workload and exposes a small port set.
- Keep the port set minimal. Port conflicts break SSH and services.
- Do not remove a template's portal config unless you know the startup scripts.
- `--bid_price` is required for interruptible offers. Bid at or just above the
  offer's price; do not overbid.
- Label every instance so cleanup is unambiguous.

Watch provisioning:

```bash
python "<SKILL>/tools/vast_watch.py" <id> --timeout 900 --estimate-min <setup_min>
```

**Early-stall rule.** In the first ~10 minutes, if boot, image pull, or model
download is clearly slower than the offer's `disk_bw`/`inet_down` implies, or
nothing changes for ~5 minutes, destroy immediately and relaunch on the next
candidate. A cheap instance that cannot boot is the most expensive one. If the
same layer is stuck for more than ~10 minutes, do the same.

```bash
V dump-logs <machine_id> --instance-id <id> --output-dir <dir>
```

### 5. Access and readiness

```bash
python "<SKILL>/tools/vast_ssh.py" <id> --command 'nvidia-smi; df -h /workspace'
```

- Use the reported `ssh_host`/`ssh_port` first. A non-proxy open port may be the
  host SSH and will reject the container key.
- If SSH is denied, run `V attach ssh <id> ~/.ssh/id_ed25519.pub`, wait 30
  seconds, retry with `IdentitiesOnly=yes`.
- If it still fails, destroy and relaunch. Do not spend 20 minutes on it.

Readiness checks:

```bash
V show instance <id> --raw
# on the instance:
supervisorctl status
ps aux | grep -E 'python|uvicorn|service' | grep -v grep
curl -sS http://127.0.0.1:<port>/health
```

`RUNNING` in supervisor can still mean a process that exits immediately. A
health endpoint can be up before models are loaded.

### 6. Probe, then run

Run the smallest real unit: one frame, one item, a few steps. Measure:

- actual throughput vs the estimate,
- VRAM use,
- startup and model-load time,
- output size.

Re-estimate the full job. If the projected total cost exceeds the approved
budget, stop and ask (or abort, per the standing instruction). Only then start
the full run in the background:

```bash
nohup <command> > /workspace/logs/run.log 2>&1 &
```

- Stage inputs before the paid window where possible.
- Keep checkpoints so a spot preemption does not restart from zero.
- Write outputs to `/workspace/artifacts/` so delivery is one copy.
- Copy each accepted artifact to Drive as soon as it exists.

### 7. Guard the clock and the spend

Record before launch: start time, expected runtime, `dph_total`, budget cap,
credit floor, and the Drive destination.

Poll every 2–5 minutes. Use one-shot checks during normal work:

```bash
python "<SKILL>/tools/vast_watch.py" <id> --once --estimate-min <Z>
```

For a long unattended stretch, use monitor mode with limits:

```bash
python "<SKILL>/tools/vast_watch.py" <id> --monitor --interval 300 \
  --estimate-min <Z> --max-minutes <CAP> --max-spend <BUDGET> \
  --log-path /workspace/logs/run.log --stall-minutes 15 \
  --on-breach none
```

At every poll, report `elapsed / estimate`, projected spend, and progress.
Act on drift:

- **Elapsed > estimate × 1.5 with less than half the progress** → inspect the
  log and VRAM. If it is not a normal slow phase, stop and destroy.
- **Projected cost will clearly exceed the budget** → abort. Upload partials if
  cheap, then destroy, and report why.
- **No progress for 10–15 minutes** → investigate. If the instance is stuck,
  destroy it.
- **Spot preemption (`stopped`, `offline`, `exited`, `unknown`)** → the job
  cannot resume on that instance. If it is restartable, relaunch on the next
  candidate within budget; otherwise report and stop.
- **Never leave an instance running while you think, wait for the user, or pull
  files over SSH.** Stop it or finish the job.

Keep a credit floor (default `$1.00`, or the user's value). Stop starting new
work before the floor, deliver what exists, and destroy.

### 8. Deliver through Google Drive

This is the primary and mandatory delivery path for real artifacts. SSH is for
control and small inputs only.

Resolve the Drive connection:

```bash
V show connections --raw
```

Pick the entry whose `cloud_type` is `drive` (for example `Vastagentdrive`).
The user normally already has a Drive connection; use it. Only ask them to add
one if `show connections` has no `drive` entry. If there are several, use the
user's configured one or ask.

Drive layout:

```text
<Drive root>/vast-dumps/<task-slug>/
```

- Use `vast-dumps` as the default root. If the user already has a different
  root for Vast dumps, use that.
- `<task-slug>` is the same short name used in the plan, e.g.
  `2026-11-29-doc-eng-render`.

Before the paid run, test the destination with a tiny directory:

```bash
V cloud copy --src /workspace/probe --dst /vast-dumps/<slug>/probe \
  --instance <id> --connection <connection_id> --transfer "Instance To Cloud"
```

If the destination cannot be created, ask the user to create
`vast-dumps/<slug>/` in Drive before continuing. Do not fall back to SSH.

During the run, stage artifacts in one directory and copy it incrementally:

```bash
V cloud copy --src /workspace/artifacts --dst /vast-dumps/<slug>/ \
  --instance <id> --connection <connection_id> --transfer "Instance To Cloud"
```

- The contents of `--src` are copied into `--dst`.
- Wait for `Cloud Copy Operation Complete` in `show instance <id> --raw` (or the
  instance status message).
- Verify before destroying: re-run the same copy with `--dry-run`. If it still
  lists files, the copy is incomplete; wait and retry. Compare file sizes when
  the tool reports them.
- Copy accepted artifacts as they are produced, not only at the end. A credit
  stop or host failure must not lose finished work.
- **Do not use `scp` or SSH to download large artifacts.** It is slow and can
  consume 80–90% of the rental time. If the Drive copy fails, stop and ask the
  user before choosing another route.

Destroy only after the artifacts are verified in Drive.

### 9. Teardown and report

```bash
V destroy instance <id> -y
V show instances --raw
V show user --raw
python "<SKILL>/tools/vast_cost.py" --instance <id>
```

- Verify zero instances and the final credit.
- Report: what ran, hardware, wall time, estimated vs actual cost, output Drive
  path, incidents (stalls, preemptions, retries), and anything the user must do.
- Mark the plan `done` or `cancelled`.
- If the user rejects the quality, stop immediately, destroy, and mark cancelled.

## Failure playbook

| symptom | action |
| --- | --- |
| Image pull stuck >10 min | `dump-logs`; if no progress, destroy and relaunch on a higher-disk-bandwidth host |
| Boot or model download abnormally slow | Destroy early; pick the next candidate. Do not debug a cheap bad host |
| SSH proxy port closed | Check the direct endpoint; attach the key; retry once; then relaunch |
| SSH key denied | `attach ssh`, wait 30s, retry with `IdentitiesOnly=yes`; then relaunch |
| Port conflict / service unreachable | Relaunch with a minimal port/env set |
| Supervisor RUNNING but no process | Check the startup script, portal config, and logs; fix or relaunch |
| Health OK but models not loaded | First request loads weights; watch logs and VRAM |
| VRAM OOM | Smaller model/batch, shorter duration, or a larger GPU; re-estimate |
| Spot preempted | Relaunch on the next candidate if restartable; otherwise stop and report |
| Drive connection missing | `show connections --raw`; ask the user to add or name the Drive connection |
| Cloud copy stuck or incomplete | Re-run with `--dry-run`; retry; if still failing, stop and ask. Do not switch to SSH |
| Projected cost over budget | Abort, upload partials if cheap, destroy, report |
| No progress for 10–15 min | Inspect logs/VRAM; if stuck, destroy |
| Quality rejected | Stop, destroy, mark cancelled; do not keep generating |

## Tools

All tools live in `<SKILL>/tools/` and use only the Python standard library.

| tool | purpose |
| --- | --- |
| `vast_cli.py` | Run `vastai` without requiring it on `PATH` |
| `vast_doctor.py` | Preflight: CLI, credit, SSH key, DNS, Drive connection |
| `vast_watch.py` | Provisioning wait, one-shot status, and monitor/guard mode |
| `vast_ssh.py` | Resolve the SSH endpoint; run a command or upload small inputs |
| `vast_cost.py` | Actual charges by category and instance from invoices |

## Safety

- No paid resource without an approved estimate and budget.
- Keep the Vast.ai API key in the CLI's own credential store. Never print it or
  write it to a task file.
- Never copy artifacts to `/` or `/root`; stage them under `/workspace/`.
- Destroy instances when done, blocked, rejected, or over budget.
- Check invoices, not only `dph_total`. Model downloads and storage can dominate
  a short job.
