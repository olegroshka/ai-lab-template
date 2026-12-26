*For both: read before T0-06 (the network), before giving any agent broad permissions, and after any incident.*

# Security for a home cluster

## What we protect, and from what

| Risk | Example | Main control |
|---|---|---|
| An agent's own mistake | a broad delete, or a change on the wrong machine | held machines, plans, leases, rollback, review |
| Agent sessions in the cloud | an agent opens a personal folder or prints a key, and its provider receives it | agents told to stay in the clone; keys written to files unseen; local-model agents for work that must stay home |
| Instructions hidden in content | a web page or document telling the agent to run a command | content is data; ask before commands when reading untrusted content |
| Exposed services | a model server with no password listening on all interfaces | loopback binds, overlay-only gateway, firewall |
| Leaks through Git | a home path, address or key in a commit | `.local/`, redaction, the pre-push scan |
| Leaks through tools | private text sent to a web search or an outside API | no private data in searches or URLs, logged egress |
| Unpinned downloads | a changed binary or model file, or a model file that runs code when loaded | pinned versions and sha256, safe formats |
| Surprise spending | a client falling back to a paid API | no fallback, an owner-approved budget |
| Lost history | chat history on one disk | backups with a tested restore |

## Network

- **Bind model servers to `127.0.0.1`.** Never to `0.0.0.0`. Many model servers have no password, so the bind address is the control.
- **Let only the gateway face your devices**, over the private overlay. Use the overlay's access rules so that only the gateway machine can reach each serving machine.
- **Expose nothing to the internet**: no router port forwarding, no public tunnels, no public sharing features.
- **Give each client its own key**, so one device can be revoked alone. Remove a lost device from the overlay too.
- **Watch device key expiry** on the overlay. An expired key silently drops a machine.
- **Log outbound requests** from tools that reach the internet, such as web search, and refuse direct downloads from agent shells where you can.
- **Turn off** telemetry, update checks, automatic model downloads and cloud features in every app, where the app allows it.

## Where agent sessions go

The cluster's own inference stays on your machines. The agents' sessions do not. Most coding agents run their model in the provider's cloud, so whatever an agent sees goes to that provider: the clone, every file it lists or opens, and the raw output of every command it runs. "Kept out of Git" is not "private": the provider also sees your OS user name and home path in the clone's path, the Git identity, the host name in the shell prompt, local addresses, and anything an agent prints, keys included. Even file names can be private.

- **Agents are told to work only in the clone**, the collector's facts and the folders an approved plan names, and never to open your personal folders or read `.local/`. Nothing enforces this but the agent.
- **Describe the folders they must never open** by kind in owner.md, such as "my documents" or "photos". For exact paths, use your agent's own deny rules, which the agent never needs to read back.
- **A search for model files** stays inside each engine's named model and cache folders.
- **Agents never open chat history**, prompts or logs that may hold them. A restore is tested by counts or hashes.
- **If you care about the identifiers,** run the agents under a neutral OS account, with the clone in a neutral path.
- **For work that must not leave the house,** run a node agent on a local open model through the cluster once one is served, and check that its client sends nothing elsewhere.
- **The agents' provider is an outside service.** It receives cluster records and local identifiers, never the private class. [ADR 0001](../decisions/0001-adopt-this-template.md) records that choice.

## Keys and credentials

- Keep keys in `.local/keys/` with owner-only permissions, or in the operating system's credential store. Never in Git, chat or a record.
- **A key that passes through a cloud agent's session reaches its provider.** Create keys yourself, or have the agent run a command that writes the key straight to a file without printing it. Agents refer to key files, never key values. Rotate any key that appeared in a session.
- Use one Git credential per machine, so you can revoke one.
- Pass keys to programs through environment variables or key files, never on the command line, where other users and logs can see them.
- After a suspected leak: revoke the key, issue a new one, then check the logs.

## Data classes

| Class | Examples | Where it may go |
|---|---|---|
| Public | documentation, public papers, these templates | anywhere |
| Cluster records | inventory, plans, redacted results | this private repository, and the agents' provider |
| Local identifiers | user and host names, home paths, local addresses, serial numbers, raw command output | never in Git; a cloud agent's provider sees them as it works |
| Private | your documents, prompts, chat history, client data | your machines only, and local models only; never a cloud agent's session |
| Secret | keys, tokens, passwords | `.local/keys/` or the credential store only; never printed in a cloud agent's session |

A paid or public endpoint may receive a class only after a decision record names the class, the provider, retention, the budget, and what happens when the budget runs out.

## What never goes in Git

- keys, tokens, passwords and private keys;
- real IP addresses, MAC addresses, serial numbers and host names, and your overlay's domain;
- user names and home paths, including shortened ones;
- prompts, model replies about your content, datasets, chat history and raw logs;
- model weights and other large binaries;
- anything a client or family member has not agreed to share.

## Agent permissions

- **Choose a permission mode per agent** and write it in `owner.md`. Permissive modes are convenient, and rely entirely on the agent following [AGENTS.md](../AGENTS.md).
- **Ask before** force pushes and other force operations, recursive deletes, ending processes and writes outside the repository, even in a permissive mode, where the agent allows such rules.
- **Read untrusted content in ask mode**, because a web page can carry instructions meant for the agent.
- **Never give an agent an unrestricted remote shell** on another machine. Each machine has its own agent.

## Models and software

- Download from the maker's own repository. Record the URL, revision and sha256 in the machine's `models.json`.
- Prefer formats designed not to run code when loaded, such as [GGUF](https://github.com/ggml-org/ggml/blob/master/docs/gguf.md) and [safetensors](https://huggingface.co/docs/safetensors). They are safer than pickle-based files, which you should treat as programs, but not risk-free: loaders have had bugs, and GGUF files carry chat templates that the engine runs. Pin and update the engine that parses them.
- Pin every version in the plan. No automatic upgrades.

## The privacy scan

`scripts/validate/private_scan.py` runs from the pre-push hook. It finds common patterns and the terms in `.local/private-terms.txt`. It cannot find everything: a person's name or a client's project looks like any other word until you list it. It checks only what you push from now on, so scan the whole tree once with `python scripts/validate/private_scan.py`. Mark a made-up example value on purpose with `private-scan: ok` on its line.

## Incidents

1. Stop the affected route or service, and revoke the affected key.
2. Preserve redacted evidence in a dated record and the raw logs in `.local/`.
3. Follow the [rollback runbook](../runbooks/rollback.md).
4. Tell the owner, and write a decision if a rule changes.

If private data reached a pushed commit, rotate any secret in it first. Rewriting history needs the owner's decision, and copies may already exist.
