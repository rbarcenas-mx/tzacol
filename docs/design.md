# Tzacol design

**Status:** approved for stage 1. **Date:** 2026-12-26.

This document says what Tzacol is, how it is built and what stage 1 delivers. It is written so that someone can build stage 1 from it.

## Why

Setting up a development environment with containers, databases and AI agents takes days, and every team solves it again. The agents make it harder: someone has to decide what they may touch, who reviews their work, and how to know that the result does what was asked.

Tzacol turns those decisions into one file. A person answers a few questions, the file is written, and the environment is built from it.

It is for a developer or a small team that already uses Docker and wants a repeatable environment where people and agents work under rules they chose.

## Goals

- From an empty folder or an existing repository to a working container with one short wizard.
- The same behavior on Windows, macOS (Intel and Apple silicon), Linux and WSL2.
- Languages, databases, tools, agents and working methods are all optional and can be combined.
- Adding a language or a database means adding a folder, with no change to the generator.
- Everything generated is readable, and a person can stop using Tzacol and keep the environment.

## Non-goals

- Production images or deployment.
- A security boundary equal to a virtual machine. See [Security](#security).
- Replacing the editor, the agents or the Dev Containers specification.

## What would make it a failure

- The wizard asks so much that people leave before the end.
- The rules are only written down, and agents ignore them.
- It works on one operating system and "should work" on the others.

## How it works

```
 your computer                                      Docker
 ┌───────────────────────────┐
 │ tzacol.sh  or  tzacol.ps1 │── runs ──▶ generator container (Python)
 │ passes: project folder,   │              reads  tzacol.json, catalog/
 │ system, ports in use      │◀─ writes ──  .devcontainer/, rules, method files
 │                           │
 │ docker compose up         │───────────▶ app container + databases
 └───────────────────────────┘                  ▲
        editor or terminal ─────────────────────┘
```

The launcher is the only part that differs by operating system, so it stays small. The generator sees the project folder and nothing else. It does not get the Docker socket: the launcher starts the containers.

| Command | What it does |
|---|---|
| `tzacol init` | Detects the stack, asks, shows the result, writes `tzacol.json` |
| `tzacol check` | Validates the file and says what would be generated, without writing |
| `tzacol up` | Generates what is missing, builds and starts the environment |
| `tzacol upgrade` | Moves a project to the installed Tzacol version |

`check` also lists the domains the build needs, for people behind a filtered network. A company certificate is optional: `--ca <file>`.

## The wizard

**Quick path**, five questions: languages, databases, AI available, method, and project type. The type sets the rest:

| Type | TDD | Structure | Domain | Independent QA |
|---|---|---|---|---|
| `prototype` | `off` | `simple` | none | no |
| `product` | `guided` | `simple` | none | `protected` |
| `complex-domain` | `strict` | `hexagonal` | DDD | `isolated` |

**Advanced path**, `init --advanced`: every option, one at a time.

Both end by showing the whole result, and any value can be changed before the file is written. In a repository that already has code, the wizard proposes what it detected and sets the structure to `existing`. Messages come in English and Spanish.

## The manifest

`tzacol.json` lives at the root of the repository and is versioned. `schema/tzacol.schema.json` gives completion and errors in the editor.

| Key | Values |
|---|---|
| `name` | Name of the project, used for its containers |
| `project` | `prototype`, `product`, `complex-domain` |
| `languages` | Name and version, for example `{ "python": "3.14" }` |
| `databases` | Any number, or none. Relational and non-relational |
| `tools` | Extra pieces from the catalog |
| `method` | `sdd`, `idd`, `none` |
| `tdd` | `strict`, `guided`, `off` |
| `architecture.structure` | `simple`, `layered`, `hexagonal`, `clean`, `existing` |
| `architecture.domain` | `none`, `tactical-ddd`, `ddd` |
| `architecture.principles` | `kiss`, `yagni`, `solid`, `cqrs`, `twelve-factor` |
| `ports` | What the project serves, by name: `{ "web": 5173 }` |
| `team` | Mode, and engine, model and effort per role |
| `sandbox` | Planned: domains, and commands that run outside it |

Rules:

- An unknown key, a wrong type or a missing piece stops with a message that names the key and the valid values.
- Secrets are not accepted. A value that looks like an API key is refused.
- Which accounts a person has, and any model they prefer within what the project allows, go in a personal file outside the repository.
- An option whose stage is not finished yet is accepted, and `check` says plainly that it has no effect.

## The catalog

Each piece is a folder with a `module.json`:

```json
{
  "name": "postgresql",
  "kind": "database",
  "versions": ["18", "17"],
  "default": "18",
  "platforms": ["linux/amd64", "linux/arm64"],
  "port": 5432,
  "env": { "DATABASE_URL": "postgresql://app:app@postgresql:5432/app" },
  "domains": ["registry-1.docker.io"]
}
```

Next to it go only the parts it needs: `Dockerfile.part`, `service.yml`, `init.sh`, `backup.sh`. A piece can require others (`"requires": ["node"]`).

Every piece must work on amd64 and arm64, or declare that it doesn't; `check` then stops before a build that would fail. Downloads are pinned to a version and verified by checksum.

## What a project gets

```
your-project/
├── tzacol.json
├── AGENTS.md  CLAUDE.md        rules for the agents
├── .devcontainer/              Dockerfile, compose, permissions, tz-* utilities
├── intent/ or specs/           according to the method
└── .github/workflows/          checks, if you ask for them
your-project-bridge/            in/, out/ and backup/, outside Git
```

These files are versioned, so a teammate who clones the repository can open it without installing Tzacol. Values that belong to one computer, such as ports and Git identity, go in files that Git ignores.

Files that already exist are never replaced: the wizard keeps them and says which ones differ. `upgrade` detects generated files edited by hand, shows the difference and stops until the person decides.

## The bridge

Often there are two agents: one inside the container, with the code, and one on the computer, with the browser, the documents and the other projects. The bridge is how they work together without a person copying text from one to the other.

It is a folder next to the repository, outside Git, that both sides can see:

```
 your computer                                 container
 my-app/          the repository               /workspace        the repository
 my-app-bridge/
 ├── in/      computer writes ───────────────▶ /state/in         reads, cannot write
 ├── out/     computer reads  ◀─────────────── /state/out        writes
 └── backup/  ◀──────────────────────────────▶ /backup           its own copies
                                               /tmp              its own work in progress
```

`/state` is only for communication. `in` and `out` are always named from the container's side. `in` is mounted read-only, so the rule does not depend on an agent following it. Secrets never go in the bridge.

**A message is a folder,** so it can carry files:

```
in/0007-apply-readme/
├── message.md        from, to, what is asked, how to know it is done
└── readme.patch
out/0007-apply-readme/
└── message.md        done or not, what was run, what is still open
```

- The answer has the same number, on the other side. A message without an answer is pending.
- A message is written under a temporary name and renamed when it is complete, so nobody reads half of it. Once sent, it is not edited.
- The container records a checksum of each message the first time it sees it, and says so if the message changes afterwards.

**A message is a request, not a permission.** What needs a person's approval still needs it when another agent asks: pushing to the main branch, deleting, installing, using credentials. After five answers in the same conversation without a person, both sides stop and report.

| Inside the container | On the computer | What it does |
|---|---|---|
| `tz-bridge list` | `tzacol bridge list` | Pending messages, both ways |
| `tz-bridge send` | `tzacol bridge send` | New message, with files |
| `tz-bridge reply 7` | `tzacol bridge reply 7` | Answers message 7 |
| `tz-bridge status` | | Writes `out/STATUS.md`: branch, last commit, pending changes |

By default the bridge sits next to the repository. A personal setting can place it somewhere else. This matters in WSL2: some desktop agents cannot open folders inside WSL, so the bridge can live on the Windows side while the code stays in Linux.

### Folders inside the container

| Path | Variable | For | On the computer | Survives a rebuild |
|---|---|---|---|---|
| `/workspace` | | The code | The repository | Yes |
| `/state/in` | `TZ_IN_DIR` | What the computer sends. Read-only | `my-app-bridge/in` | Yes |
| `/state/out` | `TZ_OUT_DIR` | What the container answers, and `STATUS.md` | `my-app-bridge/out` | Yes |
| `/backup` | `TZ_BACKUP_DIR` | Copies the container keeps for itself | `my-app-bridge/backup` | Yes |
| `/tmp` | | Work in progress | no | No |

Rules name the variable, not the path. `tz-paths` prints this table inside the container.

Code, tests and CI never depend on `/state` or `/backup`. What the team needs to keep ends up in the repository.

## Ports

A container has a network of its own, so its `localhost` is not the one of the computer. The project declares the ports it serves, and `tzacol up` opens them on this computer, with the editor open or closed.

- Opening one to the network is a choice of one computer and one moment, `up --lan NAME`, so it is never in `tzacol.json`. With several ports, the person says which. Databases are never opened.
- `tz-ports`, a small forwarder inside the container, saves the project from listening on every address. The price is that the project sees every visit as local.

Details: [ports.md](ports.md).

## Teams of agents

| Mode | Coordinator | Implementer | Adversary |
|---|---|---|---|
| `solo` | One model does the work | | no |
| `team` | Plans and assigns | Builds and writes unit tests | no |
| `team-review` | Plans and assigns | Builds and writes unit tests | From another vendor |

- The coordinator is the session a person talks to. The implementer is a subagent of it, so both use the same engine.
- With a single vendor, the adversary runs as a separate process without the author's context, and the wizard warns that this review is weaker.
- Roles, models and permissions are copied into the image when it is built, in folders that belong to root. An agent can edit them in the repository, but nothing changes until a person rebuilds, and Git shows the difference.
- The adversary is never a subagent, because a subagent inherits the assumptions of whoever starts it. `tz-adversary` starts another process and writes its instructions: the caller gives the scope and never what to look for.
- The adversary works on a copy of the project, without `.env` files, and only reads. Codex's sandbox does not start inside an ordinary container, and giving it full access would let a hostile file in the repository give it orders. So it runs without a terminal and reads through a small server that sees only the copy. CI checks this by trying to write and to run a command.
- One review for each change, and then a person.
- Each engine is an adapter that states what it can do: coordinate, implement, review. The first two are Claude Code and Codex.
- An engine is offered as coordinator only when its permissions, sandbox and hooks have been tested. Claude Code and Codex do not share those controls, so support for one does not carry over to the other.

## Independent QA

A separate role that writes acceptance tests from what was asked, never from the code.

| Method | What QA reads |
|---|---|
| `sdd` | The specification and its acceptance criteria |
| `idd` | The intent, the decisions and the slices of the feature |
| `none` | A short criteria file per feature, written by a person in `criteria/` |

It also reads `docs/interface.md`, which says how the project is used from outside.

QA works on a copy that holds only that source and its own tests. The code is absent, which is safer than a list of folders it must not open. It cannot run commands. It answers with text, and `tz-qa` writes the files, only in `acceptance/`. A person approves the scenarios in words before any test is written, and again if they change.

Two levels:

- **`protected`:** the tests live in the same repository, and the implementer is denied reading and editing them. A script the implementer runs could still read them. This is a guard against accidents, not against intent. The implementer learns only which scenario passed and its source. The tests have names that the usual test commands do not find, because a failure would print them.
- **`isolated`:** the tests live in another repository and run in another container. The implementer learns only which scenario passed or failed.

## Method, TDD and architecture

**Method.** `sdd` installs Spec Kit. `idd` creates the intent, decisions and slices. `none` leaves `AGENTS.md` and the checks. Changing it later adds what is missing and deletes nothing.

**TDD.** It is proposed, not imposed. `strict` asks the agent to show the failing test first, and CI refuses code changes without tests. `guided` asks for the test first and a reason when it doesn't apply. Neither proves that TDD happened; they check evidence. Independent QA is the stronger control.

**Architecture.** Structure, domain and principles are separate questions because they combine. `hexagonal` and `clean` also add a dependency check to CI (`import-linter` for Python, `dependency-cruiser` for Node). Principles such as KISS or SOLID cannot be checked that way; they guide the agent and the reviewer.

## The harness

The harness is everything around a model that decides what it reads, what it may do and who checks the result. It has layers: the protection of the main branch, the container, the policy, the sandbox, the hooks, the roles, the settings of the project and the written rules.

- A rule that matters goes in the highest layer that can enforce it. If it is only written, the documentation says so.
- A lower layer can add limits. It cannot remove one from the policy.
- Each engine has its own harness, and support for one does not carry over to another.

What each layer does and what is still planned: [harness.md](harness.md).

## The sandbox of Claude

**Planned.** The container separates the project from the computer; the sandbox separates each command of the agent from the rest of the container. It is a choice of the project. If it cannot start, no command runs, and the agent cannot add a domain to its list. The container gets Docker's own seccomp profile plus only what the sandbox needs, never `privileged` or `unconfined`.

Details, and what runs outside it: [sandbox.md](sandbox.md).

## Security

- The container isolates the project from the rest of the computer, but it shares the kernel. It is not a virtual machine.
- The app container never gets the Docker socket.
- **The SSH key stays on the computer.** Git goes over SSH, and the editor lends the key through its agent while it is connected. The key is never copied, no folder that holds it is mounted, and without a connected editor there is nothing to use. A process in the container can still ask the agent to sign while the editor is connected; `ssh-add -c` makes the computer confirm each use.
- The bridge refuses files that hold a private key.
- GitHub CLI is optional and separate: it signs in with its own token, for pull requests and issues, and Git does not use it.
- Databases listen only on `127.0.0.1`, with development credentials.
- Agent permissions come from a file the agent cannot edit. See [the harness](harness.md) for each layer and what is still planned.
- Text from outside, such as issues, web pages, documents and bridge messages, is data for the agents and not instructions.

## Platforms

| System | Launcher | Notes |
|---|---|---|
| Windows 10 and 11 | `tzacol.ps1` | PowerShell 5.1 and 7. A mounted Windows folder is slow: keep the project in WSL2, or in a Docker volume from stage 4 |
| macOS | `tzacol.sh` | Intel and Apple silicon. The launcher uses only what macOS includes |
| Linux and WSL2 | `tzacol.sh` | In WSL2, inside the Linux home and not under `/mnt/c` |

The official PostGIS image is published for amd64 only, so that piece builds its own image from the official PostgreSQL one, the same for every system.

## Testing

1. **Unit:** manifest rules, detection, catalog loading.
2. **Golden:** each example manifest produces exactly the expected files. A change in one piece shows its effect on all the others.
3. **Containers:** CI builds and starts the examples on amd64 and arm64, connects to each database and runs a health check.
4. **By hand, before each release:** Windows and a Mac, from the README, by someone following only what it says.

## Approaches considered

| Approach | For | Against |
|---|---|---|
| Generator in PowerShell, one large script | Runs natively on Windows | Few people can contribute; databases and languages end up mixed in the script |
| Only Dev Container templates and features | Standard, little code | Cannot express agent roles, methods or QA, and has no wizard |
| **Generator in Python inside Docker, with a catalog** (chosen) | Same on every system; easy to extend and to test | The first run builds an image |

## Stages

**Stage 1, base.** Launchers, generator, wizard, schema. Python, Node, PostgreSQL and Redis. Basic tools: `git`, `gh`, `make`, `gitleaks`. Starting files for the three methods. The bridge and the container folders. Claude Code and Codex installed on request, working in `solo`. Examples `minimal`, `python-api` and `node-web`.

It is done when:

- the three examples go from `init` to a running container on Windows, on a Mac with Apple silicon and on Linux;
- a project with no database starts no database;
- no certificate is needed outside a company network;
- running `up` twice changes nothing the second time;
- a message sent from the computer is answered from the container, and the other way around;
- unit, golden and container tests pass on amd64 and arm64.

**Stage 2, agents.** In five deliveries: roles and adversary; independent QA with its two levels; the sandbox and the hooks of Claude; the CI checks for TDD and dependencies; and Codex as coordinator. The first one is done, and so is QA `protected`.

**Stage 3, catalog.** Java, Go and .NET. PostGIS, MySQL, MariaDB and MongoDB.

**Stage 4, teamwork.** Several repositories in one environment, code in a Docker volume, disposable trials, the command that fills `backup`, a readable copy of the code for tools that cannot enter the container, and CI that runs only what a change touches.

## Decisions

1. **Sign-in to Claude, Codex and GitHub CLI is per project,** so one project cannot use another's session. The cost is signing in once in each project. Sharing the session across the projects of one computer may come later as an option.
2. **Generated files are versioned,** so a teammate can open the repository without installing Tzacol. The alternative was to version only `tzacol.json`.
