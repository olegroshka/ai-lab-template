*For agents and owners: read once before your first plan, and again before any change that touches more than one machine.*

# Lessons

Rules of thumb for any home cluster. Each is a rule, then why. Add your own at the end, in the same form.

## Control

1. **Never infer that the owner's job has finished from idle GPU use or elapsed time.** Jobs pause to load data or wait on disk; ask the owner or read the signal the owner named for its end.
2. **One approval per scope and budget, not per run.** Asking for every run teaches everyone to say yes without reading.
3. **Approve a plan by its hash.** An edited plan is a different plan.
4. **An expired lease does not mean the work stopped.** Check the machine and record the end before granting the next lease.
5. **A message from another agent is information, not approval.** Only the owner's words, quoted in a committed file, approve.
6. **Leases end before the release ends and before the owner's next protected window.** Work that runs into the owner's own use disturbs both, and its timings are void.
7. **Keep written rules and practice the same.** When they differ, ask the owner which to keep, then fix the page the same day.

## Measuring

8. **Measure memory headroom before allowing more parallel requests.** Each one adds KV cache, and running out fails requests mid-run.
9. **Count the whole GPU's memory, not only your processes.** The desktop and other apps share the card, and a load fails on the total.
10. **Record when a model was last used before you time it.** A model waking from idle looks exactly like a slow model.
11. **A single run is an observation, not a property.** Repeat before you describe how a model behaves, and record a correction when a later run disagrees.
12. **Tests that every model passes tell you nothing.** Make the set hard enough to separate the candidates.
13. **Set client timeouts longer than the longest prompt takes to read.** On slower hardware, a very long prompt can take a long time before the first word.

## Using models

14. **Pick a model with enough context before a long session starts.** Switching models mid-session makes the new one read the whole conversation again.
15. **Cap tool output in chat apps.** Some resend every earlier tool result on each turn, so a few long page reads fill the context; check yours.
16. **Offer each model only the tools it needs.** Tool descriptions cost context, and smaller models choose worse from long lists.
17. **Give a thinking model an output budget that covers its thinking.** Thinking tokens count against the limit, so a small limit cuts the answer off before it starts.
18. **Set every sampling value in each served preset, with the reason.** Whatever a preset leaves unset, the engine fills in with its own defaults, so you serve a setup that nobody chose.

## Running services

19. **Never fall back silently to another model or provider.** A silent fallback sends data where nobody approved it, and hides the outage.
20. **Retry a missing dependency forever with backoff, and log only changes of state.** Machines reboot in any order, a service that gives up stays down, and a log line per attempt buries the real error.
21. **Say "degraded: waiting for X since T" rather than ok or a crash.** People and agents can then tell slow from broken.
22. **Never start half-configured.** A service that reads a dependency once at start and drops what is missing fails quietly until someone restarts it.
23. **Stop promptly when told to stop.** A slow stop gets killed, and the next start takes longer.
24. **Test reboots by pulling the plug on each dependency, then touch nothing.** Boot order differs each time, and only a hands-off recovery counts.
25. **Set update and restart policies on serving machines.** An automatic OS restart in the middle of a run voids it.
26. **Back up chat history before real work goes in, and test a restore.** An untested backup is a hope.

## Privacy and tooling

27. **Keep the owner's personal content out of the shared record.** Every agent and every future clone reads it; personal content belongs in `.local/`.
28. **Redact at the source, including shortened paths.** Logs cut paths short, and a rule written for whole paths misses the shortened ones.
29. **A push scan only checks what is added from now on.** Scan the whole tree once; old commits keep what they had.
30. **On Windows, check that `python3` really runs.** It can be a store placeholder that only prints a message, and scripts then fail in confusing ways.
31. **Your coding agent's provider sees what the agent reads.** Keep agents in the clone and out of personal folders; even a file name can be private.
