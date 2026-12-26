*For both: the first decision of your copy. In T0-01 the coordinator fills in the agents' provider, asks the owner to accept it, and then sets the date, the status and the register row.*

# ADR 0001 · Adopt this template as the cluster's source of truth

`<YYYY-MM-DD, set when accepted>` · status `proposed` · author `the template` · machines `all`

## Context

You want a private cluster of AI machines, set up by AI coding agents, with you in control. The agents need one shared, durable place for inventory, plans, approvals, leases, decisions and records that works offline and survives any one machine.

The agents are usually a cloud service, so their provider receives what they see. That is a paid endpoint receiving data, which [security](../docs/security.md#data-classes) allows only by a decision such as this one.

## Alternatives

- **A Git repository with JSON ledgers and Markdown records** (this template). Works offline, reviews coupled changes together, and every agent can read and write it.
- **An issue tracker or project board.** Easy to view, but each agent needs its own access to it, and it cannot hold the records next to the code.
- **A database or queue.** A live lock, but one more service to run and back up before anything else works.
- **No shared record.** Each agent keeps its own notes. Nothing stops two agents changing one machine at once.

## Evidence

The checks in [check.py](../scripts/validate/check.py) and its [tests](../tests/test_check.py) reject an unapproved lease, an overlapping lease and a task without an owner. Git is an audit trail, not a lock: leases and the coordinator provide exclusivity.

## Decision

- **Proposal:** adopt the template as is. Use `tasks.json` as the only task tracker; a board may link to it but never replaces it.
- **The agents' provider:** `<provider and plan, from owner.md>`. It receives cluster records, this repository and the system facts the collector reads, and, as the agents work, local identifiers: the user name and home path, the host name, local addresses and the raw output of every command they run. It never receives the private class or key values: agents are told never to open the owner's personal folders or print a key. Retention is the provider's own: `<the owner checks its terms>`. The budget is the subscription in owner.md; when its limit runs out, the agents stop and wait, with no fallback.
- **Review:** the coordinator reads the repository during T0-01.
- **Owner:** `<"exact words", UTC, where>`
- **Applied or verified:** nothing yet.

## Consequences

- Every change goes through Git, so the coordinator merges and resolves conflicts.
- Validation needs Python and jsonschema on each machine.
- Approvals are text in files, so they are only as reliable as the agents that record them, and review checks them.

## Rollback

Supersede this record and move the records to the chosen alternative. Git keeps every earlier state.

## Review when

The way you track tasks changes: review latency or conflicting claims on a machine become a real problem, or the owner wants a different tracker.
