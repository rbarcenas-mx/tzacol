# The bridge

Often there are two agents: one inside the container, with the code, and one on the computer, with the browser, the documents and the other projects. The bridge is how they work together without a person copying text from one to the other.

It is a folder next to the repository, outside Git, that both sides can see:

```
 your computer                                 container
 my-app/          the repository               /workspace        the repository
 my-app-bridge/
 ├── in/      computer writes ───────────────▶ /state/in         reads, cannot write
 ├── out/     computer reads  ◀─────────────── /state/out        writes
 └── backup/  ◀──────────────────────────────▶ /backup           its own copies
     └── databases/  ────────────────────────▶ /backup/databases  reads, cannot write
                                               /tmp              its own work in progress
```

`/state` is only for communication. `in` and `out` are always named from the container's side. `in` is mounted read-only, so the rule does not depend on an agent following it. Secrets never go in the bridge.

## Messages

A message is a folder, so it can carry files:

```
in/0007-apply-readme/
├── message.md        from, to, what is asked, how to know it is done
└── readme.patch
out/0007-apply-readme/
└── message.md        done or not, what was run, what is still open
```

- The answer has the same number, on the other side. A message without an answer is pending.
- A message is written under a temporary name and renamed when it is complete, so nobody reads half of it. Once sent, it is not edited.
- The container records a checksum of each message the first time it sees it, and says so if the message changes afterwards.

**A message is a request, not a permission.** What needs a person's approval still needs it when another agent asks: pushing to the main branch, deleting, installing, using credentials. After five answers in the same conversation without a person, both sides stop and report.

| Inside the container | On the computer | What it does |
|---|---|---|
| `tz-bridge list` | `tzacol bridge list` | Pending messages, both ways |
| `tz-bridge send` | `tzacol bridge send` | New message, with files |
| `tz-bridge reply 7` | `tzacol bridge reply 7` | Answers message 7 |
| `tz-bridge status` | | Writes `out/STATUS.md`: branch, last commit, pending changes |

## Trying it

Inside the container:

```bash
tz-bridge send "Hello" --ask "Confirm that you received it"
```

On your computer, in the folder of the project:

```bash
tzacol.sh bridge list
tzacol.sh bridge reply 1 --note "Received"
```

`tz-bridge read 1`, inside, shows the answer.

## Where it lives

Next to the repository. To put it somewhere else, once: `tzacol up --bridge FOLDER`. This matters in WSL2: some desktop agents cannot open folders inside WSL, so the bridge can live on the Windows side while the code stays in Linux.

## Folders inside the container

| Path | Variable | For | On the computer | Survives a rebuild |
|---|---|---|---|---|
| `/workspace` | | The code | The repository | Yes |
| `/state/in` | `TZ_IN_DIR` | What the computer sends. Read-only | `my-app-bridge/in` | Yes |
| `/state/out` | `TZ_OUT_DIR` | What the container answers, and `STATUS.md` | `my-app-bridge/out` | Yes |
| `/backup` | `TZ_BACKUP_DIR` | Copies the container keeps for itself | `my-app-bridge/backup` | Yes |
| `/backup/databases` | | [Copies of the databases](databases.md), made on the computer. Read-only | `my-app-bridge/backup/databases` | Yes |
| `/tmp` | | Work in progress | no | No |

Rules name the variable, not the path. `tz-paths` prints this table inside the container.

Code, tests and CI never depend on `/state` or `/backup`. What the team needs to keep ends up in the repository.
