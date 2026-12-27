# Working with a team of agents

`team` in `tzacol.json` says who does what:

```json
"team": {
  "mode": "team-review",
  "coordinator": { "engine": "claude", "model": "opus" },
  "implementer": { "engine": "claude", "model": "sonnet", "effort": "medium" },
  "adversary": { "engine": "codex", "effort": "high" }
}
```

`model` and `effort` are optional: without them, each engine uses its own default. After a change, run `tzacol up`.

| Role | What it is | What it can do |
|---|---|---|
| Coordinator | The session you talk to | Everything your project allows. The rules tell it to plan, hand over the code and check the result |
| Implementer | A subagent of the coordinator | Changes code and runs commands. It cannot start other agents |
| Adversary | Another process, started by `tz-adversary` | Reads a copy of the project. It cannot write or run anything |

Today Claude Code can take the three roles and Codex can be the adversary. `tzacol check` says when something you declared has no effect yet.

## The adversary

It works best when it comes from another vendor: a model tends to miss the mistakes that it would make itself.

```bash
tz-adversary --goal intent/INTENT.md       # the change, against the main branch
tz-adversary --plan plan.md                # a plan, before anybody acts on it
tz-adversary --decisions decisions.md      # decisions taken while building
tz-adversary --engine claude --goal ...    # a small change, without using your Codex quota
```

It reviews everything that Git would commit, including new files that you have not added yet. The review is printed and saved in the `reviews` folder of the backup. Sign in once with each engine: `claude` and `codex login`.

The project is sent to the company of the reviewer's model, as with any agent. `.env` files and private keys are held back, but a password written in another file is not.

## What is enforced and what is only a rule

- **Enforced:** the adversary cannot write or run commands. Agents cannot change roles, models or permissions from inside: those files belong to root, and a change in the repository has no effect until you rebuild.
- **Only a rule:** that the coordinator does not write code, that the adversary is called at all, and that its findings are answered. An agent could skip them. Look for the saved review before you merge.
