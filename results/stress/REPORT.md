# E13: stress scenarios for decay, confidence tiers and quick validation

DriftBench, simulated LLM, n=2000, seeds=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], p_err=0.05, fb_rate=0.2. Mean ± 95% CI.

## base: E1 setting (reference)

| System | EX % | Tokens/q | Wrong reuse/q % | Drift-window EX % |
|---|---|---|---|---|
| Ours (core) | 98.7 ± 0.6 | 155.0 ± 8.3 | 0.8 ± 0.5 | 97.9 ± 1.3 |
| - decay | 98.8 ± 0.4 | 161.2 ± 8.1 | 0.7 ± 0.4 | 97.9 ± 0.9 |
| - confidence tiers | 98.8 ± 0.5 | 160.2 ± 8.6 | 0.7 ± 0.4 | 98.3 ± 0.9 |
| - quick validation | 98.7 ± 0.6 | 155.0 ± 8.3 | 0.8 ± 0.5 | 97.9 ± 1.3 |
| StaticTemplate+FB | 97.3 ± 0.5 | 158.3 ± 9.0 | 2.2 ± 0.5 | 93.0 ± 1.9 |
| Ours + verify | 99.0 ± 0.4 | 155.1 ± 8.3 | 0.5 ± 0.3 | 98.2 ± 0.9 |

Paired by seed, ablation minus Ours (core): ΔEX pp / Δtokens per query / Δwrong-reuse pp (95% CI)

- - decay: ΔEX +0.11 [-0.21, +0.42]; Δtokens +6.2 [+3.6, +8.7]; Δwrong-reuse -0.15 [-0.44, +0.14]
- - confidence tiers: ΔEX +0.14 [-0.01, +0.29]; Δtokens +5.2 [+3.5, +6.8]; Δwrong-reuse -0.14 [-0.30, +0.02]
- - quick validation: ΔEX +0.00 [+0.00, +0.00]; Δtokens +0.0 [+0.0, +0.0]; Δwrong-reuse +0.00 [+0.00, +0.00]
- StaticTemplate+FB: ΔEX -1.33 [-1.61, -1.06]; Δtokens +3.3 [+1.6, +4.9]; Δwrong-reuse +1.35 [+1.08, +1.62]
- Ours + verify: ΔEX +0.30 [+0.05, +0.54]; Δtokens +0.1 [+0.0, +0.3]; Δwrong-reuse -0.30 [-0.55, -0.06]

## slow-monitor: monitor polls every 250 queries

| System | EX % | Tokens/q | Wrong reuse/q % | Drift-window EX % |
|---|---|---|---|---|
| Ours (core) | 95.6 ± 1.3 | 154.9 ± 8.7 | 3.9 ± 1.2 | 90.9 ± 2.9 |
| - decay | 95.6 ± 1.0 | 160.8 ± 8.6 | 3.9 ± 1.0 | 91.0 ± 2.6 |
| - confidence tiers | 97.7 ± 0.6 | 160.4 ± 9.0 | 1.8 ± 0.5 | 93.4 ± 2.0 |
| - quick validation | 95.6 ± 1.3 | 154.9 ± 8.7 | 3.9 ± 1.2 | 90.9 ± 2.9 |
| StaticTemplate+FB | 97.3 ± 0.5 | 158.3 ± 9.0 | 2.2 ± 0.5 | 93.0 ± 1.9 |
| Ours + verify | 97.8 ± 0.5 | 155.9 ± 8.9 | 1.7 ± 0.4 | 93.3 ± 1.9 |

Paired by seed, ablation minus Ours (core): ΔEX pp / Δtokens per query / Δwrong-reuse pp (95% CI)

- - decay: ΔEX -0.06 [-0.38, +0.25]; Δtokens +5.8 [+2.6, +9.0]; Δwrong-reuse +0.01 [-0.32, +0.34]
- - confidence tiers: ΔEX +2.07 [+1.21, +2.92]; Δtokens +5.4 [+3.7, +7.1]; Δwrong-reuse -2.07 [-2.91, -1.23]
- - quick validation: ΔEX +0.00 [+0.00, +0.00]; Δtokens +0.0 [+0.0, +0.0]; Δwrong-reuse +0.00 [+0.00, +0.00]
- StaticTemplate+FB: ΔEX +1.71 [+0.67, +2.74]; Δtokens +3.3 [+1.5, +5.2]; Δwrong-reuse -1.68 [-2.71, -0.66]
- Ours + verify: ΔEX +2.12 [+1.22, +3.03]; Δtokens +1.0 [+0.6, +1.4]; Δwrong-reuse -2.13 [-3.05, -1.22]

## noisy-fb: 20% of feedback is wrong

| System | EX % | Tokens/q | Wrong reuse/q % | Drift-window EX % |
|---|---|---|---|---|
| Ours (core) | 98.6 ± 0.7 | 156.4 ± 9.1 | 1.0 ± 0.6 | 97.8 ± 1.3 |
| - decay | 98.8 ± 0.4 | 160.8 ± 9.4 | 0.7 ± 0.4 | 98.2 ± 0.5 |
| - confidence tiers | 98.5 ± 0.4 | 171.5 ± 8.7 | 0.9 ± 0.3 | 98.0 ± 1.1 |
| - quick validation | 98.6 ± 0.7 | 156.4 ± 9.1 | 1.0 ± 0.6 | 97.8 ± 1.3 |
| StaticTemplate+FB | 96.8 ± 0.7 | 169.1 ± 9.3 | 2.6 ± 0.6 | 93.2 ± 1.4 |
| Ours + verify | 98.6 ± 0.5 | 169.6 ± 8.7 | 0.8 ± 0.4 | 98.0 ± 1.1 |

