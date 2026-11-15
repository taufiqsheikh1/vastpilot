# Vast.ai Tools

These scripts use only the Python standard library plus the `vastai` CLI, OpenSSH, and Git.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Termux shared storage, run them with `python3`; the files are not executable there.

## `vast_doctor.py`

Preflight check for the CLI, credit, running instances, SSH key registration, DNS, and local SSH tools.

```bash
python3 tools/vast_doctor.py
```

## `vast_watch.py`

Poll an instance with elapsed time, projected spend, SSH endpoint, and status. Exits when the instance is running, terminal, or the timeout is reached.

```bash
python3 tools/vast_watch.py <instance_id> --interval 10 --timeout 900 --estimate-min 20
```

Exit codes: `0` running, `2` terminal/failed, `3` timeout.

## `vast_ssh.py`

Resolve the SSH endpoint from `vastai show instance`, test the proxy/direct ports, and run a command.

```bash
python3 tools/vast_ssh.py <instance_id> --command 'nvidia-smi; curl -sS http://127.0.0.1:8001/health'
```

If the proxy port is closed, it tries the direct endpoint. A non-proxy endpoint may be host SSH, not the container; the script warns.

## `vast_cost.py`

Summarize actual charges from invoices by category and instance.

```bash
python3 tools/vast_cost.py
```

Use this instead of trusting `dph_total` alone. Model downloads and storage can dominate a short job.
