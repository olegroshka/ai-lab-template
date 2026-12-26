*For agents: read before writing anything about a machine. For the owner: this is where each machine's facts live.*

# Inventory

One folder per machine, `inventory/nodes/<node>/`, written only by that machine's agent. The folder name is the node id in the [release gates](../iterations/000/release-gates.json); [check.py](../scripts/validate/check.py) rejects any other.

## What goes in a machine's folder

| File | Written by | Kind |
|---|---|---|
| `<YYYYMMDDTHHMMSSZ>-inventory.json` and `.md` | [collect.py](../scripts/inventory/collect.py) | dated record, never edited |
| `<YYYYMMDDTHHMMZ>-<topic>.md` | the node agent: onboarding notes, before-states, results, protected-work checks, lease ends, reviews | dated record, never edited |
| `models.json` | the node agent | living list of model files on the machine, with licences |

The JSON shapes are in [schema.json](schema.json). `check.py` validates every JSON file here.

## The collector

```sh
python scripts/inventory/collect.py --node <node> --out inventory/nodes/<node> --baseline <commit>
```

- It reads the OS, CPU, RAM, GPUs and their memory, the GPU driver, disks, and the engines and tools it finds on PATH.
- It is read-only, needs no admin rights, uses no network, and runs no engine.
- It redacts user names, the host name, home paths, serial numbers, UUIDs, MAC addresses and IP addresses, and counts what it redacted.
- It never overwrites a record. Run it again after a hardware change; the new record supersedes the old one.

## Rules

- Write unknowns as unknown. Never fill a gap from memory or a vendor's page.
- Give each measured fact its source: the command, file or record it came from.
- Keep raw output in `.local/`; commit a redacted summary.
- Record the licence of every model file, per the [models guide](../docs/models.md#licences).
