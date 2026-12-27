# The sandbox of Claude

**Planned.** The container separates the project from the computer. The sandbox works inside the container and separates each command from the rest of it. They stop different things:

| Without sandbox, a command of the agent can | With it |
|---|---|
| Write anywhere the `dev` user can | Only in the project, `/tmp`, `/state/out`, `/backup` and the caches |
| Read the sessions of Claude, Codex and GitHub CLI | Refused |
| Read `acceptance/` with a script, although the policy refuses it to the tools of Claude | Refused. The Git history would still hold what was committed |
| Connect to any address | Only to a list of domains |

## What a project declares

In `tzacol.json`:

```json
"sandbox": {
  "domains": ["maps.example.com"],
  "outside": ["make *", "psql *"]
}
```

- **It is a choice of the project,** recommended when an agent works without somebody watching. It costs some friction, so the wizard explains it and asks.
- **If it cannot start, no command runs.** A command that it blocks is not tried again without it.
- **The list of domains is closed.** It starts with GitHub and the registries of the languages of the project. An agent cannot add one.
- **Some commands need to run outside:** Git over SSH, `gh`, `tz-adversary` and `tz-qa`, which need a session or the lent key. So do the ones that use a database or a server on `localhost`, because the sandbox only lets web traffic out through its proxy. The project declares those in `outside`, and `check` lists them all.
- **They go outside only as a command of their own.** After `cd ... &&`, in a pipe or in a script they stay inside and fail as if nobody had signed in. A hook refuses that form and says how to write it.
- **It does not cover everything.** The tools of Claude that read and edit files, the hooks and the MCP servers run outside it and follow the policy. It is a guard against mistakes, not a barrier against someone who chooses what the agent runs.

## What Docker needs

An ordinary container does not let a program create the namespaces that the sandbox uses. The container would get Docker's own seccomp profile plus only what the sandbox needs. Never `privileged` or `unconfined`, and not the weaker mode that Claude Code offers for containers. This opens a little of the container to close much more of each command, so a project without sandbox keeps Docker's profile.

## How it will be checked

It is done when `tz-health` says whether the sandbox works, and CI tries what the first table says, with and without it, on amd64 and arm64. Docker Desktop on Windows and on a Mac has to be tested by hand.

The sandbox of Codex is another one. In an ordinary container it does not start either, and whether this profile is enough for it has to be tested.
