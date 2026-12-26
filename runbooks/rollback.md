*For node agents: follow it at once when a stop condition occurs, a required check fails or the owner says stop. Read it before every deployment.*

# Rolling back a change

Every plan names its rollback commands, and step 6 of the [deployment runbook](deploy.md) records the state to return to. A rollback that would need ending an unrelated process makes the plan invalid.

## When

Roll back on any of these:
- a stop condition in the plan;
- a failed required check;
- a listener beyond loopback or the overlay, or outbound traffic the plan does not allow;
- memory, heat or power past a ceiling, or out-of-memory errors;
- corrupt output, or a route to the wrong model;
- the owner's protected work starting;
- the lease about to expire;
- the owner saying stop;
- doubt about what state the machine is in.

## Steps

1. **Stop the change, not the machine.** Stop only what the plan started, by its recorded service name or process id. Never end unrelated processes.
   - Record: the UTC and what was stopped.
2. **Close the route.** Remove the trial's gateway alias, and revoke any key made for it.
   - Record: what was removed.
3. **Restore** the recorded configuration, environment and versions. Compare each file's sha256 with the before-state.
   - Record: before and after hashes.
4. **Check the old state works** with the known-good health check from the before-state.
   - Record: the result.
5. **Check the trial is gone:** its port closed, its process absent, its alias gone.
   - Record: how you checked.
6. **Check the owner's protected work** is unaffected, with the owner if needed.
   - Record: the answer.
7. **Keep the evidence.** Write a dated record with a redacted summary of the failure. Keep raw logs in `.local/` and put their sha256 in the record. Never delete failed results.
8. **If the state is still unclear,** do not end the lease. Tell the coordinator and the owner, and wait.
9. **End the lease** as in step 11 of the [deployment runbook](deploy.md), and report. The coordinator confirms the rollback is closed before granting any new lease on the machine.

## When the gateway fails

Clients get a clear error, and nothing falls back. Diagnose each machine with its direct loopback health check, run on that machine. Do not open ports or bypass the overlay to work around it.
