#!/usr/bin/env python3
"""What tz-adversary, tz-qa and tz-check share: how to read a change, and another model that reads files and answers.

That model never writes and never runs commands, whatever the engine. Run as a program with --serve FOLDER, this is the
reader of files for the engines that have none without a terminal.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

SETTINGS = Path(os.environ.get("TZ_AGENTS_DIR", "/etc/tzacol/agents"))
LIMIT = 600_000  # characters; beyond this nobody reads with care
# The reader signs in with its own account. It needs no key of the person nor the session it was started from.
NOT_PASSED = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SSE_PORT", "SSH_AUTH_SOCK")


class Problem(Exception):
    pass


def read(path):
    return path.read_text(encoding="utf-8", errors="replace")


def git(*args, check=True, **extra):
    env = {**os.environ, **extra}
    result = subprocess.run(["git", "-c", "core.quotepath=off", *args], capture_output=True, env=env, check=False)
    if check and result.returncode:
        raise Problem(result.stderr.decode(errors="replace").strip() or f"git {args[0]} failed")
    return result.stdout.decode(errors="replace").strip("\n") if result.returncode == 0 else ""


def find_base(wanted):
    """The commit the change starts from. In a repository with no commits, everything is new."""
    if not git("rev-parse", "--verify", "-q", "HEAD", check=False):
        return git("hash-object", "-t", "tree", "/dev/null"), "an empty repository"
    names = [wanted] if wanted else ["origin/HEAD", "origin/main", "main", "origin/master", "master"]
    for name in names:
        if git("rev-parse", "--verify", "-q", f"{name}^{{commit}}", check=False):
            start = git("merge-base", "HEAD", name, check=False)
            if start:
                return start, f"{name} at {start[:7]}"
    raise Problem(f"cannot find where the change starts ({', '.join(names)}). Say it with --base.")


def snapshot(base, index):
    """What Git would commit now, new files included. It uses an index of its own: what is staged is not touched."""
    git("read-tree", base, GIT_INDEX_FILE=index)
    git("add", "-A", ".", GIT_INDEX_FILE=index)
    return git("write-tree", GIT_INDEX_FILE=index)


def is_secret(name):
    file = Path(name).name
    return file == ".env" or (file.startswith(".env.") and file.split(".")[-1] not in ("example", "sample", "template"))


def settings(role):
    """(what the project says of a role, every engine it has)."""
    try:
        data = json.loads(read(SETTINGS / "agents.json"))
        return data["roles"][role], data["engines"]
    except (FileNotFoundError, KeyError):
        setting = {"adversary": "team.mode to team-review", "qa": "team.qa"}[role]
        raise Problem(f"this project has no {role}. Set {setting} in tzacol.json.") from None


class Reader:
    def __init__(self, role, engine=None, effort=None):
        own, engines = settings(role)
        name = engine or own["engine"]
        if name not in engines:
            raise Problem(f"--engine {name}: this project has {', '.join(engines)}")
        self.engine = engines[name]
        # The model and the effort of the role belong to its own engine; another engine uses its defaults.
        mine = own if name == own["engine"] else {}
        self.model = mine.get("model", "")
        self.effort = effort or mine.get("effort", "")
        if self.effort and self.effort not in self.engine["efforts"]:
            options = ", ".join(self.engine["efforts"])
            raise Problem(f"--effort {self.effort}: {self.engine['title']} takes {options}")
        details = ", ".join(d for d in (self.model, f"effort {self.effort}" if self.effort else "") if d)
        self.name = self.engine["title"] + (f" ({details})" if details else "")

    def ask(self, prompt, copy, minutes):
        if re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY", prompt):
            raise Problem("there is a private key in the material. Take it out before sending it to another model.")
        if len(prompt) > LIMIT:
            raise Problem(f"too large to read well ({len(prompt):,} characters, limit {LIMIT:,}). Split it.")
        command = [part.replace("{copy}", str(copy)) for part in self.engine["command"]]
        for key, value in (("model", self.model), ("effort", self.effort)):
            command += [part.replace("{" + key + "}", value) for part in self.engine[key]] if value else []
        try:
            result = subprocess.run(
                command,
                input=prompt.encode(),
                capture_output=True,
                cwd=copy,
                env={k: v for k, v in os.environ.items() if k not in NOT_PASSED},
                timeout=minutes * 60,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise Problem(f"no answer in {minutes} minutes. Try again, or give it more with --minutes.") from None
        except FileNotFoundError:
            raise Problem(f"{command[0]} is not installed") from None
        answer = result.stdout.decode(errors="replace").strip()
        if result.returncode or not answer:
            detail = "\n".join((result.stderr.decode(errors="replace").strip() or answer).splitlines()[-8:])
            login = self.engine["login"]
            raise Problem(f"{self.name} did not answer. If you have not signed in, run: {login}\n\n{detail}")
        return answer


# ---- The reader of files. It speaks MCP over stdin and stdout, and sees one folder.

TEXT = {"type": "string"}
NUMBER = {"type": "integer"}
READERS = {
    "list_files": ("Lists the files of the project. `glob` filters them, for example **/*.py", {"glob": TEXT}, []),
    "read_file": (
        "Reads a file with its line numbers: 400 lines from `start`, unless `lines` says otherwise",
        {"path": TEXT, "start": NUMBER, "lines": NUMBER},
        ["path"],
    ),
    "search": (
        "Finds the lines that match a regular expression. `glob` limits the files",
        {"pattern": TEXT, "glob": TEXT},
        ["pattern"],
    ),
}


def files(root, glob):
    for path in sorted(root.glob(glob or "**/*")):
        if path.is_file() and path.resolve().is_relative_to(root):  # a link cannot lead outside
            yield path


def use(root, tool, given):
    if tool == "list_files":
        return "\n".join(str(p.relative_to(root)) for p in files(root, given.get("glob"))) or "no files"
    if tool == "read_file":
        path = (root / given["path"]).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"{given['path']} is not a file of the project")
        start = max(int(given.get("start") or 1), 1)
        rows = read(path).splitlines()
        until = start - 1 + int(given.get("lines") or 400)
        text = "\n".join(f"{n}\t{row}" for n, row in enumerate(rows[start - 1 : until], start))
        return text + (f"\n({len(rows)} lines in total)" if until < len(rows) else "")
    if tool == "search":
        # ripgrep, because its expressions cannot hang on a hostile text
        command = [
            "rg",
            "--line-number",
            "--no-heading",
            "--hidden",
            "--no-ignore",
            "--max-columns",
            "300",
            "--color=never",
        ]
        command += ["--glob", given["glob"]] if given.get("glob") else []
        result = subprocess.run([*command, "-e", given["pattern"], "."], cwd=root, capture_output=True, check=False)
        if result.returncode > 1:
            raise ValueError(result.stderr.decode(errors="replace").strip())
        found = result.stdout.decode(errors="replace").splitlines()
        return "\n".join(found[:200]) + (f"\n({len(found)} in total)" if len(found) > 200 else "") or "nothing found"
    raise ValueError(f"unknown tool: {tool}")


def serve(folder):
    root = Path(folder).resolve()
    read_only = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
    for line in sys.stdin:
        message = json.loads(line)
        if "id" not in message:
            continue
        method, params = message["method"], message.get("params") or {}
        reply = {"jsonrpc": "2.0", "id": message["id"]}
        if method == "initialize":
            server = {"name": "project", "version": "1"}
            version = params["protocolVersion"]
            reply["result"] = {"protocolVersion": version, "capabilities": {"tools": {}}, "serverInfo": server}
        elif method == "ping":
            reply["result"] = {}
        elif method == "tools/list":
            tools = []
            for name, (description, properties, required) in READERS.items():
                schema = {"type": "object", "properties": properties, "required": required}
                tools.append(
                    {"name": name, "description": description, "inputSchema": schema, "annotations": read_only}
                )
            reply["result"] = {"tools": tools}
        elif method == "tools/call":
            try:
                text, failed = use(root, params["name"], params.get("arguments") or {}), False
            except (ValueError, OSError, KeyError, NotImplementedError) as error:
                text, failed = str(error), True
            reply["result"] = {"content": [{"type": "text", "text": text[:100_000]}], "isError": failed}
        else:
            reply["error"] = {"code": -32601, "message": f"unknown method: {method}"}
        print(json.dumps(reply), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(serve(sys.argv[2]) if sys.argv[1:2] == ["--serve"] and len(sys.argv) == 3 else __doc__)
