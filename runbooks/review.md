*For reviewers, any agent other than the author, and the coordinator: follow it for every branch before merging and every plan before approval.*

# Reviewing a change

1. **Identify yourself and the change.** Record your agent and node, the baseline commit, the UTC, and the branch and commit under review.
2. **Check the scope.** The change matches its task, its author is the task's owner, and a node agent touched only `inventory/nodes/<node>/` and plans for its own tasks.
   - Record: scope as expected, or each exception.
3. **Run the checks on that commit:** `git switch --detach <commit>`, then `python scripts/validate/check.py` and `python scripts/validate/private_scan.py`.
   - Record: the last line of each.
4. **Read the diff** for what the scan cannot see: names, client or project terms, raw logs, secrets in unusual forms, an edited committed record, a deleted failure.
   - Record: each finding.
5. **For a plan**, check:
   - every section from [how we work](../docs/how-we-work.md#a-plans-sections) is present and exact;
   - versions are pinned, downloads have a sha256, and each licence is checked;
   - isolation is real: its own folder, environment and port;
   - ceilings count the whole GPU, and the budget is stated;
   - checks are fixed and decide pass or fail;
   - stop conditions are listed;
   - rollback commands are exact and restore the recorded state;
   - no private data is used.
6. **For results**, check:
   - each claim has evidence;
   - failures and skips are kept;
   - each record states one state: proposed, approved, applied, observed or verified;
   - unknowns are written as unknown, and inferences are labelled;
   - units, UTC and commands are enough to repeat the work.
7. **Reproduce runtime results** only under a new approved plan and lease. Lightweight checks need no approval.
8. **Write the review** as `inventory/nodes/<your node>/<YYYYMMDDTHHMMZ>-review-<task-id>.md`: must fix, should fix, notes, and a verdict: merge, revise or reject. Say which model you run, and whether the author runs the same one. Commit it on your own branch, `<your node>/review-<task-id>`, from main, and push it; never push to the author's branch. The coordinator merges it with the change, and commits its own reviews on main.
9. **The coordinator merges** only on a merge verdict with passing checks. It records declined options and no-change decisions too.

## Periodic review

At a cadence the owner sets, an agent reviews the cluster read-only: observed against desired configuration, upstream releases and security notices for every pinned version, and open lessons. It proposes each change as a plan with its benefit, risk, cost and rollback. Nothing upgrades automatically. A no-change decision is recorded too.
