# Changelog

## 0.1.0 (unreleased)

- Launchers for Windows, macOS, Linux and WSL2.
- `init`, `check`, `up`, `shell`, `down` and `bridge`.
- Python, Node, Java, Go, .NET; PostgreSQL, MySQL, MariaDB, MongoDB and Redis; GitHub CLI, gitleaks and make; Claude Code and Codex.
- Team modes with Claude Code as coordinator and implementer, with a model and an effort per role.
- `tz-adversary`: Claude Code or Codex reviews a change, a plan or a list of decisions, on a copy it can only read.
- `tz-qa`: another model writes the acceptance tests from what was asked, without the code. A person approves the scenarios, and the other agents only learn which ones pass.
- `backup` and `restore`: copies of the databases, made by the client of each server. The data of each version has its own volume, and `up` does not start a new version empty without asking.
- `ports`: what the project serves opens on this computer, and with `up --lan` on the local network, even if it listens only on `localhost`.
- `sandbox`: the commands of Claude Code write only in the project and reach only a list of domains.
- `tz-guard`: a hook that refuses the commands that would fail in the sandbox or show the acceptance tests, and says how to write them.
- `tz-check`: refuses a change in the code without tests, and a layer that imports one further out. With `"ci": "github"`, also in each pull request.
- Git over SSH with the key of the computer, lent by the editor and never stored in the container.
- Rules and starting files for `sdd`, `idd` and `none`.
