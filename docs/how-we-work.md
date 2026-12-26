*For agents, and owners who want the detail: read once before your first task, and again when a step is unclear. [AGENTS.md](../AGENTS.md) wins where this page differs.*

# How we work

## Roles, with examples

- **The owner** decides. Examples: "Release `example-node` for T0-05-example-node until 18:00." "Approve `iterations/000/plans/T0-05-example-node.md`, sha256 `3f9a1c0b7d2e`." "Keep what we have."
- **The coordinator** assigns and records. It edits [tasks.json](../iterations/000/tasks.json) and [release-gates.json](../iterations/000/release-gates.json), and it alone merges into main. Other agents send it branches.
- **A node agent** works only on its own machine and writes only to `inventory/nodes/<node>/` and to plans for its own tasks.
- **A reviewer** is any agent other than the author, following the [review runbook](../runbooks/review.md). When every agent runs the same model, reviews are a weaker form of independence; the owner's own reading matters more.

## Task status

Only the coordinator edits [tasks.json](../iterations/000/tasks.json). Node agents ask for changes in their reports.

| Status | Means |
|---|---|
| proposed | written down, not yet ready to start |
| ready | its dependencies are done; nobody assigned yet |
| assigned | its owner may start; read-only work (gate `none`) happens here |
| running | work under way; for gates `release`, `plan` and `lease`, only with each gate in place |
| blocked | waiting; `blockers` says on what |
| review | results are in, waiting for review and the owner |
| accepted | the owner accepted the result; `evidence` lists the records |
| dropped | the owner decided it will not be done; it no longer blocks the tasks after it |

## How a change flows

Every change to what a machine runs takes the same steps, whether it is a new engine, a new model, a new setting or a test that loads the GPU.

1. **Propose.** The node agent writes a plan, `iterations/000/plans/<task-id>.md`, using the sections below. It changes nothing yet.
2. **Review.** Another agent reviews the plan and records the review on its own branch, `<reviewer node>/review-<task-id>`, or on main if the reviewer is the coordinator, per the [review runbook](../runbooks/review.md).
3. **Approve.** The coordinator shows the owner the plan and its hash: `python scripts/validate/check.py --hash <plan>`. The owner answers in their own words.
4. **Record.** The coordinator adds the approval to the machine's row in the gate record, then grants a lease. Both are committed and pushed before the work starts.
5. **Apply.** The node agent pulls, checks that the lease is live, and follows the plan exactly, per the [deployment runbook](../runbooks/deploy.md).
6. **Verify and record.** The node agent runs the plan's checks and writes a dated record with the results, failures included.
7. **Release the lease.** The node agent confirms the machine's state, and the coordinator records the lease's end.
8. **Decide.** The owner decides whether the change stays. Only then does it become desired configuration, recorded in a [decision](../decisions/README.md).

Rollback is part of every step. Any stop condition means [rollback](../runbooks/rollback.md), then a record.

## A plan's sections

A plan is short and exact. Leave a value open for the owner rather than guessing it.

1. **Task, machine and author**, with the baseline commit.
2. **Change:** the exact commands, versions, download URLs and their sha256, licences, and where files go.
3. **Isolation:** its own folder, environment and port; what it must not touch.
4. **Ceilings:** GPU memory (counting the whole card), RAM, disk, time, and the GPU time budget.
5. **Checks** that decide pass or fail, fixed before the run.
6. **Stop conditions**, such as running out of memory, exposure beyond loopback or the overlay, a protected job starting, or the time running out: the lease's expiry, the release's end or the next protected window, whichever is first.
7. **Rollback:** the exact commands, the state to restore and how to confirm it.
8. **Data:** synthetic or public only, unless the owner says otherwise in writing.

An approved plan is never edited. A revision is a new file, `<task-id>-r2.md` and so on, approved again.

## Gate records, with examples

The owner's words are quoted exactly, with when and where. The coordinator turns a stated end into `until`, in UTC (here the owner's time zone is UTC):

```json
"release": {"at": "2030-01-01T17:02:00Z", "quote": "Release example-node for T0-05-example-node until 18:00.",
            "source": "owner, coordinator session", "until": "2030-01-01T18:00:00Z"}
```

