"""The copies of the databases, in the bridge. The launcher makes them; this says which ones, lists them and asks."""

import json
import os
import re
import sys
from pathlib import Path

from tzacol.catalog import Catalog
from tzacol.i18n import t
from tzacol.render import COMPOSE, select

NOTE = "copy.json"  # written at the end: without it, the copy is incomplete
NAME = re.compile(r"\d{4}-\d\d-\d\d-\d{6}(-before-restore)?")


class CopyError(Exception):
    pass


def folder() -> Path:
    return Path(os.environ["TZACOL_COPIES"])


def running(root: Path, catalog: Catalog) -> dict[str, str]:
    """{database: version} of what the environment has now, which may not be what tzacol.json already asks for."""
    path = root / COMPOSE
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    found = {}
    for name, module in catalog.of("database").items():
        volume = re.search(rf"^  {re.escape(name)}-(\S+)-data:$", text, re.M)
        if volume and (module.folder / "backup.sh").is_file():
            found[name] = volume[1]
    return found


def complete() -> dict[str, dict[str, str]]:
    """{copy: {database: version}}, from the oldest to the newest."""
    copies = {}
    for path in sorted(folder().iterdir()):
        if NAME.fullmatch(path.name) and (path / NOTE).is_file():
            copies[path.name] = json.loads((path / NOTE).read_text(encoding="utf-8"))["databases"]
    return copies


def described(databases: dict[str, str]) -> str:
    return ", ".join(f"{name} {version}" for name, version in databases.items())


def size(name: str) -> str:
    amount = sum(path.stat().st_size for path in (folder() / name).rglob("*") if path.is_file())
    for unit in ("B", "KB", "MB"):
        if amount < 1024:
            return f"{amount:.0f} {unit}"
        amount /= 1024
    return f"{amount:.1f} GB"


def cmd_databases(_, root: Path, catalog: Catalog) -> int:
    here = running(root, catalog)
    if not here:
        raise CopyError(t("copy_nothing"))
    print("\n".join(here))
    return 0


def cmd_note(args, root: Path, catalog: Catalog) -> int:
    here = {n: v for n, v in running(root, catalog).items() if (folder() / args.name / n).is_dir()}
    text = json.dumps({"databases": here}, indent=2) + "\n"
    (folder() / args.name / NOTE).write_text(text, encoding="utf-8", newline="\n")
    print(t("copy_done", name=args.name, databases=described(here), size=size(args.name)))
    return 0


def cmd_list(*_) -> int:
    copies = complete()
    if not copies:
        print(t("copy_none"))
    for name, databases in copies.items():
        print(f"  {name}  {described(databases)}  {size(name)}")
    return 0


def number(version: str) -> list[int]:
    return [int(part) for part in version.split(".")]


def cmd_choose(args, root: Path, catalog: Catalog) -> int:
    """Prints the copy and the databases to restore. All the rest goes to stderr, because the launcher reads this."""
    copies = complete()
    if not copies:
        raise CopyError(t("copy_none"))
    if args.name == "latest":
        found = [name for name in copies if not name.endswith("-before-restore")][-1:]
    else:
        found = (
            [args.name]
            if args.name in copies
            else [name for name in copies if args.name and name.startswith(args.name)]
        )
    if len(found) != 1:
        shown = "\n".join(f"  {name}  {described(copies[name])}" for name in found or copies)
        raise CopyError(t("copy_which") + "\n" + shown)
    name, here = found[0], running(root, catalog)
    databases = {n: v for n, v in copies[name].items() if n in here}
    if not databases:
        raise CopyError(t("copy_other", name=name, databases=described(copies[name])))
    for database, version in databases.items():
        if number(version) > number(here[database]):
            raise CopyError(t("copy_newer", database=database, version=version, here=here[database]))
    if not args.yes:
        print(t("copy_ask", name=name, databases=", ".join(databases)), end=" ", file=sys.stderr, flush=True)
        if input().strip().lower() not in ("y", "yes", "s", "si", "sí"):
            print(t("copy_cancelled"), file=sys.stderr)
            return 1
    print(name, *databases)
    return 0


def left_behind(manifest: dict, catalog: Catalog) -> list[tuple[str, str, str]]:
    """(title, version of the data, version asked for) of each database whose new version would start empty."""
    volumes = os.environ.get("TZACOL_VOLUMES", "").split(",")
    out = []
    for module, version in select(manifest, catalog).all("database"):
        ours = re.compile(rf"{re.escape(manifest['name'])}-tzacol_{re.escape(module.name)}-([\d.]+)-data")
        data = [found[1] for volume in volumes if (found := ours.fullmatch(volume))]
        if data and version not in data:
            out.append((module.title, max(data, key=number), version))
    return out


def add_commands(parser) -> None:
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("databases").set_defaults(act=cmd_databases)
    actions.add_parser("list").set_defaults(act=cmd_list)
    note = actions.add_parser("note")
    note.add_argument("name")
    note.set_defaults(act=cmd_note)
    choose = actions.add_parser("choose")
    choose.add_argument("name", nargs="?", default="")
    choose.add_argument("--yes", action="store_true")
    choose.set_defaults(act=cmd_choose)
