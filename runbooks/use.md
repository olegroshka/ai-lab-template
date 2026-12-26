*For people using the cluster: read once it runs, and keep it open in the first week.*

# Using the cluster

## Where things are

- **The chat app** is on the gateway machine, at its address on your private overlay. Open it in a browser on any device you have added to the overlay. On a phone, use the browser's "Add to Home Screen".
- **The coding CLI** on each client is set up to use the gateway, with that client's own key.
- **The browser assistant**, if you chose one, is a side panel pointed at the gateway.

Your agents set each one up and tell you its address. Addresses and keys stay in `.local/` on each machine, never in Git.

## Picking a model entry

Each entry's name says where it runs and what it is.

- **Quick answers:** a small model.
- **Most work:** the default entry your agents set up.
- **Hard problems:** a larger model, or more thinking if the model offers it.
- **Long documents:** an entry with a larger context.

The coordinator keeps the list of entries, with what each is for, in a decision record.

## What to expect

- The first request after an idle period waits while the model loads.
- With an engine that swaps models, switching to another model on the same machine usually unloads the first and loads the new one.
- A long prompt takes time to read before the first word appears.
- If a machine is off, its entries fail with a clear error. Nothing falls back to another model or to a paid service.

## Your data

- Local models keep your content on your machines, as long as their apps send nothing elsewhere.
- Chat history lives on the gateway machine. Ask your agents for a backup with a tested restore before you keep real work there.
- Agents never open chat history, prompts or logs that may hold them. They test a restore by counts or hashes. Anything that needs to read content, such as diagnosing a wrong answer, is done by you or by an agent running on a local model.
- Keep private content out of web searches and out of the paid subscription, unless a decision allows it. That includes your coding agents' sessions: an agent in the cloud sends what it reads to its provider.

## The paid subscription

Use it for the hardest reasoning and coding. It usually runs your coordinator and node agents too, so keep private content out of their sessions. For work that must stay in the house, run a node agent on a local model through the gateway. Use the local models for private work you have measured them on, for example reading, drafting, OCR or small scripts.

## When something is wrong

1. Check that the machine is on and connected to the overlay.
2. Read the error message. It should name the machine and the entry.
3. Tell the coordinator, for example: "`<entry>` fails with `<error>` since `<time>`." It opens a task. Leave prompts and replies out of the message: the coordinator is usually a cloud agent.
4. Do not change a machine by hand while an agent holds a lease on it.

## Asking for a change

Tell the coordinator what you want. It becomes a task and a plan, and you approve the plan before anything changes.
