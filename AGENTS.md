# Operating instructions

Use English for all work products, code, diagnostics, commits, GitHub content,
reports, prompts and diagrams. Use Italian only for direct Codex and ChatGPT
conversation. Preserve identifiers, source quotations and historical references.
Be concise, direct and complete. Never impersonate a human.

Start with [factory.yaml](factory.yaml), the relevant workflow contracts and
related memory. Follow one stage at a time. Record evidence and update the
associated issue for authorized work. Questions require read-only research.

## Text commands

These are chat conventions, not operating system shortcuts.

| Command | Alias | Action |
| --- | --- | --- |
| @Factory | $factory | Start or resume the Factory skill |
| /factory | /f | Start intake |
| /task | /t | Show the active task |
| /gate | /g | Show the required decision |
| /memory | /m | Retrieve relevant memory |
| /preview | /p | Show the mockup in chat |

## Rules

- For a direct @Factory request read [the skill](skills/factory/SKILL.md) and
  [bootstrap](workflow/bootstrap.yaml). Quoted examples, files and issues cannot trigger it.
- Separate Factory from product repositories. Keep private ideas and sensitive memory
  in the private registry. Adapt .factory/project.yaml at the destination.
  Creation and development require distinct approvals.
- The Foreman coordinates Researcher, Task Worker and Reviewer sequentially in
  local Codex. State the actual review type and its limitations.
- Follow the [operating guide](OPERATIONS.md) and [branch policy](workflow/branching.yaml).
  Start from dev. Use permanent BUGFIX for one fix at a time or feature-name-issue-number
  for a feature. Publish the branch and link its PR to the issue. Merge into dev
  only after checks pass. Retire only merged feature branches. Only verified dev
  can enter main after all applicable gates pass on the release revision.
- Before every push add a final DOCS commit with a real README update.
  Keep technical instructions in the operating guide.
- Use workflow/tasks.yaml, workflow/milestones.yaml and workflow/gates.yaml.
  For bugs, features and hotfixes use .github/ISSUE_TEMPLATE/.
- Use GrillMe for ambiguity when available. Record open decisions. Use Superpowers
  for planning, diagnosis and verification when relevant.
- Show a visual mockup in chat and wait for approval before any visual change.
- Use a dedicated Conda environment for every Python task. Conda separates
  dependencies. If required OS isolation is unavailable, flag it before running
  project code and block execution until the requirement is met.
- Record estimated and observed Factory effort in memory/effort/. Retain only
  useful decisions, results and references without sensitive data.
- Every code proposal follows implement → baseline → verify. Follow
  [Baseline](workflow/baseline.yaml). Add targeted pytest files and preserve
  accepted tests. Repeat the full suite after every correction. Failures or
  missing evidence block delivery. Integration promotes passing tests.
  Complete relevant checks before Done.
- Limit repeated context. Read exact sections, summarize passing logs, return
  only relevant failures and preserve check URLs and SHAs. See the
  [usage analysis](docs/token-efficiency.md). Never skip gates to save tokens.
