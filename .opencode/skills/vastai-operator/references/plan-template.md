# Plan: <Task Name>

**Status:** planning
**Created:** YYYY-MM-DD
**Last updated:** YYYY-MM-DD
**Job slug:** <slug>
**Budget cap:** $TBD
**Credit floor:** $1.00
**Spend so far:** $0.00
**Instance:** none launched

## 1. Job

What result does the user need?

## 2. Inputs

| input | location | size | notes |
| --- | --- | --- | --- |
| | | | |

## 3. Deliverable

Exact files, formats, and the Drive destination:

```text
vast-dumps/<slug>/
```

## 4. Workload analysis

- Unit of work:
- Throughput basis:
- Primary bottleneck:
- GPU / VRAM requirement:
- CPU / RAM / disk requirement:
- Expected runtime (optimistic / expected / pessimistic):
- Expected output size:
- Restartable / checkpointable:

## 5. Cost estimate

| line item | estimate | notes |
| --- | --- | --- |
| GPU (`dph_total` × hours) | | |
| Storage | | |
| Downloads | | |
| Drive transfer (billed time) | | |
| Setup / image pull / model load | | |
| Spot retry buffer | | |
| **Total** | | |

Assumptions:

Confidence: high / medium / low

## 6. Options

| # | GPU | Spot / OD | $/hr | Est. wall | Est. total | Value | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | | spot | | | | | |
| B | | spot | | | | | |
| C | | OD | | | | | |

Value = 0.7 × normalized cost + 0.3 × normalized time (lower is better).

## 7. Budget and stop rules

- Budget cap:
- Credit floor:
- Abort threshold (default: projected cost clearly over budget, or elapsed >
  1.5× estimate with less than half the progress):
- Partial-delivery rule: upload accepted artifacts before destroying.
- Teardown step: destroy after Drive verification.

## 8. Execution

### Phase A — Preflight and launch

- [ ] `vast_doctor.py` passes
- [ ] SSH key registered
- [ ] Offer chosen
- [ ] Instance launched with a label
- [ ] Access verified

### Phase B — Probe

- [ ] First real unit run
- [ ] Throughput / VRAM measured
- [ ] Full estimate rechecked against budget

### Phase C — Main run

- [ ] Inputs staged
- [ ] Job running in background with a log
- [ ] Checkpoints enabled
- [ ] Time/spend guard running
- [ ] Artifacts copied to Drive incrementally

### Phase D — Delivery and teardown

- [ ] Drive copy complete
- [ ] Verification (`--dry-run` shows nothing left, sizes match)
- [ ] Instance destroyed
- [ ] Zero instances verified
- [ ] Actual spend recorded
- [ ] Final report written

## 9. Risks

-

## 10. Approval

**Recommended option:** <A>
**Budget cap:** $<amount>
**Drive destination:** `vast-dumps/<slug>/` on `<connection name>`

Approve option <A> with a budget cap of $<amount>? (yes / no)
