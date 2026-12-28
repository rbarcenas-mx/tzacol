<div align="center">
  <img src="assets/tzacol-banner.svg" alt="Tzacol: loose threads woven into a red cloth with the name" width="100%">
  <br><br>
  <p><strong>Declare your stack and your agents. Get a dockerized environment.</strong></p>
  <p>English · <a href="README.es.md">Español</a></p>
</div>

<br>

# Tzacol

**Tzacol** (tsa-KOL) is the Maker in the *Popol Vuh*, the K'iche' Maya book of creation. The name, written *Tz'aqol* today, means one who builds by joining parts: a wall from stones, a meal from ingredients, cloth from threads.

In the story, the creators talk first and agree on what they want. Then they name it, and it takes shape. Their first people don't work out. The ones made of mud fall apart. The ones made of wood don't remember who made them. The ones made of maize do, and they stay.

This project follows the same path. You say what you need: languages, databases, AI models, and how your agents work together. Tzacol joins the pieces into a development environment that runs in Docker on Windows, Mac and Linux. An independent reviewer, and tests the implementer never sees, tell you whether what got built is mud, wood or maize.

> **Status: early development.** You can try Python, Node, PostgreSQL and Redis, with one agent or with a team: coordinator, implementer, adversary and independent QA. QA in a separate repository (`isolated`) is not ready; the [roadmap](#roadmap) shows what is missing.

## Try it

You need Docker. Clone Tzacol once, then run it inside your project:

```bash
git clone https://github.com/rbarcenas-mx/tzacol ~/tzacol
cd my-app
~/tzacol/tzacol.sh init    # a few questions; writes tzacol.json
~/tzacol/tzacol.sh up      # builds and starts the environment
~/tzacol/tzacol.sh shell
```

On Windows, in PowerShell: `powershell -ExecutionPolicy Bypass -File $HOME\tzacol\tzacol.ps1 init`. The questions are also in Spanish, with `TZACOL_LANG=es`.

## What you declare

A short wizard asks about your project and writes one file, `tzacol.json`, that lives in your repository. For example:

```json
{
  "name": "my-app",
  "project": "product",
  "languages": { "python": "3.14", "node": "24" },
  "databases": { "postgresql": "18", "redis": "8" },
  "ports": { "web": 5173 },
  "method": "idd",
  "tdd": "guided",
  "architecture": { "structure": "simple", "domain": "none" },
  "team": {
    "mode": "team-review",
    "coordinator": "claude",
    "implementer": "claude",
    "qa": { "engine": "claude", "tests": "protected" },
    "adversary": "codex"
  }
}
```

| You choose | Options |
|---|---|
| Method | Spec-driven (`sdd`), intent-driven (`idd`) or `none` |
| Team | One model (`solo`), a coordinator with subagents (`team`), or the same plus a reviewer from another vendor (`team-review`) |
| Acceptance tests | In the repository but off limits to the implementer (`protected`), or in a separate repository and container (`isolated`) |
| TDD | `strict`, `guided` or `off` |
| Architecture | Simple, layered, hexagonal or Clean, with or without DDD |

How each role works, and what it can touch, is in [docs/team.md](docs/team.md).

API keys never go in the file. Each person signs in with their own accounts inside the container. Your SSH key stays on your computer: Git uses it through your editor, only while it is connected ([how to set it up](docs/ssh.md)).

## Project structure

Adding a language, a database or an agent means adding a folder to `catalog/`. The generator doesn't change. This is the planned layout; folders appear as each stage is built.

```
tzacol/
├── tzacol.sh  tzacol.ps1    # launchers: Mac, Linux and WSL / Windows
├── generator/               # the image the generator runs in
├── src/tzacol/              # wizard, manifest, catalog loader, renderer
├── schema/                  # validation and completion for tzacol.json
├── catalog/                 # the pieces: one folder each
│   ├── languages/           #   python, node, java, go, dotnet
│   ├── databases/           #   postgresql, redis, mysql, mongodb...
│   ├── tools/               #   gh, gitleaks, trivy, playwright...
│   ├── agents/              #   claude, codex
│   ├── methods/             #   sdd, idd, none
│   └── architectures/       #   layered, hexagonal, clean, ddd
├── template/                # what every project receives
├── examples/                # ready-to-use manifests
├── tests/                   # unit, golden files, real containers
└── docs/                    # design and guides
```

The decisions and their reasons are in [docs/design.md](docs/design.md). Each topic has its own page:

| Page | What it answers |
|---|---|
| [methods.md](docs/methods.md) | Spec-driven, intent-driven or none: which one suits you |
| [team.md](docs/team.md) | Who does what, the adversary and independent QA |
| [harness.md](docs/harness.md) | What each layer around the agents enforces, and what is only a rule |
| [sandbox.md](docs/sandbox.md) | What a command of the agent can touch |
| [hooks.md](docs/hooks.md) | What is checked before each command |
| [checks.md](docs/checks.md) | What is checked about the tests and the architecture, here and in each pull request |
| [bridge.md](docs/bridge.md) | How the agent inside and the one on your computer talk, and the folders of the container |
| [databases.md](docs/databases.md) | Which databases there are, how to reach them, and how to copy and restore the data |
| [ports.md](docs/ports.md) | How to open what runs in the container, on your computer and on your network |
| [ssh.md](docs/ssh.md) | How to use your SSH key without copying it |

## Roadmap

- [ ] **Base:** manifest, wizard, launchers for Windows, Mac and Linux, Python, Node, PostgreSQL and Redis, and a bridge folder so the agent in the container and the one on your computer can exchange work
- [ ] **Agents:** the three team modes with Claude and Codex, independent QA and adversarial review
- [ ] **Catalog:** Java, Go, .NET, MySQL, MariaDB and MongoDB
- [ ] **Teamwork:** several repositories in one environment, disposable trials, backups, and CI that runs only what a change touches

## License

[Apache 2.0](LICENSE)
