import json
import subprocess
import sys

import pytest

from tzacol.cli import main

HEXAGONAL = {"structure": "hexagonal"}


@pytest.fixture
def project_with(declare):
    """A repository with a first commit in main, and a branch to work on."""

    def make(**data):
        folder = declare(**{"languages": ["python", "node"], "tdd": "strict", **data})

        class Repo:
            path = folder

            def git(self, *args):
                identity = ("-c", "user.name=a", "-c", "user.email=a@b", "-c", "init.defaultBranch=main")
                subprocess.run(["git", *identity, *args], cwd=folder, check=True, capture_output=True)

            def write(self, name, text):
                (folder / name).parent.mkdir(parents=True, exist_ok=True)
                (folder / name).write_text(text)

            def commit(self, message="x"):
                self.git("add", "-A")
                self.git("commit", "-qm", message)

            def check(self, *args, code=0):
                script = str(folder / ".devcontainer/bin/tz-check")
                done = subprocess.run([sys.executable, script, *args], cwd=folder, capture_output=True, text=True)
                assert done.returncode == code, done.stdout + done.stderr
                return done.stdout + done.stderr

        assert main(["generate"]) == 0
        repo = Repo()
        repo.git("init", "-q")
        repo.write("src/shop/__init__.py", "")
        repo.write("src/shop/domain/order.py", "import decimal\n")
        repo.write("tests/test_order.py", "def test_a(): pass\n")
        repo.commit()
        repo.git("switch", "-qc", "work")
        return repo

    return make


# ---- tests


def test_code_without_tests_is_refused_and_with_them_it_is_not(project_with):
    repo = project_with()
    repo.write("src/shop/domain/order.py", "import decimal\nx = 1\n")
    assert "src/shop/domain/order.py" in repo.check(code=1)
    repo.write("tests/test_order.py", "def test_a(): pass\ndef test_b(): pass\n")
    repo.check()


@pytest.mark.parametrize("name", ["src/web/cart.test.ts", "src/web/__tests__/cart.ts", "src/shop/domain/order_test.py"])
def test_a_test_can_live_next_to_the_code(project_with, name):
    repo = project_with()
    repo.write("src/web/cart.ts", "export const a = 1\n")
    repo.check(code=1)
    repo.write(name, "x\n")
    repo.check()


def test_a_reason_in_a_commit_is_enough(project_with):
    repo = project_with()
    repo.write("src/shop/domain/order.py", "import decimal\nx = 1\n")
    repo.commit("fix: rename\n\nNo-tests:\n")
    repo.check(code=1)
    repo.git("commit", "-q", "--amend", "-m", "fix: rename\n\nNo-tests: only a constant that nothing reads yet")
    assert "only a constant" in repo.check()


def test_what_is_not_a_change_in_the_code(project_with):
    repo = project_with()
    repo.git("mv", "src/shop/domain/order.py", "src/shop/domain/purchase.py")
    repo.write("README.md", "hello\n")
    repo.write("vite.config.ts", "x\n")
    repo.write("node_modules/a/index.js", "x\n")
    repo.check()
    repo.write("src/shop/domain/purchase.py", "import decimal\nx = 1\n")
    repo.check(code=1)


def test_only_blanks_are_not_a_change(project_with):
    repo = project_with()
    repo.write("src/shop/domain/order.py", "\nimport   decimal\n\n")
    repo.check()


def test_the_tests_of_qa_do_not_count(project_with):
    repo = project_with()
    repo.write("src/shop/domain/order.py", "x = 1\n")
    repo.write("acceptance/i-01/acceptance_x.py", "x\n")
    repo.check(code=1)


def test_guided_only_reminds(project_with):
    repo = project_with(tdd="guided")
    repo.write("src/shop/domain/order.py", "x = 1\n")
    assert "note  the code changes and no test does" in repo.check()


# ---- architecture


def dependencies(repo, name, text):
    repo.write(name, text)
    repo.write("tests/test_order.py", f"# {text}")
    return repo


