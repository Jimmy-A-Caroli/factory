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

**M3 accepted.** Both the offline and private GitHub pilots produced a brief,
an architecture proposal and a backlog with two milestones and three issues.
After an interruption, the private pilot added only the missing third issue.
A repeat made zero writes. Each plan identifies one candidate for a separate
development decision.

[M3-B](memory/decisions/0010-m3-b.yaml) · [Verified revision](https://github.com/Jimmy-A-Caroli/factory/actions/runs/52372810186) · [Planning assessment](memory/runs/m3.yaml) · [Board verification](OPERATIONS.md#recheck-a-private-planning-board)

**M4 accepted.** All seven triage checks passed. In the private Mac pilot,
the owner’s approval moved one issue to Ready. Removing it returned the same
issue to Backlog and cleared the queue. Polling is off by default. Product
execution still requires M5-B and separate approval.

[M4-B](memory/decisions/0012-m4-b.yaml) · [Verified revision](https://github.com/Jimmy-A-Caroli/factory/actions/runs/53036339385) · [Seven checks](memory/runs/m4.yaml) · [Mac recovery](OPERATIONS.md#rehearse-on-an-enrolled-mac)

## Planning a pilot

Use the [token efficiency guide](docs/token-efficiency.md) to compare a
minimal estimate with the cost of replaying context. The offline calculator
separates fresh input, cached input and output for a local session.

[Roadmap](workflow/milestones.yaml) · [GitHub board](https://github.com/users/Jimmy-A-Caroli/projects/1) · [Operating guide](OPERATIONS.md)