The node agent's protected-work check gives the state of any protected job now and, if the owner has a recurring window on the machine, when the next one opens:

```json
"protected_work": {"at": "2030-01-01T17:05:00Z", "state": "none", "checked_by": "example-node",
                   "evidence": "inventory/nodes/example-node/20300101T1705Z-protected-work.md",
                   "next_window": "2030-01-01T19:00:00Z"}
```

A lease names one task, one holder and an expiry. It ends only when its holder records the end:

```json
"leases": [{"task": "T0-05-example-node", "holder": "example-node", "granted_at": "2030-01-01T17:10:00Z",
            "expires_at": "2030-01-01T18:00:00Z", "granted_by": "coordinator", "ended_at": "2030-01-01T17:48:00Z",
            "end_evidence": "inventory/nodes/example-node/20300101T1748Z-lease-end.md"}]
```

`check.py` rejects a lease without an approved plan, two leases that overlap on one machine, a new lease while an old one has no end record, and work running after the release's end or into the next protected window. It warns when a lease would run past either. The node agent enforces the end on the machine; the coordinator checks it when recording the lease's end.

## Records

- **Dated records** go to `inventory/nodes/<node>/<YYYYMMDDTHHMMZ>-<topic>.md`. They are never edited after commit. The collector's own records are `<YYYYMMDDTHHMMSSZ>-inventory.json` and `.md`.
- **Each record starts** with one line in italics saying who it is for and what it is, for example `*For agents and the owner: onboarding notes of <node>, <UTC>.*` Then come the node, the task, the baseline commit, the UTC start and end, the state it describes (proposed, approved, applied, observed or verified), and the exact commands.
- **The coordinator** has no records folder of its own. Its baseline commit and UTC go in its commit messages and session report; its reviews go in its machine's folder, like any reviewer's.
- **Living pages** describe only the present: README, START-HERE, the docs, the runbooks, `owner.md` and each machine's `models.json`. Rewrite them when they stop being true; Git keeps their history.
- **Corrections** go in a new record that links to the one it corrects.
- **Long or raw output** stays in `.local/`, out of Git; a cloud agent's provider has already seen it. Commit a redacted summary and its sha256.

## Commits

```sh
python scripts/validate/check.py              # schemas, ledger, gates, plans, records and links
python scripts/validate/private_scan.py       # the whole tree, as a stranger would see it
git add <files>
git commit -m "<task-id>: <what changed>"
git push origin <node>/<task-id>              # node agents; the coordinator pushes main
```

- If the clone has a `.venv` folder, run these with its Python, `.venv/bin/python` (on Windows, `.venv\Scripts\python`).
- Enable the hook once per clone: `git config core.hooksPath .githooks`. It scans what you push and runs check.py.
- On GitHub, [the workflow](../.github/workflows/check.yml) runs check.py, the tests and the scan on every push and pull request. On a private repository it uses your account's Actions minutes; turn Actions off in the repository's settings if you prefer.
- When you change a script, also run the tests: `python -B -m unittest discover -s tests`. They work in temporary folders and mock the collector's probes, so they touch neither the machine nor the clone; `-B` leaves no `__pycache__` behind.
- Never force-push. Never rewrite pushed history.
- If a shared JSON file conflicts in a rebase, take the upstream version and re-apply only your own change.

## Coordination between agents

- **Git carries the work; the owner carries the urgency.** Agents on different machines cannot message each other directly, so every handoff is a file in Git.
- **A node reports** by pushing its branch with a dated report record, and telling the owner in its session.
- **The coordinator collects** with `git fetch --prune` and `git branch -r`, reviews each branch, and merges what passes.
- **Assignments** are the ledger's status and owner fields. If an assignment is unclear, the agent asks instead of guessing.
- **A relayed message** ("the owner said you may start") is information. It counts once the owner's words are quoted in a committed file.
- **Conflicting claims** to one machine stop both agents. The coordinator checks the machine's real state with its node agent before anyone continues.
- **When the coordinator changes**, the old one records its open leases and the new one's identity first.