@pytest.mark.parametrize(
    ("name", "text", "said"),
    [
        ("src/shop/domain/a.py", "from shop.infrastructure import db\n", "domain imports adapters"),
        ("src/shop/domain/a.py", "from ..adapters.db import x\n", "domain imports adapters"),
        ("src/shop/domain/a.py", "from shop import adapters\n", "domain imports adapters"),
        ("src/shop/domain/a.py", "def f():\n    import shop.application.use\n", ":2  domain imports application"),
        ("src/shop/domain/a.py", "import sqlalchemy.orm\n", "depends on the package sqlalchemy"),
        ("src/shop/domain/a.py", "import sqlite3\n", "talks to the outside with sqlite3"),
        ("src/shop/application/a.py", "from shop.adapters import db\n", "application imports adapters"),
        ("web/domain/a.ts", "import { a } from '../infrastructure/db'\n", "domain imports adapters"),
        ("web/domain/a.ts", "import type {\n  A,\n  B,\n} from '@/adapters/db'\n", "domain imports adapters"),
        ("web/domain/a.ts", "const x = await import('web/adapters/db')\n", "domain imports adapters"),
        ("web/domain/a.js", "const { Pool } = require('pg')\n", "depends on the package pg"),
        ("web/domain/a.ts", "import x from '@scope/domain'\n", "depends on the package @scope/domain"),
        ("web/domain/a.ts", "import fs from 'node:fs/promises'\n", "talks to the outside with fs"),
        ("web/domain/a.ts", "export * from '../adapters'\n", "domain imports adapters"),
    ],
)
def test_a_layer_that_looks_outwards_is_refused(project_with, name, text, said):
    repo = dependencies(project_with(architecture=HEXAGONAL), name, text)
    assert said in repo.check(code=1)


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("src/shop/domain/a.py", "from __future__ import annotations\nimport datetime, enum\nfrom . import order\n"),
        ("src/shop/domain/a.py", "from shop.domain.order import x\nfrom billing.domain import y\n"),
        ("src/shop/adapters/a.py", "import sqlalchemy\nfrom shop.domain import order\n"),
        ("src/shop/application/a.py", "import pydantic\nfrom shop.domain import order\n"),
        ("src/shop/main.py", "from shop.adapters import db\n"),
        ("tests/domain/test_a.py", "from shop.adapters import db\n"),
        ("web/domain/a.ts", "import { b } from './b'\nimport { createHash } from 'node:crypto'\n"),
        ("web/domain/a.ts", "// import pg from 'pg'\n/*\nimport pg from 'pg'\n*/\nconst u = 'https://a.com'\n"),
    ],
)
def test_what_looks_inwards_is_fine(project_with, name, text):
    repo = project_with(architecture=HEXAGONAL)
    repo.write("src/billing/domain/x.py", "")
    dependencies(repo, name, text).check()


def test_what_was_already_there_does_not_stop_the_change(project_with):
    repo = project_with(architecture=HEXAGONAL)
    repo.write("src/shop/domain/old.py", "import requests\n")
    repo.write("tests/test_x.py", "x\n")
    repo.commit()
    repo.git("branch", "-f", "main")
    repo.write("src/shop/domain/new.py", "x = 1\n")
    repo.write("tests/test_x.py", "y\n")
    assert "1 more in files that did not change" in repo.check()
    assert "old.py:1" in repo.check("--all", code=1)


def test_packages_and_names_of_the_project(project_with):
    layers = [["core"], ["services"], ["io"]]
    repo = project_with(architecture={"structure": "clean", "layers": layers, "allowed": ["pydantic"]})
    dependencies(repo, "src/shop/core/a.py", "import pydantic\n").check()
    assert "core imports io" in dependencies(repo, "src/shop/core/a.py", "from shop.io import db\n").check(code=1)


def test_a_project_without_those_folders_is_told(project_with):
    repo = project_with(architecture={"structure": "clean", "layers": [["core"], ["io"]]})
    assert "no dependency was checked" in repo.check()


def test_a_change_of_the_rules_is_said(project_with, declare):
    repo = project_with(architecture=HEXAGONAL)
    declare(languages=["python", "node"], tdd="off", architecture=HEXAGONAL)
    main(["generate"])
    assert "review tzacol.json" in repo.check()


# ---- the manifest


def test_the_workflow_only_when_asked(declare, capsys):
    folder = declare(languages=["python"], tdd="strict")
    main(["generate"])
    assert not (folder / ".github").exists() and '"ci": "github"' in capsys.readouterr().out
    declare(languages=["python"], tdd="strict", ci="github")
    main(["generate"])
    text = (folder / ".github/workflows/tzacol.yml").read_text()
    assert "contents: read" in text and "tz-check --base" in text
    declare(languages=["python"], tdd="off")
    main(["generate"])
    assert not (folder / ".github/workflows/tzacol.yml").exists()
    assert not (folder / ".devcontainer/check.json").exists()
    declare(tdd="off", ci="github")
    main(["generate"])
    assert "nothing to check" in capsys.readouterr().out


@pytest.mark.parametrize(
    "architecture",
    [
        {"structure": "simple", "allowed": ["x"]},
        {"structure": "clean", "layers": [["a"]]},
        {"structure": "clean", "layers": "domain"},
        {"structure": "clean", "layers": [["a/b"], ["c"]]},
        {"structure": "clean", "layers": [[], []]},
        {"structure": "clean", "allowed": "x"},
    ],
)
def test_layers_that_make_no_sense(declare, architecture, capsys):
    declare(architecture=architecture)
    assert main(["check"]) == 2 and "architecture" in capsys.readouterr().err


