# Estimation Guide

How to turn an arbitrary project job into a duration and cost estimate that is
good enough to approve, and then improve it with a probe.

## 1. Define the unit of work

| workload | unit | useful inputs |
| --- | --- | --- |
| Video render / animation | frames | resolution, fps, duration, model, sampler steps, encode format |
| Image generation | images | count, resolution, steps, batch size, model |
| LLM training / fine-tune | steps or tokens | model params, seq length, batch size, dataset tokens |
| LLM inference / batch | tokens or requests | model, prompt+output tokens, concurrency |
| Transcription / audio | minutes of audio | model, language, diarization, real-time factor |
| Batch pipeline | items | per-item cost, parallelism, I/O size |
| CPU / disk / network | GB or ops | throughput of the slowest stage |

## 2. Establish throughput

Use the strongest available basis, in this order:

1. **Measured on the same hardware/software** (a previous run or a probe).
2. **Published benchmark or model card** for the same GPU class.
3. **Relative proxy** from the offer fields:
   - `dlperf` for deep-learning throughput,
   - `total_flops` for compute-bound kernels,
   - `gpu_mem_bw` for memory-bandwidth-bound work,
   - `inet_down` for download-bound stages,
   - `disk_bw` for image pulls and local I/O.
4. **Paid probe**: run one real unit and measure. This is the default when
   confidence is low.

State the basis in the report. "About 20 minutes" is not an estimate;
"~20 min based on 8 frames/s at 1080p on an A100 from a prior run" is.

## 3. Duration range

Produce three numbers:

- **optimistic**: everything works, throughput at the high end.
- **expected**: realistic throughput plus normal setup.
- **pessimistic**: one retry, slower download, or a preemption.

Include fixed costs separately: instance boot, image pull (5–15 min), model
download/load (can be 10+ min), and final Drive copy.

## 4. Cost model

```text
gpu        = dph_total × wall_hours
storage    = included in dph_total for the searched --storage, else add disk rate
download   = data_GB × download_price_per_GB
upload     = artifact_GB × upload_price_per_GB (usually small; time still bills)
setup      = setup_hours × dph_total
retry      = 10–25% of gpu+storage+download for spot
total      = gpu + storage + download + upload + setup + retry
```

Notes:

- `dph_total` is not the whole bill. Storage continues while an instance exists,
  including stopped. Model downloads can dominate a short job.
- Drive transfer time is billed as GPU time because the instance is still
  running. Copying early and incrementally shortens that window.
- Check live values with `search offers` fields (`internet_down_cost_per_tb`,
  `internet_up_cost_per_tb`, `instance.diskHour`) and `show user` for credit.
- Keep a credit floor and never plan to spend the last dollar.

## 5. Spot value ranking

For each shortlisted offer, estimate total cost and wall time, then normalize
across the shortlist (0 = best, 1 = worst):

```text
cost_norm = (cost - min_cost) / (max_cost - min_cost)
time_norm = (time - min_time) / (max_time - min_time)
value     = 0.7 × cost_norm + 0.3 × time_norm
```

Lower is better. Add risk penalties before comparing:

- `+0.10` if `reliability < 0.98`
- `+0.15` if spot and the job cannot checkpoint
- `+0.10` if `disk_bw` is far below what the image pull needs
- `+0.10` if `inet_down` is far below what the model download needs

Present the cheapest, fastest, and best-value options, plus one on-demand
fallback when spot risk is high or the job cannot resume.

## 6. Probe-then-scale

When confidence is low:

1. Launch the best-value candidate.
2. Run one real unit (one frame, one item, a few steps).
3. Measure throughput, VRAM, setup time, and output size.
4. Recompute the full estimate.
5. If the projected total is within the approved budget, continue; otherwise
   stop and ask (or abort per the standing instruction).

The probe cost belongs in the estimate. A five-minute probe that prevents a
two-hour bad run is the cheapest part of the job.

## 7. Reporting

Put the estimate in the plan and in chat. Include:

- unit of work and throughput basis,
- duration range and confidence,
- total cost range and the line items,
- assumptions that would change the answer,
- the probe step if confidence is low.

Never present a single point estimate without its basis.
