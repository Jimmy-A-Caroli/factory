# Factory operating guide

Use [AGENTS.md](AGENTS.md) for entry rules. Write all project materials in English. Keep direct Codex and ChatGPT conversation in Italian. The YAML files define scope and state. Issue history records evidence and decisions.

## GitHub development

Start with the issue, permissions, current remote heads, active work and existing PRs. Verify origin. Preserve local changes in their original checkout. Work in a separate checkout with a dedicated environment. Track issue, task, branch, revision, PR, evidence and approvals together. Respect [the branch policy](workflow/branching.yaml).

### Fixes

Use the permanent BUGFIX branch for one bug at a time. Verify the prior fix is integrated into dev before starting the next one.

```bash
git fetch origin --prune
git switch BUGFIX
git merge --ff-only origin/BUGFIX
git merge --ff-only origin/dev
```

On first use, track origin/BUGFIX with `git switch --track origin/BUGFIX`. If histories diverge, reconcile them without resetting or force pushing. Reproduce the issue, fix it, test and open a PR to dev. Include the issue number. Refresh and rerun checks if dev advances. Preserve BUGFIX after merge.

### Features

Create one branch per feature from current dev. Use lowercase words and hyphens ending in the issue number, for example `branch-policy-14`.

```bash
git switch -c branch-policy-14 origin/dev
# Implement, verify and add the final DOCS commit before publishing.
git push -u origin branch-policy-14
```

Track the branch on GitHub and reference the matching issue in the PR. Retire only merged feature branches after verifying integration.

### Integration and release

- **dev** receives PRs from features and BUGFIX. Verify the issue, targeted tests, full Baseline, project checks, review and applicable approvals on the current revision. Rerun Baseline on the integrated commit.
- **main** is authoritative. Release only from dev in this repository via a merge commit. Review the entire delta and require passing dev push CI on the exact candidate SHA, PR CI, review, verification and release approvals. Verify CI on main after merge.
- **Failures** block delivery, including missing or pending checks. Correct through dev, including hotfixes. Never push directly to protected branches or bypass checks.

[Branch checks](scripts/check-branch.rb) enforce PR direction, issue references, current BUGFIX ancestry and dev push evidence. Verify issue meaning, functional evidence and permissions separately. Restrict deletion and force pushes on permanent branches. Require PRs, resolved conversations and baseline on dev and main. Administrative protections are separate from CI.

### Commits

Use a code and a concrete summary. Include issue references for bugs and features.

| Code | Purpose | Example |
| --- | --- | --- |
| BUGFIX | Correct an issue and describe the defect | BUGFIX #42: preserve compound surnames |
| FEATURE | Deliver a feature for one or more issues | FEATURE #42 #43: add author filters |
| SETUP | Configure an instance, process or parameters | SETUP: define the Main environment |
| DOCS | Maintain documentation | DOCS: update the release overview |
| UPDATE | Other changes, including issue-related work | UPDATE #20: translate diagnostics |

Before **every push**, update README to reflect the actual state in an additional final DOCS commit. Repeat relevant checks on that commit. Keep technical procedures here.

## Roadmap

