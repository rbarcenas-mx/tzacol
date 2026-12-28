import io
import json

import pytest

from tzacol.cli import main


@pytest.fixture
def copies(declare, tmp_path, monkeypatch):
    declare(databases={"postgresql": "18", "mysql": "9.7", "redis": "8"})
    assert main(["generate"]) == 0
    folder = tmp_path / "databases"
    folder.mkdir()
    monkeypatch.setenv("TZACOL_COPIES", str(folder))

    def copy(name, **databases):
        (folder / name).mkdir()
        (folder / name / "copy.json").write_text(json.dumps({"databases": databases}))

    copy("2026-12-01-100000", postgresql="17")
    copy("2026-12-02-100000", postgresql="18", mysql="9.7")
    copy("2026-12-02-110000-before-restore", postgresql="18")
    (folder / "2026-12-03-100000").mkdir()  # it was never finished
    (folder / "something of the person").mkdir()
    copy.folder = folder
    return copy


def choose(capsys, *arguments):
    capsys.readouterr()
    code = main(["copies", "choose", *arguments])
    said = capsys.readouterr()
    return code, said.out.split(), said.err


def test_what_is_copied(copies, capsys):
    capsys.readouterr()
    assert main(["copies", "databases"]) == 0
    assert capsys.readouterr().out.split() == ["mysql", "postgresql"]  # Redis is a cache


def test_a_copy_counts_when_it_is_finished(copies, capsys):
    main(["copies", "list"])
    assert "2026-12-03" not in capsys.readouterr().out
    (copies.folder / "2026-12-03-100000" / "postgresql").mkdir()
    assert main(["copies", "note", "2026-12-03-100000"]) == 0
    note = json.loads((copies.folder / "2026-12-03-100000" / "copy.json").read_text())
    assert note == {"databases": {"postgresql": "18"}}
    assert choose(capsys, "latest", "--yes")[1] == ["2026-12-03-100000", "postgresql"]


@pytest.mark.parametrize(
    ("wanted", "chosen"),
    [
        ("latest", ["2026-12-02-100000", "postgresql", "mysql"]),
        ("2026-12-01", ["2026-12-01-100000", "postgresql"]),
        ("2026-12-02-110000-before-restore", ["2026-12-02-110000-before-restore", "postgresql"]),
        ("2026-12-02", None),
        ("2025", None),
        ("", None),
    ],
)
def test_which_copy(copies, capsys, wanted, chosen):
    code, out, err = choose(capsys, wanted, "--yes")
    assert (code, out) == ((0, chosen) if chosen else (2, []))
    assert chosen or "2026-12-02-100000" in err


def test_nothing_is_restored_without_a_yes(copies, capsys, monkeypatch):
    for answer, code in (("\n", 1), ("n\n", 1), ("", 130), ("y\n", 0)):
        monkeypatch.setattr("sys.stdin", io.StringIO(answer))
        got, out, err = choose(capsys, "latest")
        assert got == code and bool(out) == (code == 0) and "Continue?" in err


def test_an_older_version_does_not_read_a_newer_copy(copies, capsys):
    copies("2026-12-05-100000", mysql="10.1")
    code, out, err = choose(capsys, "latest", "--yes")
    assert (code, out) == (2, []) and "10.1" in err


def test_a_copy_of_another_database(copies, capsys):
    copies("2026-12-06-100000", mongodb="9.0")
    assert "mongodb 9.0" in choose(capsys, "latest", "--yes")[2]


def test_a_new_version_does_not_start_empty_by_surprise(declare, capsys, monkeypatch):
    folder = declare(databases={"postgresql": "18"})
    compose = folder / ".devcontainer/docker-compose.yml"
    monkeypatch.setenv(
        "TZACOL_VOLUMES",
        "other-tzacol_postgresql-16-data,my-app-tzacol_postgresql-data,my-app-tzacol_postgresql-17-data",
    )
    assert main(["generate"]) == 4 and not compose.exists()
    said = capsys.readouterr().err
    assert "version 17" in said and "tzacol up --empty" in said
    assert main(["generate", "--empty"]) == 0 and "postgresql-18-data:" in compose.read_text()
    monkeypatch.setenv("TZACOL_VOLUMES", "my-app-tzacol_postgresql-17-data,my-app-tzacol_postgresql-18-data")
    assert main(["generate"]) == 0


def test_the_agent_only_reads_the_copies(declare):
    folder = declare(databases={"postgresql": "18"})
    main(["generate"])
    text = (folder / ".devcontainer/docker-compose.yml").read_text()
    assert "target: /backup/databases\n        read_only: true" in text
    declare(databases={"redis": "8"})
    main(["generate"])
    assert "/backup/databases" not in (folder / ".devcontainer/docker-compose.yml").read_text()
