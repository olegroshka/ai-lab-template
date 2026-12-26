*For people: read first, before you copy this template.*

# ai-lab-template

A starting repository for running a private cluster of AI machines at home or in a small business, set up and run by AI coding agents under your control.

You copy it, clone it on each machine, and start an AI coding agent in each clone. The agents inventory your machines, propose a setup, and build it one approved step at a time. From then on, your copy is the cluster's source of truth: inventory, plans, decisions and records.

## What it is for

The cluster adds to a paid AI subscription. It does not replace one.

- **Paid frontier models** keep the hardest reasoning and coding.
- **Open-weight models on your own hardware** can take on some of the rest, privately, once you have measured them on your own tasks: for example reading, drafting, OCR, speech to text or small scripts.

The [reference pattern](docs/architecture.md) is simple. Each machine serves models on loopback, reachable only from the machine itself. One gateway joins them over a private overlay network, an encrypted network of your own devices. You use a chat app and a coding CLI through the gateway, plus optional tools such as speech to text. Nothing is meant to face the internet.

## Why this exists

The project's view: AI should help everyone create and learn. Open-weight models running on hardware that people own keep that ability in many hands, not a few. Home hardware has limits, and those limits are a reason to make open models more capable, not a reason to give up.

## What you need

- **Machines you own.** One works; two or three are better. For example: a desktop with one GPU, a small always-on box and a laptop.
- **Git and Python 3.9 or newer** on each machine.
- **A private repository** on GitHub or another Git host.
- **An AI coding agent** on each machine that reads `AGENTS.md`: Claude Code, Codex, OpenCode or another. [CLAUDE.md](CLAUDE.md) points Claude Code to the same contract. Check your provider's terms: many let one subscription run agents on several machines, sharing its usage limit.
- **An hour or more** to start, then short answers when the agents ask for a release or an approval.

## Quick start

1. **Copy** this template into a private repository of your own ("Use this template" on GitHub).
2. **Clone** it on every machine, enable the hook and run the check, as [START-HERE.md](START-HERE.md) shows.
3. **Write `owner.md`**: your machines, goals, budget, the paid AI you use and what must stay private. The skeleton is in START-HERE.md.
4. **Start your agent** on the coordinator machine and paste the coordinator prompt.
5. **Start an agent on each other machine** and paste the node prompt. Then answer releases and plan approvals as they come.

## How you stay in control

- **Every machine starts held.** Agents only read and document until you release it.
- **Plans first.** Each change to a machine is a written plan with its checks, limits and rollback. You approve the exact plan, by its hash.
- **One agent per machine at a time**, under a lease from the coordinator: a time-limited, recorded permission for one task.
- **Agents are told where to look.** They work only in the clone, the collector's facts and the folders an approved plan names, and never open your personal folders. Nothing enforces this but the agent. Each is usually a cloud service, so its provider sees what it reads.
- **No exposure and no fallback.** The contract forbids listening on the internet and silently switching to a paid or public service; acceptance checks A08 and A09 test both.
- **Records stay.** The contract keeps failed runs and forbids rewriting pushed history.

The contract the agents follow is [AGENTS.md](AGENTS.md). The routine is in [how we work](docs/how-we-work.md).

## What is in the repository

| Path | What |
|---|---|
| [AGENTS.md](AGENTS.md), [START-HERE.md](START-HERE.md) | the agents' contract; your first hour and the two prompts |
| [docs/](docs/architecture.md) | architecture, how we work, security, models, lessons |
| [runbooks/](runbooks/use.md) | onboarding, deployment, rollback, review, everyday use |
| [decisions/](decisions/README.md) | decision records, starting with adopting this template |
| [inventory/](inventory/README.md) | one folder per machine, written by its agent |
| [iterations/000/](iterations/000/plan.md) | the first iteration: plan, task ledger, release gates |
| [scripts/](scripts/validate/check.py), [tests/](tests/test_check.py), [CI](.github/workflows/check.yml) | the inventory collector, the validator, the privacy scan, their tests, and CI that runs them |

## Private terms

The privacy scan runs before every push. It catches home paths, IP and MAC addresses, e-mail addresses, tokens, keys, and host names under `.local`, `.lan`, `.internal`, `.localdomain`, `.home.arpa` and `ts.net`. It cannot know bare machine names or your own names, so list them in `.local/private-terms.txt`. Git ignores that folder: create the file in every clone by hand.

```text
# .local/private-terms.txt: one term per line, matched case-insensitively as a whole word.
# Lines starting with # are comments. Start a line with re: for a regular expression.
<your family name>
<your company name>
<a client's name>
re:<project-code>-[0-9]+
```

Run `python scripts/validate/private_scan.py` to scan the whole tree yourself.

## FAQ

**Which agent should I use?** Any agent that reads `AGENTS.md` and can run shell commands in the clone.

**Which models should I run?** It depends on your GPUs and tasks. [docs/models.md](docs/models.md) shows how to shortlist and compare them; it recommends no specific models.

**How fast will it be?** Measure it, as the [deployment runbook](runbooks/deploy.md) shows. This template makes no speed or quality claims.

**Is my data safe?** The cluster's own inference stays on your machines. Your coding agents' sessions do not: each agent is usually a cloud service, so whatever it reads goes to its provider, including the repository, command output and any file it opens. That includes your user and host names, paths and local addresses. The contract keeps agents out of your personal folders, but nothing enforces it. For work that must not leave the house, run a node agent on a local open model through the cluster once one is served. Read [security](docs/security.md#where-agent-sessions-go), and keep personal content out of the clone.

**What if an agent breaks something?** Every planned change must carry a [rollback](runbooks/rollback.md), checked in review. A rollback can still fail, and a mistake outside a plan may not be reversible, so keep your own backups of anything you value.

**Can I make my copy public?** Keep it private. It holds your inventory and plans, and the scan only catches patterns.

## Licence

[MIT](LICENSE). Models, engines and apps you install have their own licences: check each before use.
