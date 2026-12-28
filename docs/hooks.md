# The hooks

A hook is a program that Claude Code runs at a certain moment, outside the model. The model cannot skip it or argue with it. Tzacol installs one, `tz-guard`, when the project has independent QA or the sandbox.

It runs before each command. It can only refuse, and it says how to do it well:

| It refuses | Only with | Why | What it suggests |
|---|---|---|---|
| A command that has to run outside the sandbox, written in a way that keeps it inside: `git push \| tail`, `gh pr view; ls`, `git -C folder push` | `sandbox` | It would fail with an error that says something else, such as "not logged in", and the agent would try to fix your session | To run it alone |
| A command that would print the acceptance tests: `cat acceptance/...`, or a `git diff` or `git show` that includes them | `team.qa` | The implementer must not see them | To leave them out with `-- . ':!acceptance'` |

For Git, it asks Git which files the command would show, so a `git diff` without acceptance tests goes through.

- **It is a guard against mistakes.** It reads the command as text, so a script that opens the file by itself goes through. With [the sandbox](sandbox.md) on, that script does not find it either.
- **When it does not understand a command, it lets it pass.** The policy and the sandbox still apply.
- **An agent cannot turn it off.** It is in the policy, which belongs to root.

## Your own hooks

Put them in `.claude/settings.json`, in your repository. They work together with this one. A hook runs outside the sandbox and with your permissions, so review it like any other code.

Tzacol does not add hooks that format code, run tests or block the end of a turn. Those depend on each project.

Codex does not have this hook.
