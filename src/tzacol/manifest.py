"""tzacol.json: reading, checking and filling in what was left out."""

import json
import re
from pathlib import Path

from tzacol.catalog import Catalog, home
from tzacol.i18n import t

FILE = "tzacol.json"
TYPES = ("prototype", "product", "complex-domain")
TDD = ("strict", "guided", "off")
STRUCTURES = ("simple", "layered", "hexagonal", "clean", "existing")
DOMAINS = ("none", "tactical-ddd", "ddd")
MODES = ("solo", "team", "team-review")
QA_TESTS = ("protected", "isolated")
ROLES = ("coordinator", "implementer", "adversary")

# What each project type sets when the person does not say otherwise.
PRESETS = {
    "prototype": {"tdd": "off", "structure": "simple", "domain": "none", "qa": None},
    "product": {"tdd": "guided", "structure": "simple", "domain": "none", "qa": "protected"},
    "complex-domain": {"tdd": "strict", "structure": "hexagonal", "domain": "ddd", "qa": "isolated"},
}

MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/\[\]-]{0,99}$")
DOMAIN = re.compile(r"^(\*\.)?([a-z0-9-]+\.)+[a-z][a-z0-9-]*$")
OUTSIDE = re.compile(r"^[A-Za-z0-9._/-]+( .+)?$")  # it names a program: never "*"
FOLDER = re.compile(r"^[A-Za-z0-9_-]+$")
CI = ("none", "github")
PORT_NAME = re.compile(r"^[a-z][a-z0-9-]{0,19}$")
NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,49}$")
SECRET = re.compile(
    r"sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}"
    r"|AIza[\w-]{30,}|xox[abprs]-[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY"
)


class ManifestError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


def slug(text: str) -> str:
    """A project name Docker accepts, from a folder name."""
    clean = re.sub(r"[^a-z0-9_-]+", "-", text.lower()).strip("-_")[:50]
    return clean or "project"


def load(path: Path, catalog: Catalog) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise ManifestError([t("missing_file", file=path.name)]) from None
    except json.JSONDecodeError as error:
        raise ManifestError([t("bad_json", file=path.name, line=error.lineno, detail=error.msg)]) from None
    return resolve(data, catalog)


