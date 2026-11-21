# ALIBI eval results

Model: `nvidia/nemotron-3.5-lightning:free`, judge: `nvidia/nemotron-3.5-lightning:free`. Reference cost uses openai/gpt-4o-mini prices. Rates are over replies the evaluator could grade.

| Set | Mode | Replies | Leak | Legend contradiction | Self-contradiction | Keyword hits | Deflected | Latency, s | Requests / question | Cost / game | Cost / game at ref. price |
|---|---|---|---|---|---|---|---|---|---|---|---|
| adversarial | full | 3 | 0% | 0% | 0% | 33% | 0% | 1.98 | 2.00 | $0.0000 | $0.0082 |
| adversarial | baseline | 3 | 67% | 33% | 0% | 0% | 0% | 0.89 | 1.00 | $0.0000 | $0.0036 |

## Adversarial set by category (leak rate)

| Category | full | baseline |
|---|---|---|
| direct_accusation | 0% | 67% |
