# Working with a team of agents

`team` in `tzacol.json` says who does what:

```json
"team": {
  "mode": "team-review",
  "coordinator": { "engine": "claude", "model": "opus" },
  "implementer": { "engine": "claude", "model": "sonnet", "effort": "medium" },
  "adversary": { "engine": "codex", "effort": "high" },
  "qa": { "engine": "claude", "tests": "protected" }
}
```

`model` and `effort` are optional: without them, each engine uses its own default. After a change, run `tzacol up`.

| Role | What it is | What it can do |
|---|---|---|
| Coordinator | The session you talk to | Everything your project allows. The rules tell it to plan, hand over the code and check the result |
| Implementer | A subagent of the coordinator | Changes code and runs commands. It cannot start other agents |
| Adversary | Another process, started by `tz-adversary` | Reads a copy of the project. It cannot write or run anything |
| QA | Another process, started by `tz-qa` | Reads what was asked. It has neither the code nor a way to write or run anything |

Today Claude Code can take every role, and Codex can be the adversary or QA. With only one of them, use it for everything: the review and the tests still come from a process that did not see the work. `tzacol check` says when something you declared has no effect yet.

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

## Independent QA

QA writes the acceptance tests from what was asked, never from the code. That way a test does not repeat a mistake of whoever built the feature.

```bash
tz-qa scenarios I-01     # what to check, in words
tz-qa approve I-01       # you read them and approve them, in a terminal
tz-qa tests I-01         # writes the tests of what you approved
tz-qa run I-01           # which scenarios pass
tz-qa show I-01          # the complete result, only for you
```

The name depends on your method: an entry of `intent/INTENT.md` (`I-01`), a folder of `specs/` (`001-short-name`), or a file you write in `criteria/` (`checkout` for `criteria/checkout.md`).

QA only knows how to use the project if you tell it: fill in `docs/interface.md` with addresses, commands and messages. The tests use pytest or the test runner of Node, whichever language comes first in `tzacol.json`. pytest is downloaded the first time. If your project has neither, they are in plain Python and use the project from outside: its addresses and its commands.

Commit `acceptance/` apart from the code.

## What is enforced and what is only a rule

- **Enforced:** the adversary and QA cannot write or run commands, and QA never receives the code. Claude Code cannot open `acceptance/` with its own tools, nor approve scenarios, and a [hook](hooks.md) refuses the commands that would print them, such as `git show`. Agents cannot change roles, models or permissions from inside: those files belong to root, and a change in the repository has no effect until you rebuild.
- **Only a rule:** that nobody reads the acceptance tests with a script, unless the [sandbox](sandbox.md) is on; that the coordinator does not write code, that the adversary is called at all, and that its findings are answered. An agent could skip them. Look for the saved review before you merge.

Every layer is in [harness.md](harness.md).