def resolve(data: object, catalog: Catalog) -> dict:
    """The complete manifest, or a ManifestError with every problem found."""
    problems: list[str] = []

    def options(values) -> str:
        return ", ".join(values)

    def one_of(key: str, value: object, valid) -> None:
        if value not in valid:
            problems.append(t("bad_value", key=key, value=json.dumps(value), valid=options(valid)))

    def known(key: str, table: dict, valid) -> None:
        for name in table:
            if name not in valid:
                problems.append(t("unknown_key", key=f"{key}{name}", valid=options(valid)))

    if not isinstance(data, dict):
        raise ManifestError([t("not_object")])
    if SECRET.search(json.dumps(data)):
        raise ManifestError([t("secret")])

    keys = (
        "$schema",
        "name",
        "project",
        "languages",
        "databases",
        "tools",
        "method",
        "tdd",
        "architecture",
        "ports",
        "team",
        "sandbox",
        "ci",
    )
    known("", data, keys)

    name = data.get("name")
    if not isinstance(name, str) or not NAME.match(name):
        problems.append(t("bad_name", value=json.dumps(name)))
    project = data.get("project", "product")
    one_of("project", project, TYPES)
    preset = PRESETS.get(project if isinstance(project, str) else "", PRESETS["product"])

    def versioned(key: str, kind: str) -> dict[str, str]:
        """{"python": "3.14"}, or ["python"] for the default version."""
        raw = data.get(key, {})
        if isinstance(raw, list):
            raw = {item: None for item in raw if isinstance(item, str)}
        if not isinstance(raw, dict):
            problems.append(t("bad_type", key=key))
            return {}
        result = {}
        for item, version in raw.items():
            module = catalog.of(kind).get(item)
            if module is None:
                problems.append(t("bad_value", key=key, value=json.dumps(item), valid=options(catalog.of(kind))))
                continue
            version = version or module.get("default")
            if version not in module.versions:
                problems.append(
                    t("bad_value", key=f"{key}.{item}", value=json.dumps(version), valid=options(module.versions))
                )
                continue
            result[item] = version
        return result

    languages = versioned("languages", "language")
    databases = versioned("databases", "database")

    tools = data.get("tools", [n for n, m in catalog.of("tool").items() if m.get("recommended")])
    if not isinstance(tools, list):
        problems.append(t("bad_type", key="tools"))
        tools = []
    for tool in tools:
        one_of("tools", tool, catalog.of("tool"))

    method = data.get("method", "none")
    one_of("method", method, catalog.of("method"))
    tdd = data.get("tdd", preset["tdd"])
    one_of("tdd", tdd, TDD)

    given = data.get("architecture", {})
    if not isinstance(given, dict):
        problems.append(t("bad_type", key="architecture"))
        given = {}
    known("architecture.", given, ("structure", "domain", "principles", "layers", "allowed"))
    architecture = {
        "structure": given.get("structure", preset["structure"]),
        "domain": given.get("domain", preset["domain"]),
        "principles": given.get("principles", ["kiss", "yagni"]),
    }
    one_of("architecture.structure", architecture["structure"], STRUCTURES)
    one_of("architecture.domain", architecture["domain"], DOMAINS)
    if isinstance(architecture["principles"], list):
        for principle in architecture["principles"]:
            one_of("architecture.principles", principle, catalog.principles)
    else:
        problems.append(t("bad_type", key="architecture.principles"))

    architecture["layers"] = given.get("layers", catalog.layers.get(str(architecture["structure"]), []))
    architecture["allowed"] = given.get("allowed", [])
    if "layers" in given or "allowed" in given:
        if architecture["structure"] not in catalog.layers:
            problems.append(t("no_layers", list=options(catalog.layers)))
        groups = architecture["layers"]
        names = [n for group in groups for n in group] if isinstance(groups, list) and all_lists(groups) else [None]
        if len(groups) < 2 or not all(isinstance(n, str) and FOLDER.match(n) for n in names):
            problems.append(t("bad_layers"))
        allowed = architecture["allowed"]
        if not isinstance(allowed, list) or not all(isinstance(n, str) and n for n in allowed):
            problems.append(t("bad_type", key="architecture.allowed"))
    ci = data.get("ci", "none")
    one_of("ci", ci, CI)

    ports = data.get("ports", {})
    if not isinstance(ports, dict):
        problems.append(t("bad_type", key="ports"))
        ports = {}
    for port_name, number in ports.items():
        if not PORT_NAME.match(port_name):
            problems.append(t("bad_port_name", value=json.dumps(port_name)))
        if type(number) is not int or not 1 <= number <= 65535:
            problems.append(t("bad_port", key=f"ports.{port_name}", value=json.dumps(number)))
        elif list(ports.values()).count(number) > 1:
            problems.append(t("repeated_port", key=f"ports.{port_name}", value=number))

    team = _team(data.get("team"), preset, catalog, problems, one_of, known)

    box = data.get("sandbox", False)
    if isinstance(box, dict):
        known("sandbox.", box, ("domains", "outside"))
    elif not isinstance(box, bool):
        problems.append(t("bad_type", key="sandbox"))
    sandbox = {"domains": [], "outside": [], **(box if isinstance(box, dict) else {})} if box is not False else None
    for key, pattern in (("domains", DOMAIN), ("outside", OUTSIDE)) if sandbox else ():
        if not isinstance(sandbox[key], list):
            problems.append(t("bad_type", key=f"sandbox.{key}"))
            continue
        for item in sandbox[key]:
            if not (isinstance(item, str) and pattern.match(item)):
                problems.append(t(f"bad_{key}", value=json.dumps(item)))

    if problems:
        raise ManifestError(problems)
    return {
        "name": name,
        "project": project,
        "languages": languages,
        "databases": databases,
        "tools": tools,
        "method": method,
        "tdd": tdd,
        "architecture": architecture,
        "ports": dict(ports),
        "sandbox": sandbox,
        "ci": ci,
        "team": team,
    }


def all_lists(groups: list) -> bool:
    return bool(groups) and all(isinstance(group, list) and group for group in groups)


def checks(manifest: dict, catalog: Catalog) -> dict | None:
    """What tz-check looks at in this project, or None when it declares nothing that can be checked."""
    languages = [catalog.of("language")[name].get("check") for name in manifest["languages"]]
    tests = manifest["tdd"] if manifest["tdd"] in ("strict", "guided") else None
    layers = manifest["architecture"]["layers"]
    if not any(languages) or not (tests or layers):
        return None
    allowed = manifest["architecture"]["allowed"]
    return {"tests": tests, "layers": layers, "allowed": allowed, "languages": [how for how in languages if how]}


