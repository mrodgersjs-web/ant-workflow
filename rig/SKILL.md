---
name: ant-workflow-rig
description: "Coordinate multiple developers or AI agents asynchronously through a shared Git repository using stigmergic pheromone trails, over the hiccup711/ant-workflow skill. Use when asked to 'sniff the repo before starting', 'leave a pheromone note', 'record a business decision on the repo', 'flag a design conflict', or 'coordinate multi-agent work on this git repo'. Upstream is Chinese-language; this layer is the English RIG entry point."
---

# Ant Workflow (RIG layer over hiccup711/ant-workflow)

A stigmergic multi-agent and multi-human Git collaboration workflow with a
zero-dependency CLI and an Agent Skill. Before anyone starts work, they **sniff** the
repository's latest changes and open questions. Decisions and investigation findings get
recorded as **new** pheromones. A cross-person design conflict gets a traceable
discussion instead of a silent overwrite.

Upstream is Chinese-language (simplified) and MIT-licensed. This layer is the English RIG
entry point; the upstream skill remains the reference text.

- Fork: `https://github.com/mrodgersjs-web/ant-workflow` (fork of `hiccup711/ant-workflow`, MIT)
- Upstream pinned: `3e39433`
- Upstream skill: `SKILL.md` at the repo root
- Upstream ships a zero-dependency CLI

## What it is for

The Git repo **is** the coordination surface. No chat channel, no ticket queue, no
coordinator. Agents and humans sniff, write, and leave traces in the same repository,
so the work is legible to whoever picks it up next — including across sessions.

Three upstream verbs, in order:

| Verb | What it does |
|------|--------------|
| `sniff` | Read the repo's latest changes and open questions before starting work |
| `new` | Record an external business-position confirmation or a production investigation conclusion |
| (conflict) | Leave a traceable discussion for a cross-person code design conflict rather than overwriting silently |

The discipline is the **sniff first**. An agent that starts without sniffing may redo
someone's work or overwrite a decision it never saw.

## When to reach for it

- More than one agent or human touches the same Git repo, possibly at different times.
- A business decision or a production finding needs to live with the code, not in a
  chat log that expires.
- A design conflict needs a record that shows what each side thought, before anyone
  resolves it.

## When not to

- One agent, one session, no handoff. There is nothing to coordinate.
- The conflict is a plain merge conflict with an obvious resolution.
- The decision belongs in a decision log or a requirement register, not in a trail.

## RIG gates (binding)

- **Gate-D.** Writing to the repository is internal and needs no gate. **Pushing** the
  repository, opening an issue, or sending a note to a person is outward and stays
  `DRAFT_ONLY_AWAITING_MIKE` with `send_executed=false`. Source:
  `~/.aside/u/0/doctrine/outward-actions.md`.
- **Jev before done.** Run the hosted `rig-s1gate` check on the artifact before calling
  work finished. A classifier that cannot be reached means DEFERRED, never
  self-certified. Source: `~/.aside/u/0/doctrine/jev-and-verification.md`.
- **No secrets in the repo.** Pheromones and trails are committed files. Keychain names
  only; never print or store raw keys. Source:
  `~/.aside/u/0/doctrine/models-and-secrets.md`.
- **Proof-or-it-didn't-happen.** A done-claim is bound to the read-back of the actual
  trail, taken through a different path than the one that wrote it. Source:
  `~/.aside/u/0/AGENTS.md`, "Done is proven by output/path/read-back".

## RIG traps

- **Sniff before you write.** This is the upstream's core discipline and the reason the
  workflow exists. An agent that skips it works blind.
- **The Git repo is shared state.** A pheromone left in a repo reaches every human and
  every agent with access. That is the point, and it is also why a credential must
  never go in one.
- **Trails are not a decision log.** A trail records that a decision happened and where
  it was made. The decision itself belongs in the decision log, the ADR, or the
  requirement register.
- **Zero-dependency means the CLI runs anywhere.** Do not add a dependency to make the
  workflow nicer; upstream chose zero for a reason.
- **Upstream is Chinese-language.** This layer orients; the upstream skill is
  authoritative on the exact CLI shapes.

## Files

| Path | What it is |
|------|------------|
| `SKILL.md` | Upstream's skill, in Chinese. The authoritative text |
| `rig/SKILL.md` | This layer, in English |

## Terms

- **Sniff** — read the repo's latest changes and open questions before starting.
- **Pheromone** — a trail left in the shared repo.
- **Stigmergy** — coordination through the shared environment rather than messages.
- **Open question** — something the repo records as unresolved, and that a sniffer
  must not silently resolve.
- **Traceable discussion** — a recorded exchange for a design conflict, so the
  resolution shows what it was resolved against.

## Limits

- The upstream skill is Chinese-language. An English reader gets this layer's
  orientation plus the upstream skill; the upstream remains authoritative.
- Coordination is scoped to one Git repository. Coordination across repositories needs
  something else.
- The CLI is zero-dependency, which means it does not do everything. Do not assume it
  covers a case it does not name.
- The skill is a workflow discipline, not a scheduler. It does not run work on a
  timer.
- This layer documents and installs the skill. It does not host it; the fork is the
  source of truth for file contents.

## Sources

- `SKILL.md` — the upstream description: stigmergic multi-agent and multi-human Git
  collaboration workflow, sniff before work, `new` for business-position and
  production-finding records, traceable discussion for cross-person design conflicts,
  zero-dependency CLI and Agent Skill; license MIT
- `LICENSE` — MIT
- RIG gates | `~/.aside/u/0/doctrine/outward-actions.md`;
  `~/.aside/u/0/doctrine/jev-and-verification.md`;
  `~/.aside/u/0/doctrine/models-and-secrets.md`; `~/.aside/u/0/AGENTS.md`
- Fork provenance | <https://github.com/mrodgersjs-web/ant-workflow> at `3e39433`;
  upstream <https://github.com/hiccup711/ant-workflow> at `3e39433`; both MIT
