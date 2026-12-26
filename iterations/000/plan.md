*For agents and the owner: the plan of iteration 000, from an empty copy to a working cluster. Read at the start of every session in this iteration.*

# Iteration 000: a working private cluster

**Goal.** The owner's machines serve open-weight models privately, through one gateway, to a chat app, a coding CLI and any optional tools the owner wants, for the use cases drawn from the owner's goals. Every step is approved, recorded and reversible.

**Entry state.** Every machine is held. In T0-01 the coordinator fits the ledger and gate records to the machines in `owner.md`.

**Exit.** The owner signs off (T0-10), and the coordinator tags the accepted commit `iteration-000`.

## Phases

| Phase | Tasks | Allowed while held? | Ends when |
|---|---|---|---|
| A · Set up | T0-01 | yes | owner.md is in, the ledger and gates use its node ids, and check.py passes |
| B · Inventory | T0-02-`<node>` | yes, read-only | each machine has a reviewed collector record and notes record |
| C · Use cases and roles | T0-03, T0-04 | yes, documents only | the owner accepts the use cases and a roles decision |
| D · Build, one machine at a time | T0-05-`<node>`, T0-06, T0-07, T0-08 | no: release, approved plan and lease | each part passes its direct checks, then the routed ones |
| E · Acceptance | T0-09 | no: release, approved plan and lease | every check below has a pass, fail or skip record |
| F · Sign-off | T0-10 | yes | the owner's decision is recorded |

The [task ledger](tasks.json) is authoritative; this table is its summary.

## How the iteration runs

- **One change at a time per machine**, each under its own approved plan and lease, per the [deployment runbook](../../runbooks/deploy.md).
- **Packages are split first.** T0-06, T0-07, T0-08 and T0-09 span machines. Before any of them is assigned, the coordinator creates one task per machine, such as `T0-06-<node>`, with its own dependencies. The package itself is accepted when all its parts are, so a task that depends on it waits for every part.
- **Direct first, then routed.** Each machine's model server passes its direct checks on loopback before the gateway routes to it.
- **Short checks.** Keep each check to minutes where you can. A longer run needs the owner's approval with its cost and the decision it answers.
- **Keeping what exists is a valid outcome.** If nothing improves on the current setup, say so.
- **A dropped task no longer blocks** the tasks that depend on it. The coordinator says in the dependent task's notes why it can go ahead.
- **Releasing one machine never releases another.**

## Acceptance checks for T0-09

Fix each check's exact steps and pass marks in the T0-09 plans before running them. The use cases' own checks, in `use-cases.md` once T0-03 writes it, run alongside these. Skip a check that cannot apply, with the reason; for example, A07 and A08 need two serving machines.

| Id | Check | Pass when |
|---|---|---|
| A01 | Inventory | every machine has a collector record and notes record; unknowns are explicit |
| A02 | Direct endpoints | each model server answers health, a chat reply and a streamed reply on loopback |
| A03 | Gateway routing | each alias reaches the right machine and model, and the reply says which |
| A04 | Tool calls | a model meant for agents makes a valid tool call and uses the result |
| A05 | Structured output | a reply matches a given JSON schema, or the model is marked as not supporting it |
| A06 | Coding CLI | on a throwaway test repository, the CLI edits the allowed file, runs the tests and is refused outside the repository |
| A07 | Two machines at once | two tasks run at the same time on their intended machines |
| A08 | Failure | with a machine off, its entries fail with a clear error, and nothing falls back |
| A09 | Security | keys are required, model servers listen on loopback only, nothing listens publicly, and the privacy scan passes |
| A10 | Restart and rollback | an approved restart, and an approved rollback of one change, both work as recorded |
| A11 | Reboot | after each machine reboots, its services come back with nobody touching them |
| A12 | Repeatable | the pinned versions and recorded commands are enough to set up a machine again |
| A13 | Use cases | each use case in use-cases.md passes its own check |

Use harmless test data and throwaway repositories only. Never test failure by interrupting the owner's work.