def test_the_layers_reach_the_rules(declare):
    folder = declare(languages=["python"], architecture=HEXAGONAL)
    main(["generate"])
    text = (folder / ".devcontainer/RULES.md").read_text()
    assert "from the inside out: `domain`" in text and "Run `tz-check`" in text
    assert json.loads((folder / ".devcontainer/check.json").read_text())["layers"][0] == ["domain"]


def test_running_it_leaves_nothing_behind(project_with):
    repo = project_with()
    repo.check()
    assert repo.check().strip().endswith(": 0")


# ---- the other languages


@pytest.fixture
def compiled(project_with):
    """A project with the three of them, each with its own way of naming what is its own."""
    repo = project_with(languages=["java", "go", "dotnet"], architecture=HEXAGONAL, tdd="off")
    repo.write("java/src/main/java/com/acme/shop/infrastructure/Db.java", "package com.acme.shop.infrastructure;\n")
    repo.write("go/go.mod", "module github.com/acme/shop\n\ngo 1.27\n")
    repo.write("go/internal/adapters/db.go", "package adapters\n")
    repo.write("net/Shop.Infrastructure/Db.cs", "namespace Shop.Infrastructure;\n")
    repo.commit()
    repo.git("branch", "-f", "main")
    return repo


JAVA, GO, NET = "java/src/main/java/com/acme/shop/domain/A.java", "go/internal/domain/a.go", "net/Shop.Domain/A.cs"


@pytest.mark.parametrize(
    ("name", "text", "said"),
    [
        (
            JAVA,
            "package com.acme.shop.domain;\nimport com.acme.shop.infrastructure.Db;\n",
            ":2  domain imports adapters",
        ),
        (JAVA, "import static com.acme.shop.infrastructure.Db.open;\n", "domain imports adapters"),
        (JAVA, "import org.springframework.stereotype.Service;\n", "package org.springframework.stereotype"),
        (JAVA, "import jakarta.persistence.Entity;\n", "package jakarta.persistence"),
        (JAVA, "import java.sql.Connection;\n", "talks to the outside with java.sql"),
        (GO, 'package domain\n\nimport "github.com/acme/shop/internal/adapters"\n', ":3  domain imports adapters"),
        (
            GO,
            'import (\n\t"fmt"\n\tpq "github.com/lib/pq/x"\n)\n',
            ":3  domain depends on the package github.com/lib/pq",
        ),
        (GO, 'import (\n\t// a note\n\t"net/http"\n)\n', "talks to the outside with net"),
        (NET, "using Shop.Infrastructure;\nnamespace Shop.Domain;\n", "domain imports adapters"),
        (NET, "global using Db = Shop.Infrastructure.Db;\n", "domain imports adapters"),
        (NET, "using Microsoft.EntityFrameworkCore;\n", "package Microsoft.EntityFrameworkCore"),
        (NET, "using System.Data.Common;\n", "talks to the outside with System.Data"),
    ],
)
def test_the_layers_of_compiled_languages(compiled, name, text, said):
    compiled.write(name, text)
    assert said in compiled.check(code=1)


@pytest.mark.parametrize(
    ("name", "text"),
    [
        (JAVA, "import java.util.List;\n// import org.x.Y;\nimport com.acme.shop.domain.Order;\n"),
        (JAVA.replace("domain", "infrastructure"), "import org.springframework.X;\nimport com.acme.shop.domain.A;\n"),
        (JAVA.replace("src/main", "src/test"), "import org.junit.jupiter.api.Test;\n"),
        (GO, 'import (\n\t"errors"\n\t"strings"\n\n\t"github.com/acme/shop/internal/domain/money"\n)\n'),
        (GO.replace("a.go", "a_test.go"), 'import "github.com/stretchr/testify"\n'),
        (NET, "using System.Collections.Generic;\nclass A { void F() { using var x = Open(); } }\n"),
        ("net/Shop.Domain.Tests/ATests.cs", "using Xunit;\n"),
    ],
)
def test_what_compiled_languages_may_do(compiled, name, text):
    compiled.write(name, text)
    compiled.check()


@pytest.mark.parametrize(
    "name", ["java/src/test/java/com/acme/ATest.java", "go/internal/domain/a_test.go", "net/Shop.Tests/X.cs"]
)
def test_where_compiled_languages_keep_their_tests(project_with, name):
    repo = project_with(languages=["java", "go", "dotnet"])
    repo.write("go/internal/domain/a.go", "package domain\n")
    repo.check(code=1)
    repo.write(name, "x\n")
    repo.check()
