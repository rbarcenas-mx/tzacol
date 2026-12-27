# Tzacol: rules for agents

Read [docs/design.md](docs/design.md) before a change in behavior, and [CONTRIBUTING.md](CONTRIBUTING.md) for the commands.

- A piece of the catalog never needs a change in `src/`. If it seems to, stop and ask.
- `render()` does not touch the disk. Only `apply()` writes.
- The launchers stay small: anything that can run in the generator goes there. `tzacol.sh` must work in Bash 3.2 and `tzacol.ps1` in PowerShell 5.1, in ASCII.
- Every message for a person goes in both `en.json` and `es.json`.
- Done means `make lint test` passes. Say what you could not check.
