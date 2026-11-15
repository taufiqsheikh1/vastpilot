---
name: vastai-operator
description: Use when planning, launching, debugging, or tearing down Vast.ai GPU instances; covers SSH key and port failures, template/image pulls, service readiness, VRAM preflight, model download charges, incremental uploads, and cost guards.
---

# Vast.ai Operator

Operate Vast.ai instances as a general-purpose compute agent. Optimize for a working result, not a perfect plan.

## Rules

- Plan before spending; no paid resource without approval.
- Use live offers, credit, and invoices, not assumptions.
- Prefer the smallest machine that meets the requirement.
- Stop when blocked; destroy when done.
- Report actual runtime and spend.

## 1. Preflight

```bash
python3 tools/vast_doctor.py
vastai --version
vastai show user --raw
vastai show instances --raw
vastai show ssh-keys --raw
ls -l ~/.ssh/id_ed25519 ~/.ssh/id_ed25519.pub
```

- Create and register a key before launch if missing.
- Check `cuda_max_good` against the image CUDA version.
- Prefer `reliability > 0.99`, enough `disk_space`, and high `disk_bw`.
- Estimate GPU + storage + model downloads + uploads, not just `dph_total`.

## 2. Choose the execution shape

- Use a template when it matches the workload and has a small port set.
- Use `--image` plus minimal `--env` when a template maps many ports or starts unneeded services.
- Do not remove a template's portal config unless you know the startup scripts. Some services skip when `/etc/portal.yaml` is missing.
- Prefer one well-sized GPU over a fleet.
- Use spot only for restartable work.

## 3. Launch

```bash
vastai create instance <offer_id> \
  --template_hash <hash> \
  --disk 50 \
  --label <task>-<date> \
  --ssh --direct \
  --cancel-unavail
```

- Label every instance.
- Keep the port set minimal.
- Image pulls can take 5–15 minutes. Watch `status_msg`.
- If the same layer is stuck for >10 minutes, inspect logs and consider relaunching on a higher-disk-bandwidth host.

```bash
vastai dump-logs <machine_id> --instance-id <id> --output-dir <dir>
```

## 4. Access

Read the endpoint:

```bash
vastai show instance <id> --raw
```

Use `ssh_host` and `ssh_port` first. If the proxy port is closed, do not assume an open host port is the container SSH; it may be the host SSH and reject your key.

```bash
ssh -o StrictHostKeyChecking=no \
    -o UserKnownHostsFile=/dev/null \
    -o ConnectTimeout=10 \
    -o IdentitiesOnly=yes \
    -i ~/.ssh/id_ed25519 \
    -p <ssh_port> root@<ssh_host>
```

If denied:

```bash
vastai attach ssh <id> ~/.ssh/id_ed25519.pub
sleep 30
```

Retry once. If still denied, or the proxy port stays closed, destroy and relaunch. Do not spend 20 minutes on a broken host.

Use `python3 tools/vast_ssh.py <id> --command '...'` to resolve and test the endpoint.

## 5. Service readiness

After SSH works:

```bash
cat /workspace/AGENTS.md
vast-capabilities
supervisorctl status
ps aux | grep -E 'service|python|uvicorn' | grep -v grep
curl -sS http://127.0.0.1:<port>/health
```

- `RUNNING` in supervisor can still mean a process that exits immediately.
- A health endpoint may be up before models are loaded.
- If a template service is skipped, inspect its startup script and portal config.
- Start the service manually only when you understand the command and can keep it in the background with a log.
- Do not use `pkill -f <pattern>` when the pattern appears in your own SSH command. Use `supervisorctl`, `pgrep` with a bracket pattern, or a PID file.

## 6. VRAM and model loading

- Check `nvidia-smi` before generation.
- A 24GB GPU can be tight for a large model plus a large LM. If preflight says insufficient VRAM, use a smaller LM, smaller model, shorter duration, or batch size 1.
- The first request may download and load weights. Watch the service log and VRAM.
- Do not assume a model card's “recommended” VRAM is comfortable headroom.

## 7. Runtime

- Run long jobs in the background with `nohup` and a log.
- Poll the log and API; print elapsed time, completed units, and projected spend.
- Upload each accepted artifact immediately. Do not wait for the whole batch.
- Verify outputs with `ffprobe`, checksums, or the task's validator.
- If the first probe fails, stop and re-plan.
- If the user rejects quality, stop, destroy, and mark the task cancelled.

## 8. Delivery

- Test the cloud connection with a tiny file.
- List connections with `vastai show connections --raw`.
- Copy from the instance:

```bash
vastai cloud copy   --src /workspace/output   --dst /vast-music/<batch>   --instance <id>   --connection <id>   --transfer "Instance To Cloud"
```

- Wait for `Cloud Copy Operation Complete` in the instance status.
- Verify the destination and checksums.
- Upload each accepted artifact immediately; do not wait for the whole batch.

## 9. Cost

- `dph_total` is not the whole bill.
- Check actual charges:

```bash
vastai show invoices --raw
python3 tools/vast_cost.py
```

- Model downloads can dominate a short job. A 33.5 GB download at $0.007/GB is about $0.22.
- Storage is billed while the instance exists, including stopped.
- Keep a credit floor. Stop starting new work before the floor, upload what exists, then destroy.
- Report actual spend from `show user` and invoices.

## 10. Teardown

```bash
vastai destroy instance <id> -y
vastai show instances --raw
vastai show user --raw
```

- Verify zero instances.
- Verify final credit.
- Mark `PLAN.md` done or cancelled.
- Report what ran, how long, what it cost, and where the output is.

## 11. Failure playbook

| symptom | action |
| --- | --- |
| Image pull stuck >10 min | `dump-logs`; if no progress, destroy and relaunch on a high-disk-bandwidth host |
| SSH proxy port closed | Check direct endpoint; attach key; retry; if still closed, relaunch |
| SSH key denied | `attach ssh`, wait 30s, retry with `IdentitiesOnly=yes`; if still denied, relaunch |
| Port conflict / service unreachable | Relaunch with minimal env/ports |
| Supervisor RUNNING but no process | Check startup script, portal config, logs; start manually |
| Health OK but models not loaded | First request loads models; watch logs and VRAM |
| VRAM preflight failure | Smaller LM/model, shorter duration, batch 1, or larger GPU |
| Model download charge high | Check invoices; use cached/smaller models |
| Quality rejected | Stop, destroy, mark cancelled |
| DNS/API transient failure | Retry; do not assume the instance is broken |

## 12. No push notifications

There is no push notification. Use `python3 tools/vast_watch.py <id>` in a background process or poll with a deadline. Report state changes when the tool returns. Do not block on long sleeps.
