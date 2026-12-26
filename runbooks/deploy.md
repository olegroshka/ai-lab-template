*For node agents and the coordinator: follow it for every change to what a machine runs. Read [rollback](rollback.md) first.*

# Deploying a change to one machine

Steps 1 to 5 change nothing on the machine. At any step, a failed check means stop; if anything has changed, [roll back](rollback.md).

1. **Propose** (node agent). Write `iterations/000/plans/<task-id>.md` with the sections in [how we work](../docs/how-we-work.md#a-plans-sections), rollback included. Commit it on the task branch and push.
   - Record: the plan path and commit.
2. **Review** (another agent), per the [review runbook](review.md). The author fixes the plan until the review says merge.
   - Record: the review record's path.
3. **Approve** (owner, through the coordinator). The coordinator merges the plan, runs `python scripts/validate/check.py --hash <plan>`, and asks the owner, giving the path, the hash and the budget. The coordinator adds the owner's exact words to the machine's `plan_approvals`.
   - Record: the approval entry, committed and pushed.
4. **Check the release and protected work** (node agent, then coordinator). The machine's `release` must be present, and its `until`, if any, still ahead. The node agent checks that no protected job is running, by reading the completion signal at the path the owner names in `owner.md`, or by asking the owner, never from idle GPU use. From the recurring windows in `owner.md`, it works out in UTC when the next one opens. It writes `inventory/nodes/<node>/<YYYYMMDDTHHMMZ>-protected-work.md`, and the coordinator records `protected_work`, with `next_window` if there is one.
   - Record: the protected-work record.
5. **Lease** (coordinator). Grant one lease for this task, ending within the plan's time, before the release's `until` and before the next protected window. Set the task to `running` in the same commit. Run `check.py`, which warns about a lease that runs past either, then push.
   - Node agent: `git pull --ff-only`, then confirm the lease, its expiry and `0 problems` from `check.py`.
   - Record: the lease entry.
6. **Capture the before state** (node agent), read-only: versions, sha256 of the config files the plan touches, the services and ports the plan touches and the addresses they listen on, free memory and disk, and the result of a known-good health check. Do not list every process or port: the provider would see every app the owner runs.
   - Record: a dated before-state record.
7. **Apply** (node agent). Run the plan's commands exactly, in its own folder, environment and port. Watch the ceilings and the clock. If anything is needed that the plan does not say, stop. Leave time to verify and roll back before the lease expires: the node agent enforces this end, and nobody else will.
   - Record: each command, the UTC, and a summary of its output. Raw output goes to `.local/`.
8. **Verify** (node agent). Run the plan's checks. Typical checks: health, a chat reply and a streamed reply from the direct endpoint; a tool call and a structured reply where needed; the server listening on loopback only; requests without a key refused; no fallback when the model is unavailable; ceilings held.
   - Record: pass, fail or skip for each check, with the reason. Keep failures.
9. **Roll back** at once if a stop condition occurs or a required check fails, per the [rollback runbook](rollback.md).
10. **Record the result** (node agent). Write a dated record that links the plan and the before-state, gives every result and deviation, and states what it describes: applied, observed or verified. Commit and push on the task branch.
11. **End the lease** (node agent, then coordinator). The node agent confirms what runs on the machine now and writes `inventory/nodes/<node>/<YYYYMMDDTHHMMZ>-lease-end.md`. The coordinator checks that the work stopped before the lease, release and window ended, records `ended_at` and `end_evidence`, and sets the task to `review`. A late end is recorded as a failure, with the reason.
    - Record: the lease end.
12. **The owner decides** whether the change stays. If it does, a [decision record](../decisions/README.md) states the desired configuration, and the task becomes `accepted` with its evidence. If not, roll back, and record that decision too.
