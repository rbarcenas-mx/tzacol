# The sandbox of Claude

The container separates the project from your computer. The sandbox works inside the container and separates each command of Claude Code from the rest of it. They stop different things:

| Without sandbox, a command of the agent can | With it |
|---|---|
| Write anywhere the `dev` user can | Only in the project, `/tmp`, `/state/out`, `/backup` and the caches |
| Read the sessions of Claude, Codex and GitHub CLI | They are not there |
| Read `acceptance/` with a script, although the policy refuses it to the tools of Claude | It is not there |
| Connect to any address | Only to a list of domains |

## Turning it on

It is a choice of each project, off unless you ask for it. In `tzacol.json`:

```json
"sandbox": true
```

or, with what your project needs:

```json
"sandbox": {
  "domains": ["maps.example.com"],
  "outside": ["make *", "psql *"]
}
```

Then run `tzacol up`. `tzacol check` lists every domain and every command that runs outside. It is worth it above all when an agent works and nobody is watching. Commands inside it do not ask for permission, so there are fewer questions too.

## What to expect

- **If it cannot start, no command runs.** A command that it blocks is not tried again without it.
- **The list of domains is closed.** It starts with GitHub and the registries of your languages. An agent cannot add one: you do, in `tzacol.json`.
- **Some commands always run outside:** Git when it talks to the remote, `ssh`, `gh`, `tz-adversary` and `tz-qa`, because they need a session or your lent key. The clients of the databases of the project too, such as `psql` or `mongosh`.
- **Maven and Gradle run outside too.** Java ignores the proxy through which the sandbox lets the traffic out, so they could not download anything. Their plugins and your tests run with them, without the sandbox.
- **They go outside only when they are written alone.** In a pipe, after `;`, in a loop or inside `$(...)` they stay inside and fail as if nobody had signed in. A [hook](hooks.md) refuses that form and says how to write it.

**What your project probably has to add to `outside`:**

- The commands that use the database, such as the tests or the migrations. From inside, only web traffic gets out.
- The one that starts your server. Inside, it has a `localhost` of its own, and neither you nor [the ports](ports.md) would reach it.
- The ones that read `.env`, which is hidden.

Be specific: `npm run dev` rather than `npm *`. Everything that a command in `outside` starts also runs outside, so with `make *` an agent that edits the `Makefile` can run anything.

## What it is not

It is a guard against mistakes, not a barrier against someone who chooses what the agent runs. The tools of Claude that read and edit files, the hooks and the MCP servers run outside it and follow the policy. A command inside can still see the names of the other processes in the container. The Git history holds what was committed, also in `acceptance/`.

It covers Claude Code. Codex has another sandbox, which has not been tested with this profile. As adversary or QA, Codex runs no commands.

## What Docker needs

An ordinary container does not let a program create the namespaces that the sandbox uses. With the sandbox on, the container gets Docker's own seccomp profile plus five system calls: `clone`, `mount`, `pivot_root`, `umount2` and `unshare`. It is never `privileged`, and nothing else of Docker's protection is taken away. Without sandbox, the container keeps Docker's profile as it is.

Claude Code has a stricter mode that gives each command its own `/proc`. It would need Docker to stop protecting that folder in the whole container, so Tzacol does not use it.

**Docker Desktop and WSL2** need nothing else.

**Linux with AppArmor, such as Ubuntu,** needs a profile that you install once, because Docker's own forbids mounting:

```bash
sudo install -m 644 ~/tzacol/template/apparmor/tzacol-sandbox /etc/apparmor.d/tzacol-sandbox
sudo apparmor_parser -r /etc/apparmor.d/tzacol-sandbox
```

The next `tzacol up` finds it and uses it.

## Checking it

`tz-health`, inside the container, says `sandbox of the agent`. If it fails, the agent will not run commands.

CI turns it on with the real Claude Code and tries what the first table says: to write outside, to read a session and the acceptance tests, and to connect to an address that is not on the list. Docker Desktop on Windows and on a Mac has not been tested yet.