Paired by seed, ablation minus Ours (core): ΔEX pp / Δtokens per query / Δwrong-reuse pp (95% CI)

- - decay: ΔEX +0.23 [-0.30, +0.76]; Δtokens +4.4 [+2.0, +6.8]; Δwrong-reuse -0.26 [-0.74, +0.22]
- - confidence tiers: ΔEX -0.01 [-0.41, +0.39]; Δtokens +15.1 [+13.4, +16.7]; Δwrong-reuse -0.06 [-0.43, +0.32]
- - quick validation: ΔEX +0.00 [+0.00, +0.00]; Δtokens +0.0 [+0.0, +0.0]; Δwrong-reuse +0.00 [+0.00, +0.00]
- StaticTemplate+FB: ΔEX -1.71 [-2.31, -1.10]; Δtokens +12.7 [+11.2, +14.2]; Δwrong-reuse +1.66 [+1.11, +2.20]
- Ours + verify: ΔEX +0.02 [-0.34, +0.38]; Δtokens +13.2 [+12.2, +14.3]; Δwrong-reuse -0.10 [-0.46, +0.25]

## pop-shift: question popularity re-drawn at the midpoint

| System | EX % | Tokens/q | Wrong reuse/q % | Drift-window EX % |
|---|---|---|---|---|
| Ours (core) | 98.6 ± 0.3 | 167.9 ± 7.5 | 0.8 ± 0.4 | 98.1 ± 0.4 |
| - decay | 98.6 ± 0.2 | 215.1 ± 16.9 | 0.5 ± 0.2 | 97.7 ± 0.6 |
| - confidence tiers | 98.9 ± 0.3 | 163.1 ± 6.9 | 0.6 ± 0.2 | 98.2 ± 0.4 |
| - quick validation | 98.6 ± 0.3 | 167.9 ± 7.5 | 0.8 ± 0.4 | 98.1 ± 0.4 |
| StaticTemplate+FB | 97.5 ± 0.4 | 161.3 ± 7.0 | 2.0 ± 0.4 | 92.9 ± 2.0 |
| Ours + verify | 98.8 ± 0.2 | 168.0 ± 7.5 | 0.6 ± 0.2 | 98.2 ± 0.4 |

Paired by seed, ablation minus Ours (core): ΔEX pp / Δtokens per query / Δwrong-reuse pp (95% CI)

- - decay: ΔEX +0.01 [-0.33, +0.34]; Δtokens +47.2 [+30.3, +64.1]; Δwrong-reuse -0.30 [-0.67, +0.08]
- - confidence tiers: ΔEX +0.27 [+0.10, +0.44]; Δtokens -4.8 [-7.3, -2.2]; Δwrong-reuse -0.23 [-0.41, -0.05]
- - quick validation: ΔEX +0.00 [+0.00, +0.00]; Δtokens +0.0 [+0.0, +0.0]; Δwrong-reuse +0.00 [+0.00, +0.00]
- StaticTemplate+FB: ΔEX -1.09 [-1.44, -0.73]; Δtokens -6.6 [-8.9, -4.3]; Δwrong-reuse +1.15 [+0.81, +1.48]
- Ours + verify: ΔEX +0.25 [+0.09, +0.42]; Δtokens +0.2 [+0.1, +0.3]; Δwrong-reuse -0.27 [-0.43, -0.10]

## combined: all three

| System | EX % | Tokens/q | Wrong reuse/q % | Drift-window EX % |
|---|---|---|---|---|
| Ours (core) | 95.5 ± 0.9 | 168.0 ± 8.1 | 4.0 ± 1.0 | 91.0 ± 2.2 |
| - decay | 95.2 ± 1.1 | 211.7 ± 18.5 | 3.9 ± 1.1 | 90.8 ± 2.0 |
| - confidence tiers | 97.5 ± 0.5 | 174.4 ± 6.9 | 1.9 ± 0.5 | 94.0 ± 1.3 |
| - quick validation | 95.5 ± 0.9 | 168.0 ± 8.1 | 4.0 ± 1.0 | 91.0 ± 2.2 |
| StaticTemplate+FB | 97.1 ± 0.6 | 172.2 ± 6.8 | 2.4 ± 0.5 | 93.5 ± 1.5 |
| Ours + verify | 97.4 ± 0.6 | 181.2 ± 8.1 | 2.0 ± 0.6 | 94.0 ± 1.2 |

Paired by seed, ablation minus Ours (core): ΔEX pp / Δtokens per query / Δwrong-reuse pp (95% CI)

- - decay: ΔEX -0.30 [-0.59, -0.02]; Δtokens +43.7 [+29.8, +57.6]; Δwrong-reuse -0.05 [-0.38, +0.27]
- - confidence tiers: ΔEX +2.04 [+1.09, +2.98]; Δtokens +6.4 [+4.8, +8.0]; Δwrong-reuse -2.07 [-3.03, -1.10]
- - quick validation: ΔEX +0.00 [+0.00, +0.00]; Δtokens +0.0 [+0.0, +0.0]; Δwrong-reuse +0.00 [+0.00, +0.00]
- StaticTemplate+FB: ΔEX +1.61 [+0.60, +2.62]; Δtokens +4.2 [+2.5, +6.0]; Δwrong-reuse -1.60 [-2.64, -0.57]
- Ours + verify: ΔEX +1.93 [+1.02, +2.84]; Δtokens +13.2 [+12.1, +14.2]; Δwrong-reuse -1.99 [-2.91, -1.06]