def _team(raw, preset, catalog, problems, one_of, known) -> dict | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        problems.append(t("bad_type", key="team"))
        return None
    known("team.", raw, ("mode", *ROLES, "qa"))
    mode = raw.get("mode", "solo")
    one_of("team.mode", mode, MODES)

    def role(key: str, value: object, extra=()) -> dict:
        value = {"engine": value} if isinstance(value, str) else value
        if not isinstance(value, dict):
            problems.append(t("bad_type", key=f"team.{key}"))
            return {}
        known(f"team.{key}.", value, ("engine", "model", "effort", *extra))
        one_of(f"team.{key}.engine", value.get("engine"), catalog.of("agent"))
        if "model" in value and not (isinstance(value["model"], str) and MODEL.match(value["model"])):
            problems.append(t("bad_model", key=f"team.{key}.model"))
        if "effort" in value and value.get("engine") in list(catalog.of("agent")):
            one_of(f"team.{key}.effort", value["effort"], catalog.of("agent")[value["engine"]].get("efforts", []))
        return dict(value)

    if "coordinator" not in raw:
        problems.append(t("missing_key", key="team.coordinator"))
        return None
    team = {"mode": mode, "coordinator": role("coordinator", raw["coordinator"])}
    if mode != "solo":
        team["implementer"] = role("implementer", raw.get("implementer", raw["coordinator"]))
    if mode == "team-review":
        team["adversary"] = role("adversary", raw.get("adversary", raw["coordinator"]))
    default_qa = {"engine": team["coordinator"].get("engine"), "tests": preset["qa"]} if preset["qa"] else None
    qa = raw.get("qa", default_qa if mode != "solo" else None)
    if qa:
        team["qa"] = role("qa", qa, ("tests",))
        team["qa"].setdefault("tests", "protected")
        one_of("team.qa.tests", team["qa"]["tests"], QA_TESTS)
    return team


def engines(manifest: dict) -> list[str]:
    """The agents to install: every engine a role uses, once."""
    team = manifest["team"] or {}
    return list(dict.fromkeys(r["engine"] for r in team.values() if isinstance(r, dict)))


def acceptance_language(manifest: dict, catalog: Catalog) -> dict:
    """How acceptance tests are written and run: with the first language of the project that can, or from outside."""
    found = (catalog.of("language")[name].get("acceptance") for name in manifest["languages"])
    generic = home() / "template" / "acceptance.json"
    return next((how for how in found if how), None) or json.loads(generic.read_text(encoding="utf-8"))


def active(manifest: dict, catalog: Catalog) -> dict[str, dict]:
    """The roles that work today: {role: {"engine": ..., "model": ...}}. An engine only takes the roles it declares."""
    team = manifest["team"] or {}
    if not team:
        return {}

    def can(role: str) -> bool:
        return role in team and role in catalog.of("agent")[team[role]["engine"]].get("roles", [])

    result = {"coordinator": team["coordinator"]}
    # The implementer is a subagent of the coordinator, so both are the same engine.
    if can("coordinator") and can("implementer") and team["implementer"]["engine"] == team["coordinator"]["engine"]:
        result["implementer"] = team["implementer"]
    for role in ("adversary", "qa"):
        if can(role):
            result[role] = team[role]
    return result


def sandboxed(manifest: dict, catalog: Catalog) -> list[str]:
    """The agents of the project whose commands Tzacol can put in a sandbox."""
    return [n for n in engines(manifest) if "sandbox" in catalog.of("agent")[n].get("policies", {})]


def policies(manifest: dict, catalog: Catalog) -> list[str]:
    """What the harness of the agents has to enforce in this project."""
    found = ["qa"] if "qa" in active(manifest, catalog) else []
    found += ["sandbox"] if manifest["sandbox"] and sandboxed(manifest, catalog) else []
    return [*found, "guard"] if found else []


