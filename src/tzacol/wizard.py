"""The questions. The quick path asks five; --advanced asks everything. Both end with a summary to correct."""

from collections.abc import Callable

from tzacol.catalog import Catalog
from tzacol.i18n import t
from tzacol.manifest import CI, DOMAINS, MODES, PORT_NAME, PRESETS, QA_TESTS, STRUCTURES, TDD, TYPES

QUICK = ("languages", "databases", "ai", "method", "project")


class Wizard:
    def __init__(self, catalog: Catalog, name: str, found: dict, ask: Callable[[str], str] = input, say=print):
        self.catalog, self.name, self.found, self.ask, self.say = catalog, name, found, ask, say
        self.versions = {**found["languages"], **found["databases"]}
        self.state: dict = {
            "languages": list(found["languages"]),
            "databases": list(found["databases"]),
            "ai": ["claude"],
            "method": "none",
            "project": "product",
            "tools": [n for n, m in catalog.of("tool").items() if m.get("recommended")],
            "principles": ["kiss", "yagni"],
            "ports": {},
            "sandbox": "no",
            "ci": "none",
        }

    def able(self, role: str) -> list[str]:
        """The agents available that can take a role today, or all of them when none can."""
        ai = self.state["ai"]
        return [a for a in ai if role in self.catalog.of("agent")[a].get("roles", [])] or ai

    # ---- what was not answered follows from the project type and the AI available
    def value(self, key: str):
        if key in self.state:
            return self.state[key]
        preset = PRESETS[self.state["project"]]
        ai = self.state["ai"]
        if key == "structure" and self.found["code"]:
            return "existing"
        if key in ("tdd", "structure", "domain"):
            return preset[key]
        if key == "mode":
            leads = "coordinator" in self.catalog.of("agent")[self.value("coordinator")].get("roles", [])
            if self.state["project"] == "prototype" or not leads:
                return "solo"
            return "team-review" if len(ai) > 1 else "team"
        if key == "coordinator":
            return self.able(key)[0]
        if key == "implementer":
            return self.value("coordinator")
        if key == "adversary":
            return next((a for a in self.able(key) if a != self.value("implementer")), self.able(key)[0])
        if key == "qa":
            return preset["qa"] if self.value("mode") != "solo" and preset["qa"] else "no"
        raise KeyError(key)

    def keys(self) -> list[str]:
        """The rows of the summary: the roles appear only when they exist."""
        rows = [
            "languages",
            "databases",
            "tools",
            "ai",
            "method",
            "project",
            "tdd",
            "structure",
            "domain",
            "principles",
        ]
        if self.state["ai"]:
            rows += ["mode", "coordinator"]
            if self.value("mode") != "solo":
                rows += ["implementer", "qa"]
            if self.value("mode") == "team-review":
                rows += ["adversary"]
        can = any("sandbox" in self.catalog.of("agent")[a].get("policies", {}) for a in self.state["ai"])
        return [*rows, "ports", *(["sandbox"] if can else []), "ci"]

    # ---- asking
    def options(self, key: str) -> dict[str, str]:
        kinds = {"languages": "language", "databases": "database", "tools": "tool", "ai": "agent"}
        if key in kinds:
            return {n: m.title for n, m in self.catalog.of(kinds[key]).items()}
        if key == "principles":
            return {n: text.split(":")[0] for n, text in self.catalog.principles.items()}
        if key in ("coordinator", "implementer", "adversary"):
            return {n: self.catalog.of("agent")[n].title for n in self.state["ai"]}
        fixed = {
            "method": self.catalog.of("method"),
            "project": TYPES,
            "tdd": TDD,
            "structure": STRUCTURES,
            "domain": DOMAINS,
            "mode": MODES,
            "qa": ("no", *QA_TESTS),
            "sandbox": ("no", "yes"),
            "ci": CI,
        }
        return {n: t(f"option_{key}_{n}") for n in fixed[key]}

    def ask_ports(self) -> None:
        default = self.shown("ports") if self.state["ports"] else "0"
        while True:
            answer = self.ask("\n" + t("ask_ports", default=default)).strip() or default
            pairs = [p.partition("=") for p in answer.replace(" ", ",").split(",") if p] if answer != "0" else []
            if all(PORT_NAME.match(n) and p.isdigit() and 1 <= int(p) <= 65535 for n, _, p in pairs):
                self.state["ports"] = {n: int(p) for n, _, p in pairs}
                return

    def question(self, key: str) -> None:
        if key == "ports":
            return self.ask_ports()
        options = self.options(key)
        names = list(options)
        many = isinstance(self.value(key), list)
        current = self.value(key) if many else [self.value(key)]
        self.say("\n" + t(f"ask_{key}"))
        for number, name in enumerate(names, 1):
            self.say(f"  {number}) {'*' if name in current else ' '} {options[name]}")
        default = ",".join(str(names.index(n) + 1) for n in current) or "0"
        while True:
            answer = self.ask(t("prompt_many" if many else "prompt_one", default=default)).strip() or default
            picked = [p for p in answer.replace(" ", ",").split(",") if p]
            if many and picked == ["0"]:
                self.state[key] = []
                break
            valid = all(p.isdigit() and 1 <= int(p) <= len(names) for p in picked)
            if valid and picked and (many or len(picked) == 1):
                chosen = [names[int(p) - 1] for p in dict.fromkeys(picked)]
                self.state[key] = chosen if many else chosen[0]
                break
            self.say(t("prompt_invalid", max=len(names)))
        if key == "ai":  # roles that point to an agent no longer available go back to their default
            for role in ("coordinator", "implementer", "adversary"):
                if self.state.get(role) not in self.state["ai"]:
                    self.state.pop(role, None)

    def ask_versions(self) -> None:
        for kind, key in (("language", "languages"), ("database", "databases")):
            for name in self.state[key]:
                module = self.catalog.of(kind)[name]
                if len(module.versions) < 2:
                    continue
                default = self.versions.get(name, module.get("default"))
                while True:
                    text = t("ask_version", name=module.title, versions=", ".join(module.versions), default=default)
                    answer = self.ask(text).strip() or default
                    if answer in module.versions:
                        self.versions[name] = answer
                        break

    def shown(self, key: str) -> str:
        value = self.value(key)
        if key == "ports":
            return ", ".join(f"{n}={p}" for n, p in value.items()) or t("nothing")
        options = self.options(key)
        if isinstance(value, list):
            return ", ".join(f"{options[v]} {self.versions.get(v, '')}".strip() for v in value) or t("nothing")
        return options[value]

    def run(self, advanced: bool = False) -> dict:
        for key in QUICK:
            self.question(key)
        if advanced:
            self.ask_versions()
            for key in ("tools", "tdd", "structure", "domain", "principles", "mode"):
                if key != "mode" or self.state["ai"]:
                    self.question(key)
            for key in ("coordinator", "implementer", "qa", "adversary"):
                if key in self.keys():
                    self.question(key)
            self.question("ports")
            if "sandbox" in self.keys():
                self.question("sandbox")
            self.question("ci")
        while True:
            rows = self.keys()
            self.say("\n" + t("summary"))
            for number, key in enumerate(rows, 1):
                self.say(f"  {number:>2}) {t(f'row_{key}'):<24} {self.shown(key)}")
            answer = self.ask(t("prompt_summary")).strip()
            if not answer:
                return self.manifest()
            if answer.isdigit() and 1 <= int(answer) <= len(rows):
                self.question(rows[int(answer) - 1])
            else:
                self.say(t("prompt_invalid", max=len(rows)))

    def manifest(self) -> dict:
        """Everything explicit, so reading the file is enough to know what the project uses."""

        def versioned(key: str, kind: str) -> dict:
            return {n: self.versions.get(n) or self.catalog.of(kind)[n].get("default") for n in self.state[key]}

        data = {
            "name": self.name,
            "project": self.value("project"),
            "languages": versioned("languages", "language"),
            "databases": versioned("databases", "database"),
            "tools": self.value("tools"),
            "method": self.value("method"),
            "tdd": self.value("tdd"),
            "architecture": {k: self.value(k) for k in ("structure", "domain", "principles")},
        }
        if self.state["ports"]:
            data["ports"] = self.state["ports"]
        if "sandbox" in self.keys() and self.state["sandbox"] == "yes":
            data["sandbox"] = True
        if self.state["ci"] != "none":
            data["ci"] = self.state["ci"]
        if self.state["ai"]:
            team = {"mode": self.value("mode"), "coordinator": self.value("coordinator")}
            for role in ("implementer", "adversary"):
                if role in self.keys():
                    team[role] = self.value(role)
            if "qa" in self.keys() and self.value("qa") != "no":
                team["qa"] = {"engine": self.value("implementer"), "tests": self.value("qa")}
            data["team"] = team
        return data
