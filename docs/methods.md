# The method

The method says what is the source of truth. The agents read it first, the adversary compares the change with it, and QA writes its tests from it. You choose it in `tzacol.json`, with `"method"`.

| | `sdd`, spec-driven | `idd`, intent-driven | `none` |
|---|---|---|---|
| The truth is | A specification | What is wanted, why, and who asked for it | The request of each task |
| It lives in | `specs/001-short-name/` | `intent/INTENT.md` and `intent/decisions.md` | Nowhere fixed |
| It suits | Work that can be described before it is built, or that several people share | Work that is discovered as it goes, with decisions that somebody has to own | Small changes and prototypes |
| It costs | Writing and keeping the specification | Recording each decision | Nothing, and nobody remembers why |
| Tzacol adds | Spec Kit, and `specs/` | The two files of `intent/` | Only the rules |
| QA reads | `spec.md` and `contracts/` of that feature | `intent/` | `criteria/NAME.md`, which a person writes |

## `sdd`

It uses [Spec Kit](https://github.com/github/spec-kit). Inside the container, once:

```bash
specify init --here
```

The order is specification, plan, tasks, code. A change in behavior starts in the specification, in the same pull request. An agent does not write code for something that it does not cover: it says what is missing and asks.

## `idd`

`INTENT.md` has numbered entries, such as `I-01`. Each says what is wanted and why, in the words of whoever asked. Each piece of work names the entry it serves. When the intent does not answer a question, the agent asks one at a time and proposes an answer. The answer goes to `decisions.md`, with who gave it. An entry marked `[locked]` changes only with the person who owns it.

## `none`

The agent says in one or two lines what it understood and how it will show that it works, and starts. If you want independent QA, write a file in `criteria/` for each feature.

## Changing it

Change `"method"` and run `tzacol up`. It adds what is missing and deletes nothing that you wrote.

How the tests are written (`tdd`) and the structure of the code (`architecture`) are separate choices, and they combine with any method. What is checked of them is in [checks.md](checks.md).
