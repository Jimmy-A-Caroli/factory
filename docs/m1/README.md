# Factory · M1

[Three-slide 16:9 presentation](factory.pdf) · [Roles](01.png) · [Usage](02.png) · [Capacity](03.png)

The accepted revision [8b21f3b](https://github.com/Jimmy-A-Caroli/factory/commit/8b21f3b345a017e1d85f3479c6a437ba7ec3eb1b) passed 174 tests. These exercises verify offline coordination. The Foreman classifies requests. The four workers are procedural roles. The Ruby simulator uses synthetic inputs and makes no AI calls.

## Monthly planning estimates

The [reproducible model](../../memory/effort/m1.yaml) adds input and output for each role across estimated invocations. Assign each request to one scenario without double counting its steps. Bounds assume minimal context. They exclude replays, fixed instructions, extended history and logs. They do not represent confidence intervals or billing quotes. See [token efficiency and pricing](../token-efficiency.md) before using these figures.

| Activity per person | Count | Total tokens |
| --- | ---:| ---: |
| Question | 40 | 39,200–105,200 |
| Discovery | 20 | 14,400–35,200 |
| Change through design | 20 | 21,600–52,800 |
| Resume one step | 10 | 3,600–8,800 |
| Change with correction and review | 10 | 65,000–179,200 |
| Total | 100 | 143,800–381,200 |

The 10% of requests requiring corrections use 45–47% of modeled tokens. Replacing ten questions with ten additional corrections raises the monthly estimate to 199,000–534,100 tokens. Clarify acceptance criteria early and give the Reviewer the relevant diff and evidence. Keep all mandatory checks.

| People | Requests/month | Low scenario | High scenario |
| ---: | ---: | ---: | ---: |
| 1 | 100 | 143,800 | 381,200 |
| 25 | 2,500 | 3,595,000 | 9,530,000 |
| 250 | 25,000 | 35,950,000 | 95,300,000 |

## From estimate to decision

1. **Individual.** Keep one active request and resume from a verified summary. Limit logs to defects. Measure the cost of rebuilding context before discarding useful cache. Include review time, disk, Conda and CI.
2. **Team.** Sample real requests by type before expanding a pilot. Separate fresh and cached input. Track corrections, verification time and accepted deliveries. Assign a budget and owner per project and investigate variances before increasing volume.
3. **Company.** Verify isolation, project separation, secrets, authorization and audit before processing sensitive data. Estimate queues and concurrency from peak load and CI time. Linear token scaling cannot establish capacity, security or availability.

Multiply each volume by its fresh input, cache or output rate and divide the sum by one million. Use actual plan accounting for credits. Avoid charging twice for usage included in licenses.

Compare total cost per accepted delivery against the previous process for equivalent work and quality. Include usage, incremental licenses, infrastructure, labor, corrections and failed requests. Break-even minutes per delivery equal 60 times incremental nonlabor cost per delivery divided by hourly labor cost. Expand only with positive net benefit and no increase in defects or gate violations. Demonstrating ROI still requires production samples and actual rates.

[Assessment](../../memory/runs/m1.yaml) · [Model tests](../../tests/test_m1_closure.py)
