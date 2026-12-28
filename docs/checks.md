# The checks

`tz-check` compares a change with what your project declares. It looks at everything that Git would commit now, against the main branch.

```bash
tz-check            # inside the container
```

It is the same script in the container and in CI, so nobody is surprised after pushing. The agents run it before they say that something is done.

## Tests

| `tdd` | A change in the code without a change in the tests |
|---|---|
| `strict` | Is refused |
| `guided` | Gets a reminder |
| `off` | Is not looked at |

When a test makes no sense, say why in a commit, in a line of its own:

```
No-tests: only renames a variable
```

Moving a file, changing blanks, and files of configuration are not a change in the code. The tests that [QA](team.md) writes do not count, because they are another control.

It cannot know whether the test came first or whether it is any good. That is what the adversary and QA are for.

## Architecture

With `hexagonal` or `clean`:

- A layer does not import one that is further out.
- The innermost layer imports no package, and no part of the language that talks to the outside, such as `sqlite3` in Python, `fs` in Node, `java.sql`, `net/http` or `System.IO`.

It knows a layer by the name of its folder, wherever it is and with capitals or not. In .NET, `Shop.Domain` counts as `domain`:

| From the inside out | `hexagonal` | `clean` |
|---|---|---|
| 1 | `domain` | `entities`, `domain` |
| 2 | `application`, `use_cases` | `use_cases`, `application` |
| 3 | `adapters`, `infrastructure` | `adapters`, `interface_adapters`, `controllers` |
| 4 | | `infrastructure`, `frameworks` |

What is in no layer, such as the entry point, can import anything. So can the tests.

If your folders have other names, or your domain uses a package on purpose:

```json
"architecture": {
  "structure": "hexagonal",
  "layers": [["core"], ["services"], ["io"]],
  "allowed": ["pydantic"]
}
```

Only the files that changed can fail, so you can adopt it in a project that already exists. `tz-check --all` shows the rest.

It reads the imports of Python, JavaScript, TypeScript, Java, Kotlin, Go and C#. In `allowed`, write a package as your language does: `jakarta.persistence`, `github.com/google/uuid`.

It does not see:

- a dependency that is built while the program runs;
- an alias of your own that hides the name of the folder;
- in Java, Kotlin and C#, a class written with its whole name and no import;
- in C#, what a project gets from implicit usings or from the references of its `.csproj`.

## In each pull request

```json
"ci": "github"
```

`tzacol up` adds `.github/workflows/tzacol.yml`. It runs `tz-check` with permission to read and nothing else. To make it stop a merge, mark it as required in the protection of your main branch, on GitHub.

A pull request can change these rules too. When it does, `tz-check` says so: review `tzacol.json` as carefully as the code.

It does not run your tests. That belongs to the workflow of your project.