The [roadmap](workflow/milestones.yaml) defines dependencies, capacity, submilestones, required evidence and recovery. Each milestone has one issue in [Factory Development](https://github.com/users/Jimmy-A-Caroli/projects/1). M3 targets delivery of a resumable product plan. M7 exercises the full development and release process.

| Milestone | Outcome | Prerequisites | Person-days |
| --- | --- | --- | --- |
| [M0 · #2](https://github.com/Jimmy-A-Caroli/factory/issues/2) | Consolidate the factory blueprint and checks | — | 2–4 |
| [M1 · #3](https://github.com/Jimmy-A-Caroli/factory/issues/3) | Coordinate Foreman, Researcher, Task Worker and Reviewer | M0 | 3–5 |
| [M2 · #4](https://github.com/Jimmy-A-Caroli/factory/issues/4) | Separate the private registry from products and the public factory | M0 | 3–5 |
| [M3 · #5](https://github.com/Jimmy-A-Caroli/factory/issues/5) | Take @Factory from idea to repository with plan and board | M1, M2 | 5–8 |
| [M4 · #6](https://github.com/Jimmy-A-Caroli/factory/issues/6) | Automate GitHub triage and development approvals | M3 | 3–5 |
| [M5 · #7](https://github.com/Jimmy-A-Caroli/factory/issues/7) | Isolate source, processes and Conda environments per task | M3 | 4–7 |
| [M6 · #8](https://github.com/Jimmy-A-Caroli/factory/issues/8) | Measure effort, compute and private memory reuse | M2, M3 | 3–5 |
| [M7 · #9](https://github.com/Jimmy-A-Caroli/factory/issues/9) | Verify the development cycle, review and Git delivery | M4, M5, M6 | 4–6 |
| [M8 · #10](https://github.com/Jimmy-A-Caroli/factory/issues/10) | Build the company software and AI template catalog | M3 | 8–14 |
| [M9 · #11](https://github.com/Jimmy-A-Caroli/factory/issues/11) | Future improvements · Migrate Factory to AWS and centralize secrets | M7, M8 | 10–18 |
| [M10 · #12](https://github.com/Jimmy-A-Caroli/factory/issues/12) | Launch @Factory from Slack and Microsoft Teams through Codex and AWS | M9 | 8–14 |

M1 and M2 share M0 as prerequisite. Both require their own A decisions. After M3, M4, M5, M6 and catalog design can run independently. Prioritize M5 when capacity is limited because execution depends on isolation. M7 requires all three operational tracks.
Cumulative effort estimates are 13–22 person-days through M3, 27–45 through M7 and 35–59 including M8. Independent staffing gives a theoretical 18–30 working days through M7 excluding waits. Staffing and delivery dates remain open.

1. Gate A requires the owner's scope and start decision.
2. Check off each submilestone only with evidence. Record cause, owner and resume point for blockers.
3. At gate B, the Reviewer maps evidence to criteria. The owner records approved, revise or cancel with date, revision, rationale and publishable evidence. Only approved can lead to Done. Keep product creation, development and visual approvals distinct.

### Company templates

The [catalog](templates/catalog.yaml) specifies versioned manifests, module owners, compatibility, conflicts, migration and rollback. It covers frontend, backend, web apps, design systems, Codex skills, MCP servers, agents, orchestration, prompts, model access, data and retrieval pipelines, evaluations, safety, events, jobs, environments, CI, infrastructure, observability, incident response and documentation. Select during planning. Code generation requires M5 and explicit development approval. Preview affected files and preserve local changes. Validate the web and knowledge assistant pilots before accepting the catalog.

### Future AWS and chat work

[M9](workflow/aws.yaml) proposes authenticated GitHub events, SQS, Step Functions, DynamoDB, encrypted S3, Fargate and audit controls. Keep GitHub for collaboration. Centralize references in Secrets Manager with project, environment and request separation. Never expose secret values in prompts, code, logs or evidence. Approve budget, data handling and each migration group. Test rotation, recovery and a single writer before retiring local monitoring.

[M10](workflow/chat.yaml) is optional for M9 and follows M9-B. Require verified Slack and Teams plugins in Codex and authenticated event ingress for each platform. Normalize valid mentions, deduplicate and reply in the original conversation. Keep private details and approvals in authorized channels. Resume in Codex by opaque reference. Verify both pilots and independent revocation before release.

## From idea to project

Select Factory with @ in supported chat or use $factory in the CLI or IDE.

> @Factory I want to build a price comparison tool.

The [skill](skills/factory/SKILL.md) follows the 14-stage [blueprint](factory.yaml). Foreman, Researcher, Task Worker and Reviewer are procedural roles in local Codex. The codex-local alias denotes the active model. External runtimes need a supported model and runner. Codex uses authenticated GitHub tools.

On a new Mac, if the destination is free, run from the Factory root.

```bash
mkdir -p "$HOME/.agents/skills"
ln -s "$PWD/skills/factory" "$HOME/.agents/skills/factory"
```

### Product plan

Follow [bootstrap](workflow/bootstrap.yaml). Clarify audience, sources, outcome, scope and constraints. Propose a name, location and creation or adoption mode. After approval, create or adopt the repository and prepare .factory/project.yaml, brief.yaml, architecture.yaml and backlog.yaml. Include measurable criteria, dependencies and architecture review evidence. Use the private owner repository and linked private Project on GitHub, or the YAML backlog locally.

```bash
ruby scripts/project.rb init /path/to/product
ruby scripts/project.rb check /path/to/product
ruby scripts/project.rb delivery /path/to/product
```

Initialization preserves existing files. Complete them before check. Run delivery after recording resource URLs. Verify actual GitHub visibility, IDs and associations separately. Stop at the plan. Development needs separate approval.

## M0 and Baseline

See [M0 prompt](workflow/m0-prompt.yaml), [M0-A](memory/decisions/0002-m0-a.yaml), [M0-B](memory/decisions/0003-m0-b.yaml) and [assessment](memory/runs/m0.yaml). The [PR check](https://github.com/Jimmy-A-Caroli/factory/actions/runs/51656250765) and [main check](https://github.com/Jimmy-A-Caroli/factory/actions/runs/51666498920) for [PR #13](https://github.com/Jimmy-A-Caroli/factory/pull/13) each passed 78 tests.

The [compatibility matrix](workflow/compatibility.yaml) pins Warp 0.2.0 and [MIT schema](vendor/warp/) digests. Ruby validates digests, references and flat-graph reachability with exits from every stage. Baseline validates JSON schemas offline. Review textual conditions manually. Remote runtime compatibility depends on the client.

Product profile v1 can customize research questions and architecture and verification checks. All six gates apply even when required_gates is omitted. Both check and delivery reject gate and transition replacements.

Every code change follows implement → baseline → verify. In a separate checkout, pin the accepted revision and clone Main before editing. Add targeted cases in new tests/test_*.py files. Reproduce defects or specify expected behavior and boundaries before implementation. Review assertion quality and both test runs.

```bash
BASE_SHA=$(git rev-parse origin/dev)
bash scripts/task-env.sh example create
bash scripts/task-env.sh example run python scripts/baseline.py "$BASE_SHA"
git diff --check "$BASE_SHA"
```

For releases use origin/main. The [runner](scripts/baseline.py) executes each new file then the entire suite. Protect accepted tests. Reject missing tests, empty suites, skip, xfail, xpass and deselection. New passing tests join the base at integration. Repeat after each correction and base change. Record failed for a defect or omitted test and blocked for unavailable prerequisites. Keep issue, SHAs, candidate tests, suite result, review type and outcome together.

### Environment and tracking

Miniforge lives under $HOME/miniforge3. Main uses [environment.yml](environment.yml). The task script clones it with --copy. Run `bash scripts/task-env.sh bootstrap create` and `bash scripts/task-env.sh bootstrap run python --version` for the bootstrap example. Conda separates Python dependencies. OS isolation remains open in [#1](https://github.com/Jimmy-A-Caroli/factory/issues/1) and [#7](https://github.com/Jimmy-A-Caroli/factory/issues/7).

Use [GitHub configuration](workflow/github.yaml), issue forms and [task records](workflow/tasks.yaml). Auto-add applies to open issues. Keep stage separate from Backlog, Ready, In Progress, Review, Done and Blocked. Type and Stage fields and proposed labels remain planned. Use title prefixes and update YAML manually. See [open decisions](workflow/refinement.yaml). Automatic Mac polling remains pending. Keep product ideas and operational memory private.

## M1 local coordination

Classify direct input and apply the profile. Use GrillMe for ambiguity or ask the decisive question. Assign a provisional stable project ID before creating resources. Retain it on adoption. Use a request_id per request and unique run IDs in its chain. Pass only the goal, revision, criteria, references and required input. Roles cannot extend permissions.

```bash
ruby scripts/validate.rb
ruby scripts/scenario.rb < workflow/scenario.yaml
ruby scripts/scenario.rb < workflow/review-example.yaml
```

The [execution contract](workflow/execution.yaml) governs handoffs. The offline CLI accepts a single YAML or JSON document on stdin and returns JSON. Invalid inputs exit nonzero. Read outcome, cause, pending, responsible, runs, counts, attempts and reviews. A pass is synthetic evidence only. The CLI uses fake effects, cannot publish or authenticate people and does not isolate processes.

- Use direct origin only for direct requests. Set intent to question, idea, change or ambiguous. A quotation remains data. The Foreman returns read-only answers. For change set visual and optionally triage_only. Bind the same mockup reference to request and visual decision.
- Record decisions for creation, development and visual as in the review example. Verify real actor, evidence, objective and revision first. The owner fixture is synthetic. The simulated plan assumes a successful plan_review. Verify real plans separately.
- To interrupt, set pause_after to the preceding stage. Pass the returned checkpoint to the same request in a new process. Remove pause_after and supply only missing decisions or choices. For example, require format and separator and keep CSV in choices. Preserve prior reviews. Use the latest trusted checkpoint. Reconcile stale revisions manually. Fixtures are unsuitable for persistent concurrent storage.
- The Reviewer receives objective, criteria, base, artifacts, revision and proof. The Foreman relays findings to the Task Worker. Mark independent only with separate evidence on the same candidate. Otherwise use same_session.
- Each new stage activity uses one role invocation. Prefix replay does not recharge finished work. Synthetic limits are 12 Foreman, 2 Researcher, 3 Task Worker and 6 Reviewer calls with two technical corrections. See [estimates](memory/effort/m1.yaml) and the [efficiency assessment](docs/token-efficiency.md). Send deltas, summarize successful logs and keep every required Baseline.

## M2 offline registry

Use [the adapter](scripts/registry.py) through a trusted host with the
[registry policy](workflow/registry.yaml). M2 covers synthetic fixtures and the
offline M1 simulator. Keep registration separate from product creation and
development consent. Supply confirmed path, repository ID, trusted origin,
owner, access and private visibility from the same observation. Pause on stale
or conflicting facts. The adapter receives synthetic observations from tests.
Stop other clients before a move or transfer. Authorize either explicitly.
Only the owner can verify a transfer. The independent authority floor blocks
recovery from a pre-transfer copy. Keep the system paused until the owner can
provide a verified copy matching the new owner or reverify offline. A transfer increments the authority
epoch. Preserve the prior trace for audit and collect fresh approvals on a new
request. The archive is readable with permission. It blocks updates.

Use an isolated checkout and a Main clone. Run the four files listed in
[the M2 plan](workflow/m2-prompt.yaml) in order, then the cumulative Baseline.
Tests create disposable stores outside the repository. They require Ruby,
Python and Git. Run from the checkout root. The following example uses only
data generated by the tests.

```sh
bash scripts/task-env.sh m2 create
bash scripts/task-env.sh m2 run python -m pytest -q tests/test_m2_*.py
bash scripts/task-env.sh m2 run python scripts/baseline.py origin/dev
```

The owner protects three disjoint canonical roots for the database, independent
outbox and backups outside every checkout. Supply all checkout roots as exclusions.
Require trusted owner-managed parents, volume encryption and restrictive OS
permissions. The adapter checks ownership, links and modes. The host verifies
encryption and caller identity. A process under the same account has equivalent
OS access. Keep the control database durable across primary loss. Its deletion
barriers and backup checksums must survive recovery. Never initialize over a
missing store or recover from an unverified control database.

Pass a trusted map of project IDs to actions as grants. An empty map denies all.
Reserve grants=None for owner processes. Keep secrets in the external vault.
Use only opaque ref/ handles with 32 lowercase hexadecimal characters. Synthetic
request text, decisions and reasons must be sanitized by the trusted host before
entry. Keep real inputs, timestamps tied to private actions, queues and trace
data out of Git and public tools. Authorize a record before reading or mutating it.
The adapter accepts offline M1 checkpoints for pending idea and change scenarios.
Pass an operation ID and expected version to advance. Retrying the identical
command returns its recorded version. Resume revalidates the stored trace through
the offline Ruby driver. A timeout requires reconciliation by operation ID before
any retry. Stop on unknown outcomes. The simulator performs no external writes.

### Retention and recovery drill

- Keep active data until owner deletion. Review archived records at day 30.
  A review identifies candidates. Only the owner can explicitly confirm a purge.
  Keep opaque erasure barriers while old copies can resurface. Remove expired
  copies on daily rotation. Treat unresolved events and conflicts as private
  quarantine requiring owner reconciliation. Physical media disposal is external.
- Schedule and verify one snapshot per UTC day in an owner-protected location
  separate from the primary. Keep seven daily slots. The offline exercise calls
  snapshot with synthetic epoch seconds. The owner must arrange real scheduling
  and monitor freshness before activation. Targets are 24 hours of data loss and
  four hours to recover. Test those targets on the intended volume before use.
- Fail closed on any storage failure. Only approved archive intents with opaque
  identifiers and timestamps can be deferred. Never publish from the queue.
  Require the caller to retry explicitly if the queue also fails.
- Stop clients and drain writers first. With owner permission attach with
  recovery=True and grants=None, using the original control store and exclusions.
  Call pause. Preserve damaged files privately, handle stale sidecars offline,
  then call restore with the current epoch time. Validate the latest copy and
  deletion barriers before replacement. Treat verification errors as blockers.
- Call reconcile twice. Compare event counts, inspect conflicts privately, and
  verify project isolation in staging. Reconcile unresolved effects against
  owner evidence. A quarantine blocks activation. Keep the store paused until
  the owner resolves it. Call activate only after successful checks. With fresh
  scoped readers verify both positive and negative lookups before resuming work.
  Record durations, counts and fixed outcomes only. Keep the private diagnostic
  record separate from the public assessment.

## M3 intake and creation review

[M3-B](memory/decisions/0010-m3-b.yaml) accepts the two planning handoffs on
[verified dev](https://github.com/Jimmy-A-Caroli/factory/actions/runs/52372810186).
See the [seven criteria](memory/runs/m3.yaml) for delivery, recovery and
the distinction between owner-supplied settings and live readback. A first
eligible issue requires its own development decision. Keep private records
in owner storage and review archiving within 30 days of acceptance.

Follow [the contract](workflow/m3-prompt.yaml) in order. The Foreman supplies trusted
origin and intent and calls `discover` in [bootstrap.py](scripts/bootstrap.py) for
synthetic price matching. Pass private answers from the same project and request.
Group missing fields. A completed brief is a proposal. A change to the objective
or destination invalidates earlier consent.

Build one immutable Proposal per target with the authenticated actor, project and
request, objective, verified revision, mode, owner, canonical path, create or adopt
operation, exact permissions and plan digest. For adoption also bind the file
inventory and immutable remote ID if present. Present the proposed scope privately.
The owner can approve, revise or cancel each proposal separately. Wait before
directory creation, cloning, product writes or record enrollment.

The trusted host provides a current direct decision through the receipt callback,
independent of issue content. Match approval against the digest and verify the
current revision. The host checks evidence, identity and revocation privately.
Use the private M2 capability map and scoped read transaction. Require owner-only,
non-overlapping canonical storage outside checkouts. Local review makes no remote
calls. For GitHub pass a complete authorized inventory with verified facts.
Unknown inventory, inconsistent identities and duplicate matches block work.

The precheck is read-only. Recheck before each effect under exclusive control.
Save intent and read back effects in the private store before proceeding.
Inspection of an existing checkout grants no edit rights. Stop for a new decision
on unexpected files or changed rules. No live pilot has been certified at this stage.

### Pending operations

The [intent log](scripts/intents.py) exercises pre-enrollment failures with a
trusted offline owner. Keep its directory separate from the M2 roots and
repositories. Pass opaque project, request, run and operation keys, the proposal
digest and an expected version. Generate references and any credentials outside
the model. Reopen using the original root. A missing log blocks resumption.

Write intent, claim the dispatch and commit before sending an effect. On restart
use the same action key across run IDs. A dispatched action requires an authorized
read. Confirm a unique match or record authoritative absence with an opaque proof
before retrying. Ambiguous results stay pending. A confirmed effect is terminal.
Recheck owner consent, current target and revision for each attempt. The checksum
detects accidental edits. Same-user processes share authority. Restoring an older
copy requires manual reconciliation against the live inventory before writes.

### Review a local planning handoff

1. Recheck the approved revision, canonical path and exact action scope against
   the trusted private receipt. Verify owner permissions, encrypted storage,
   checkpoint access and repository identity before effects. Refuse adoption on
   any conflict. Compare existing files, including untracked content, before writing.
2. Run the existing Ruby check, then use [plan review](scripts/plan_review.py) on
   the four files returned by load_plan. Keep references private. Identify missing
   choices by field. A duplicate key, symlink, attempted gate replacement,
   unverifiable acceptance statement or unresolved dependency blocks delivery.
   Review the technical reasoning against the concrete scenario separately.
3. Save the exact approved plan fingerprint and evidence privately. Verify the
   selected issue has an eligible status and all predecessors are Done. Run Ruby
   delivery and verify_local with the saved fingerprint. Keep development approval
   separate even for the first unblocked issue.
4. Reopen in a fresh process with network access disabled. Compare tracked and
   untracked bytes, history, transaction receipts and IDs before and after. On
   mismatch preserve the work and stop. Return the README, plan, first candidate
   and remaining decisions privately. Publish counts only.

The [offline rehearsal](scripts/delivery.py) uses a paginated synthetic adapter.
Check every previously observed effect again before dispatch. Retry only after
authoritative absence. Unknown identity or unverifiable workflow filters must
block live acceptance. Keep the fixture out of the live publishing path.

## Recheck a private planning board

Start in the trusted host with the current scoped decision and private log.
Verify actor, plan revision, repository and Project node identities. Stop on
revocation, drift or incomplete pages. Filter API output in the host. Never copy
the private inventory, links or settings captures to Factory, CI or PRs.

1. Reopen confirmed intents under the original project and request. Compare all
   open and closed issues, including the last page. Exclude pull requests.
   Match the scoped marker with the issue node, milestone, title and criteria.
   On an ambiguous response, read the effect before considering another write.
2. Check private repository and Project ownership, the reciprocal link, Board
   layout and status options. Join issue nodes to active items, dependencies
   and planned statuses. Check origin, default branch, every permanent ref
   and the commit tree against the reviewed delivery. Preserve closed history.
3. For the pilot, open the private Project's Workflows menu. Select Auto-add to
   project, edit the source repository and apply the exact open-issue filter in
   [the project policy](workflow/github.yaml). Save and turn on the workflow.
   Existing membership alone cannot verify future enrollment.
   [GitHub configuration guide](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/adding-items-automatically)
4. Obtain an owner observation of the selected source, filter and enabled
   workflow in the private channel. A direct owner statement can update the
   filter for a previously observed source. Record its provenance separately
   from the authenticated enabled state. Bind the observation to the observed
   Project, repository and workflow node IDs. Read the enabled state again. The host passes the
   pinned scope, REST repository, GraphQL Project and observation to
   [verify_board](scripts/private_board.py). The observation uses project,
   repository, workflow and filter keys. Missing evidence blocks acceptance.
   Keep the private observation outside product and Factory files.
5. On an authorized settings change, compare the new inventory to the prior
   checkpoint and allow only the confirmed workflow delta. Repeat with API
   writes denied in a new process. Compare complete inventories again. A new
   issue, permission change, changed tip or ambiguous match requires review.
   Give the owner the first eligible issue and remaining gates privately.

The authenticated pilot host runs separately under scoped creation authority.
The repository checks readback and rehearses recovery offline. The checks
grant no permission to create resources or start development.

## M4 local GitHub triage

[Policy](workflow/triage.yaml) starts disabled. A private host injects the authenticated
reader and a separate two-field writer. The offline role in workflow/execution.yaml
retains read access only. Ordinary checkouts, CI and product repositories have no enrollment.
The private host owns credentials, FileVault verification, the scoped M2 binding,
its key, the process lock and the short-lived Mac authorization. It lives outside Git.
The GitHub connector cannot attest the full item schema and actor timeline in one
scoped read. The enrolled host uses authenticated GraphQL with private keychain access.

### Rehearse on an enrolled Mac

Use the absolute path supplied in the private owner channel as `$HOST`. Run the pinned
Conda interpreter from the dedicated task environment. A checkout alone cannot enable
the pilot. Verify host permissions, receipt expiry, private repository and private
Project membership, identity, exact label and field IDs with `"$HOST" check`. Only the
owner starts the window. `scripts.triage_host.rehearsal_plist` constructs a user agent
with immediate first run, 300-second interval and no keep-alive. The private control
directory holds the plist. Bootstrap it in the current GUI domain only. Keep it
outside login startup folders. Reject repeat starts, overlapping polls and clock drift.

| Host operation | Effect |
| --- | --- |
| `start` | Spend a single owner start receipt for up to 60 minutes. |
| `status` | Check timer, window and last aggregate observation without polling. |
| `once` | Recheck the same scope during the window in a fresh process. |
| `dry-run` / `replay` | Compare an overlapping interval or full inventory without advancing the cursor or writing to GitHub. |
| `pause` | Fence writes, freeze grants and retain pending changes for the offline drill. |
| `resume` | Within the original window, recheck authority and catch up from disk. |
| `stop` | Fence access immediately, unload the user agent and retain evidence. Check status again. |

After expiry, reject all polling and effects. Verify unload with status and stop
locally if the Mac went to sleep. A new enrollment requires separate consent.
Keep the private ledger for the approved M2 retention period. On access loss,
partial history, unexpected issue, schema drift, unresolved intent or human edit,
freeze the queue. The Foreman records the blocker, deadline and next safe read.
Use chat while stopped. Reconcile by immutable identity before resuming.
Never resend an uncertain mutation on the basis of an empty response.

The pilot scans both complete synthetic timelines, including closed issues.
A partial page blocks the scan. The collector compares previously retained
provider event IDs with the current history. If an event disappears, it freezes
the queue before promoting the cursor. A later edit can supersede an edit timestamp
derived from the issue snapshot. The owner must resolve a missing timeline event.
Queue reads and board decisions expire one poll after the last verified observation.

Count only retained history, including the latest
observed edit stamp. GitHub may collapse earlier edits between scans.
A material change invalidates scope even if the gate is still present.
The owner personally adds the agreed label after the pending scope is shown,
then removes it after authenticated Ready readback. Only a new event from the
pinned owner on that unchanged scope can grant label consent. A trusted direct chat
receipt is a separate host input. The rehearsal uses the label path. A context
issue is informational and a hotfix changes priority only.

The host projects only the first prelinked member. The marker on a plan issue
requires a trusted M3 receipt. The two synthetic classifications come from enrollment.
Type stays in private task state. Only Status and Stage may change. Stage remains
Triage. Ready is inert. Closed items become Blocked and reopening requires fresh
triage. Preserve other fields. Verify one member and read back every effect.
M5-B and separate product authorization are required before execution.

### Verify offline

Use the dedicated task environment and the immutable approved dev base.
Run each M4 pytest file listed by [the contract](workflow/m4-prompt.yaml),
then run `bash scripts/task-env.sh m4 run python scripts/baseline.py "$BASE_SHA"`.
The two-issue replay interrupts a process on a tied page, reopens the ledger,
checks eight prefixes, repeats the window and separately observes coalesced history.
CI uses synthetic responses only. Keep actor identifiers, timestamps, receipts,
raw payloads, logs and coordinates in owner-only storage. Record aggregate evidence
in [the run](memory/runs/m4.yaml).
