# Factory token efficiency and delivery economics

**Decision for #20.** Offer a measured pilot. Do not promise a fixed number of deliveries from a Pro subscription. The [M1 forecast](m1/README.md) is a minimal-context workload estimate. It excludes session history, repeated tool responses, environment setup, verification, release work and other sessions. The Ruby simulator itself uses no AI tokens. A simulated role invocation is not a metered model call.

## Pricing reference, December 25, 2026

Use **ChatGPT Pro 200 at USD 200 per month** as the individual planning reference. Pro 100 and Pro 500 have different allowances. Pro shares a weekly allowance across ChatGPT and Codex. Check actual availability and resets in account settings. The subscription does not specify a fixed number of deliverable projects. [OpenAI Pro tiers](https://help.openai.com/en/articles/9793128-about-chatgpt-pro-tiers)

| Standard speed, credits per million | Fresh input | Cached input | Output |
| --- | ---: | ---: | ---: |
| GPT-6.3 Astra | 200 | 10 | 1,000 |
| GPT-6.2 Sol | 50 | 2.5 | 250 |

Use these rates for a comparable workload measure. Included usage applies before eligible extra credits. Actual credit pricing depends on the plan or agreement. Check model, speed, add-ons and billing records before quoting a customer. Do not convert the subscription price to an invented dollar rate per token. [OpenAI rate card](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business) · [Plan and billing details](https://learn.chatgpt.com/docs/pricing)

For Astra, divide the sum of 200 times fresh input, 10 times cached input and 1,000 times output by one million. Fresh input is input minus cached input. Do not add reasoning tokens already included in output. For mixed models, price each segment separately.

## Check the planning range

The M1 mix of 100 monthly requests per person assumes 119,000–301,000 input and 24,800–80,200 output tokens. Treat the modeled input as fresh for this comparison. Add replay separately. These are arithmetic scenarios with no claim of measured service capacity.

| Scenario | Standard Astra credits per 100 requests |
| --- | ---: |
| Original minimal context | 48.60–140.40 |
| Add 10,000 cached tokens per request | 58.60–150.40 |
| Add 10,000 fresh tokens per request | 248.60–340.40 |
| Add 10 model calls each replaying 50,000 cached tokens per request | 548.60–640.40 |

A large gross token count can overstate cost if most input is cached. Ignoring replays can also understate the actual workload. Evaluate both. Dropping 100,000 cached tokens saves one credit only if it does not introduce 5,000 new input tokens or 1,000 additional output tokens. Preserve reusable prefixes where useful. Test compaction on comparable work.

## Accessory pipelines to evaluate

These are proposed experiments. No new daemon, CI bypass or scheduled automation is installed.

| Stage | Change to test | Evidence and stop condition |
| --- | --- | --- |
| Intake | Load a stable index plus current issue, applicable gates and referenced decisions. Fetch details by path and revision. | Measure new input. Restore full context on missing dependencies or changed scope. |
| Research | Read only relevant tools. Filter and deduplicate results in local code. Return small excerpts with source IDs. | Track bytes passed to the model and missing-source defects. Preserve authoritative sources. |
| Implementation | Run formatting, validation and deterministic checks in scripts. Give the worker a diff, objective and failing assertion. | Count retries and maintain the complete test suite. Never drop negative cases. |
| CI and release | Let a local process wait for the exact run. Return the final conclusion, head SHA, test counts and URL once. Expand logs on failure. | Recheck the latest run, approvals and SHA before merging. Treat a timeout or superseded run as pending. |
| Handoff | Persist a short, private checkpoint with IDs, base, candidate, decisions, failures and next action. | Compare resume overhead and stale-decision risk. Reconcile changed revisions before acting. |
| Model selection | Evaluate a lower-rate model on deterministic summaries and classification. Keep high-risk changes and uncertain reviews under the existing process. | Match cases and count all retries. Equal volumes would cost one quarter on Sol. Verify quality before switching. |

Stripe documents mixing deterministic checks with agent decisions and limiting remediation loops. Its specific retry count is a design reference, not a local waiver. [Stripe Minions](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2)

OpenAI describes a concise repository entry point and progressively loaded documentation. [OpenAI engineering](https://openai.com/index/harness-engineering/)

Anthropic describes tool discovery and filtering results before returning them to the model. Its examples concern different workloads. Do not transfer their savings percentages to Factory. [MCP tool execution](https://www.anthropic.com/engineering/code-execution-with-mcp) · [Context management](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)

GitHub documents completion events for checks. A notification can trigger an authenticated status lookup. Preserve repository protections and check the exact revision. [GitHub webhook events](https://docs.github.com/en/webhooks/webhook-events-and-payloads#check_run)

## Reproduce locally

Use one trusted local JSONL session with a single model and speed per window. Keep raw logs private. The [calculator](../scripts/usage.py) reads stdin and only emits aggregate counters. Provide timezone-aware ISO timestamps. Start is inclusive, end exclusive. Use the complete ordered session so an earlier reading can anchor the first selected delta.

```sh
bash scripts/task-env.sh usage create
bash scripts/task-env.sh usage run python scripts/usage.py --model gpt-6.3-astra \
  --start 2026-12-25T19:34:00Z --end 2026-12-25T19:56:00Z < "$SESSION_JSONL"
```

The counter checks input, cache, output and total consistency, ignores repeated cumulative snapshots and rejects inconsistent deltas. It does not discover other sessions, identify billing tiers or infer charges. Confirm coverage separately. Keep unknown costs null. Recheck [rates](../workflow/usage.yaml) before reuse.

## Pilot decision

Use matched cases across questions, ideas, triage, correction, resumption and release. As an initial design, start with 10 paired cases per class, expand before relying on tail estimates, and report sample size and uncertainty. Compare on the same base with comparable cache state, model, speed, scope and gates. Alternate execution order and keep real production writes out of replay.

Report total credits including failures divided by accepted deliveries, median and p90 per class, elapsed and human review time, reruns, defects and approval failures. Keep a holdout set. Pilot threshold proposed for discussion is at least 20% lower credits per accepted delivery, no new bypass or privacy incident, unchanged required tests and no deterioration in defect or rework rate. Reject apparent savings that shift cost into human review. Keep human decisions explicit.

For a single user, USD 200 divided by 10, 25 or 50 accepted deliveries allocates USD 20, 8 or 4 per delivery if the entire subscription is assigned to Factory. These figures assume the stated throughput and exclude overages, labor and infrastructure. They do not predict allowance. For an organization, price the applicable seats, access controls, isolation, CI capacity, secret management and audit obligations separately. Use the actual workspace agreement and measured delivery mix. Do not share a personal account or extrapolate a linear seat count into a company quote.