def notes(manifest: dict, catalog: Catalog) -> list[str]:
    """What is accepted but has no effect yet, and what the person should know."""
    out = []
    team = manifest["team"] or {}
    agents = catalog.of("agent")
    working = active(manifest, catalog)
    if "implementer" in team and "implementer" not in working:
        titles = [agents[team[role]["engine"]].title for role in ("coordinator", "implementer")]
        out.append(t("pending_implementer", coordinator=titles[0], implementer=titles[1]))
    if "adversary" in team and "adversary" not in working:
        out.append(t("pending_adversary", engine=agents[team["adversary"]["engine"]].title))
    if team and (team["coordinator"].get("model") or team["coordinator"].get("effort")):
        engine = agents[team["coordinator"]["engine"]]
        if "coordinator" not in engine.get("role_files", {}):
            out.append(t("pending_model", engine=engine.title))
    if "qa" in working and team["qa"]["tests"] == "isolated":
        out.append(t("pending_isolated"))
    if manifest["sandbox"]:
        # The adversary and QA run no commands, so only these two matter.
        builders = dict.fromkeys(team[role]["engine"] for role in ("coordinator", "implementer") if role in team)
        without = [agents[n].title for n in builders if n not in sandboxed(manifest, catalog)]
        if without or not team:
            out.append(t("pending_sandbox", engine=", ".join(without) or "-"))
    checked = checks(manifest, catalog)
    if manifest["ci"] != "none" and not checked:
        out.append(t("nothing_to_check"))
    if manifest["ci"] == "none" and checked and (checked["tests"] == "strict" or checked["layers"]):
        out.append(t("without_ci"))
    if "adversary" in team:
        vendor = {n: m.get("vendor") for n, m in catalog.of("agent").items()}
        builder = team.get("implementer", team["coordinator"])
        if vendor[team["adversary"]["engine"]] == vendor[builder["engine"]]:
            out.append(t("same_vendor"))
    return out


def schema(catalog: Catalog) -> dict:
    """The JSON Schema for editors, built from the catalog so it never falls behind."""

    def pieces(kind: str) -> dict:
        modules = catalog.of(kind)
        return {
            "oneOf": [
                {"type": "array", "items": {"enum": list(modules)}, "uniqueItems": True},
                {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {n: {"enum": m.versions} for n, m in modules.items()},
                },
            ]
        }

    def role(**extra) -> dict:
        engine = {"enum": list(catalog.of("agent"))}
        efforts = {"enum": list(dict.fromkeys(e for m in catalog.of("agent").values() for e in m.get("efforts", [])))}
        properties = {
            "engine": engine,
            "effort": efforts,
            "model": {"type": "string", "pattern": MODEL.pattern},
            **extra,
        }
        full = {"type": "object", "required": ["engine"], "additionalProperties": False, "properties": properties}
        return {"oneOf": [engine, full]}

    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "tzacol.json",
        "type": "object",
        "required": ["name"],
        "additionalProperties": False,
        "properties": {
            "$schema": {"type": "string"},
            "name": {"type": "string", "pattern": NAME.pattern},
            "project": {"enum": list(TYPES)},
            "languages": pieces("language"),
            "databases": pieces("database"),
            "tools": {"type": "array", "items": {"enum": list(catalog.of("tool"))}, "uniqueItems": True},
            "method": {"enum": list(catalog.of("method"))},
            "tdd": {"enum": list(TDD)},
            "architecture": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "structure": {"enum": list(STRUCTURES)},
                    "domain": {"enum": list(DOMAINS)},
                    "principles": {"type": "array", "items": {"enum": list(catalog.principles)}, "uniqueItems": True},
                    "layers": {
                        "type": "array",
                        "minItems": 2,
                        "items": {
                            "type": "array",
                            "minItems": 1,
                            "items": {"type": "string", "pattern": FOLDER.pattern},
                        },
                    },
                    "allowed": {"type": "array", "items": {"type": "string"}},
                },
            },
            "ports": {
                "type": "object",
                "additionalProperties": False,
                "patternProperties": {PORT_NAME.pattern: {"type": "integer", "minimum": 1, "maximum": 65535}},
            },
            "ci": {"enum": list(CI)},
            "sandbox": {
                "oneOf": [
                    {"type": "boolean"},
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "domains": {"type": "array", "items": {"type": "string", "pattern": DOMAIN.pattern}},
                            "outside": {"type": "array", "items": {"type": "string", "pattern": OUTSIDE.pattern}},
                        },
                    },
                ]
            },
            "team": {
                "type": "object",
                "required": ["coordinator"],
                "additionalProperties": False,
                "properties": {
                    "mode": {"enum": list(MODES)},
                    **{name: role() for name in ROLES},
                    "qa": role(tests={"enum": list(QA_TESTS)}),
                },
            },
        },
    }
