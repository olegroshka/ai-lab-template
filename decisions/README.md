*For both: read before proposing a decision, and when you need to know why the cluster is set up as it is.*

# Decisions

A decision record (ADR) states one choice, its alternatives, its evidence, the owner's approval and how to undo it. Desired configuration lives here: what each machine should run, once the owner accepts it.

## Register

| Record | Status | Review when |
|---|---|---|
| [0001 · Adopt this template](0001-adopt-this-template.md) | proposed | the way you track tasks changes |

## Rules

- Copy [the template](template.md) to `NNNN-short-title.md`, with the next number, and add a row above.
- Status is one of: proposed, accepted, superseded, rejected.
- **Accepted** needs the owner's own words, quoted with the UTC and where they were given.
- Review and approval are separate events. A reviewer recommends; only the owner accepts.
- Never rewrite an accepted record. Supersede it with a new one that links back, and set the old one's status to superseded.
- Keep failures, rejected options and no-change decisions. They save the next person from repeating them.
