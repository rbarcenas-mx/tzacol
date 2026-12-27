"""The commands that run inside the generator container. The launchers call them."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from tzacol import host
from tzacol.catalog import Catalog, home, tzacol_version
from tzacol.detect import detect
from tzacol.i18n import t
from tzacol.manifest import FILE, ManifestError, load, notes, resolve, schema, slug
from tzacol.render import apply, plan, render, select
from tzacol.wizard import Wizard

EDITED = 3


def root() -> Path:
    return Path(os.environ.get("TZACOL_PROJECT") or ".").resolve()


def show_notes(manifest: dict, catalog: Catalog) -> None:
    for note in notes(manifest, catalog):
        print(f"  ! {note}")


def cmd_init(args, catalog: Catalog) -> int:
    folder = root()
    target = folder / FILE
    if target.exists():
        print(t("already", file=FILE), file=sys.stderr)
        return 1
    found = detect(folder, catalog)
    name = slug(os.environ.get("TZACOL_PROJECT_NAME") or folder.name)
    wizard = Wizard(catalog, name, found)
    if found["languages"] or found["databases"]:
        print(t("detected", what=", ".join([*found["languages"], *found["databases"]])))
    if found["unsupported"]:
        print(t("unsupported", what=", ".join(found["unsupported"])))
    data = wizard.manifest() if args.yes else wizard.run(args.advanced)
    manifest = resolve(data, catalog)
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("\n" + t("written", file=FILE))
    show_notes(manifest, catalog)
    print(t("next_up"))
    return 0


def cmd_check(_, catalog: Catalog) -> int:
    folder = root()
    manifest = load(folder / FILE, catalog)
    selection = select(manifest, catalog)
    todo = plan(folder, *render(manifest, catalog))
    print(t("valid", file=FILE, name=manifest["name"]))
    print("  " + ", ".join(f"{m.title} {v}".strip() for m, v in selection.pieces if m.name != "none"))
    if not (todo.write or todo.delete or todo.edited):
        print(t("up_to_date"))
    for path in todo.write:
        print(f"  {'~' if (folder / path).exists() else '+'} {path}")
    for path in todo.delete:
        print(f"  - {path}")
    show_kept(todo)
    domains = {d for m, _ in selection.pieces for d in m.get("domains", [])}
    domains |= {"registry-1.docker.io", "auth.docker.io", "production.cloudflare.docker.com", "deb.debian.org"}
    print(t("domains", list=", ".join(sorted(domains))))
    if runtime := sorted({d for m, _ in selection.pieces for d in m.get("runtime_domains", [])}):
        print(t("runtime_domains", list=", ".join(runtime)))
    show_notes(manifest, catalog)
    return show_edited(todo)


def show_kept(todo) -> None:
    if todo.kept:
        print(t("kept", list=", ".join(todo.kept)))
        if "AGENTS.md" in todo.kept:
            print(t("kept_agents"))


def show_edited(todo) -> int:
    if not todo.edited:
        return 0
    print(t("edited"), file=sys.stderr)
    for difference in todo.edited.values():
        print("\n" + difference, file=sys.stderr)
    print("\n" + t("edited_help"), file=sys.stderr)
    return EDITED


def cmd_generate(args, catalog: Catalog) -> int:
    folder = root()
    manifest = load(folder / FILE, catalog)
    todo = plan(folder, *render(manifest, catalog))
    if todo.edited and args.overwrite:
        owned, _ = render(manifest, catalog)
        todo.write |= {p: owned[p] for p in todo.edited if p in owned}
        todo.delete += [p for p in todo.edited if p not in owned]
        todo.edited = {}
    if todo.edited:
        return show_edited(todo)
    version = tzacol_version()
    if todo.previous and todo.previous != version:
        print(t("moving", old=todo.previous, new=version))
    apply(folder, todo)
    changed = host.write(folder, host.values(folder, select(manifest, catalog)))
    if todo.write or todo.delete:
        print(t("generated", count=len(todo.write) + len(todo.delete)))
    elif not changed:
        print(t("up_to_date"))
    show_kept(todo)
    show_notes(manifest, catalog)
    return 0


def cmd_bridge(args, _) -> int:
    script = home() / "template" / "bin" / "tz-bridge"
    return subprocess.run([sys.executable, str(script), "--side", "computer", *args.rest], check=False).returncode


def cmd_schema(_, catalog: Catalog) -> int:
    print(json.dumps(schema(catalog), indent=2))
    return 0


def cmd_version(*_) -> int:
    print(tzacol_version())
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(prog="tzacol")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("--advanced", action="store_true")
    init.add_argument("--yes", action="store_true")
    init.set_defaults(run=cmd_init)
    commands.add_parser("check").set_defaults(run=cmd_check)
    generate = commands.add_parser("generate")
    generate.add_argument("--overwrite", action="store_true")
    generate.set_defaults(run=cmd_generate)
    commands.add_parser("schema").set_defaults(run=cmd_schema)
    commands.add_parser("version").set_defaults(run=cmd_version)
    commands.add_parser("bridge")
    is_bridge = argv[:1] == ["bridge"]  # its options belong to tz-bridge
    args = argparse.Namespace(run=cmd_bridge, rest=argv[1:]) if is_bridge else parser.parse_args(argv)
    try:
        return args.run(args, Catalog())
    except ManifestError as error:
        print(t("problems", file=FILE), file=sys.stderr)
        for problem in error.problems:
            print(f"  - {problem}", file=sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        print("\n" + t("cancelled"), file=sys.stderr)
        return 130
