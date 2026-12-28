# The harness

A model only writes text. The harness is everything around it that decides what it reads, what it may do and who checks the result: Claude Code or Codex, and how Tzacol configures them. The same model works very differently in another harness, so this part is designed as carefully as the containers.

From the layer that decides to the one that only explains:

| Layer | Where | Who can change it | Today |
|---|---|---|---|
| Protection of the main branch | GitHub | The owner of the repository | Up to you; Tzacol does not set it |
| The container | `docker-compose.yml` | A person, with `tzacol up` | Yes |
| Policy: what is allowed, asked and refused | `/etc/claude-code`, owned by root | A person, by building again | Yes |
| [Sandbox](sandbox.md): what a command can touch while it runs | The same policy | The same | If the project asks for it |
| [Hooks](hooks.md): a check before each command | The same policy | The same | With QA or the sandbox |
| [Checks](checks.md): tests and architecture | `tz-check`, in the container and in CI | `tzacol.json`, in a pull request | In CI, if the project asks for it |
| Roles: coordinator, implementer, adversary and QA | The image, from `tzacol.json` | The same | Yes |
| Settings of the project | `.claude/settings.json` in the repository | The team, in a pull request | Yours; Tzacol does not write it |
| Rules: how to work | `RULES.md`, `AGENTS.md` | `tzacol.json` and the team | Yes, but an agent can ignore them |

- A rule that matters goes in the highest layer that can enforce it. If it is only written, the documentation says so.
- A lower layer can add limits. It cannot remove one from the policy.
- Each engine has its own harness. This table is about Claude Code; what Codex has instead must be designed and tested before it can be a coordinator.
