# Factory

Factory helps turn an idea into a software project with Codex. Start a new
repository or plan changes to an existing one.

> @Factory I want to build a price comparison tool.

Factory helps you decide which products to compare, where to get prices and
how to match variants of the same item. The result is a project brief,
an architecture proposal and a backlog you can track on GitHub.

## Project status

**M0 complete.** The first release checks compatibility with
[Open Factory Spec](https://github.com/warpdotdev/open-factory-spec).

**M1 complete.** The [English presentation](docs/m1/factory.pdf) illustrates the four roles and usage estimates.
The local simulation verifies handoffs between four roles,
authorization checks and recovery after an interruption.

[M1 evidence](memory/runs/m1.yaml) · [Usage scenarios](docs/m1/README.md)

**M2 accepted.** The offline registry passed project isolation and checkpoint
recovery tests at [a5967ca](https://github.com/Jimmy-A-Caroli/factory/commit/a5967cad496a57231733ed5b01b2c5bf5436ad50). The exercises cover scoped
access and recovery after interruption. The pilot uses disposable synthetic
records. See the [assessment](memory/runs/m2.yaml) and [operating guide](OPERATIONS.md#m2-offline-registry).

**M3 is ready for owner review.** Each pilot produced a plan with two
milestones and three issues. The private pilot resumed after two confirmed
issues and created just the third. A repeat made zero writes. GitHub confirmed
the enabled workflow and the owner confirmed the open-issue filter. Each plan
identifies one issue for a separate development decision.

[Planning assessment](memory/runs/m3.yaml) · [Board verification](OPERATIONS.md#recheck-a-private-planning-board)

## Planning a pilot

Use the [token efficiency guide](docs/token-efficiency.md) to compare a
minimal estimate with the cost of replaying context. The offline calculator
separates fresh input, cached input and output for a local session.

[Roadmap](workflow/milestones.yaml) · [GitHub board](https://github.com/users/Jimmy-A-Caroli/projects/1) · [Operating guide](OPERATIONS.md)
