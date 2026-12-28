import contextlib
import http.server
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request

import pytest
from conftest import ROOT

from tzacol import host
from tzacol.cli import main

COMPOSE, DEVCONTAINER = ".devcontainer/docker-compose.yml", ".devcontainer/devcontainer.json"


def here(folder):
    return host.read(folder / ".devcontainer/.env")


def test_a_port_opens_on_this_computer_only(declare, capsys):
    folder = declare(ports={"web": 5173, "admin-api": 8000})
    main(["generate"])
    text = (folder / COMPOSE).read_text()
    assert '"${APP_WEB_ADDRESS:-127.0.0.1}:${APP_WEB_PORT:-5173}:42000"' in text
    assert "APP_ADMIN_API_PORT:-8000}:42001" in text and "web:42000:5173,admin-api:42001:8000" in text
    assert here(folder)["APP_WEB_ADDRESS"] == "127.0.0.1"
    assert (folder / ".devcontainer/bin/tz-ports").exists() and "- `web`: 5173" in (
        folder / ".devcontainer/RULES.md"
    ).read_text()
    assert json.loads((folder / DEVCONTAINER).read_text())["portsAttributes"]["5173"]["onAutoForward"] == "ignore"
    capsys.readouterr()
    main(["ports"])
    assert capsys.readouterr().out == "  web: http://localhost:5173\n  admin-api: http://localhost:8000\n"


def test_without_ports_nothing_is_added(declare):
    folder = declare()
    main(["generate"])
    assert "sleep infinity" in (folder / COMPOSE).read_text()
    assert not (folder / ".devcontainer/bin/tz-ports").exists()


def test_a_busy_port_moves_and_then_stays(declare, monkeypatch):
    folder = declare(ports={"web": 5432, "api": 5433}, databases=["postgresql"])
    monkeypatch.setenv("TZACOL_USED_PORTS", "5433")
    main(["generate"])
    chosen = {k: v for k, v in here(folder).items() if k.endswith("_PORT")}
    assert chosen == {"POSTGRESQL_PORT": "5432", "APP_WEB_PORT": "5434", "APP_API_PORT": "5435"}
    monkeypatch.setenv("TZACOL_USED_PORTS", "5434,5435")  # our own, while the environment runs
    main(["generate"])
    assert {k: v for k, v in here(folder).items() if k.endswith("_PORT")} == chosen


def test_lan_opens_what_it_names_until_the_next_up(declare, capsys, monkeypatch):
    folder = declare(ports={"web": 5173, "api": 8000}, databases=["postgresql"])
    assert main(["generate", "--lan=web"]) == 0
    assert (here(folder)["APP_WEB_ADDRESS"], here(folder)["APP_API_ADDRESS"]) == ("0.0.0.0", "127.0.0.1")
    assert "127.0.0.1:${POSTGRESQL_PORT" in (folder / COMPOSE).read_text()
    monkeypatch.setenv("TZACOL_LAN_IP", "192.168.1.5")
    capsys.readouterr()
    main(["ports"])
    said = capsys.readouterr().out
    assert "http://192.168.1.5:5173" in said and "192.168.1.5:8000" not in said and "no password" in said
    main(["generate"])
    assert here(folder)["APP_WEB_ADDRESS"] == "127.0.0.1"


def test_lan_says_what_it_needs(declare, capsys):
    folder = declare(ports={"web": 5173, "api": 8000})
    for wanted in ("--lan=", "--lan=web,db"):
        assert main(["generate", wanted]) == 2
        assert "web, api" in capsys.readouterr().err
    assert not (folder / ".devcontainer").exists()
    assert main(["generate", "--lan=web api"]) == 0 and here(folder)["APP_API_ADDRESS"] == "0.0.0.0"
    declare(ports={"web": 5173})
    assert main(["generate", "--lan="]) == 0 and here(folder)["APP_WEB_ADDRESS"] == "0.0.0.0"
    declare()
    assert main(["generate", "--lan="]) == 2 and '{"web": 5173}' in capsys.readouterr().err


@pytest.mark.parametrize(
    "ports", [{"Web": 1}, {"web": 0}, {"web": 70000}, {"web": "80"}, {"web": True}, {"a": 1, "b": 1}, [80]]
)
def test_what_is_not_a_port(declare, ports, capsys):
    declare(ports=ports)
    assert main(["check"]) == 2 and "ports" in capsys.readouterr().err


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def has_ipv6():
    try:
        with socket.socket(socket.AF_INET6) as probe:
            probe.bind(("::1", 0))
        return True
    except OSError:
        return False


@pytest.mark.parametrize(
    "family", ["127.0.0.1", pytest.param("::1", marks=pytest.mark.skipif(not has_ipv6(), reason="no IPv6 here"))]
)
def test_the_forwarder_reaches_what_listens_on_localhost(family):
    class Echo(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["content-length"]))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body[::-1])

        def log_message(self, *_):
            pass

    class Server(http.server.ThreadingHTTPServer):
        address_family = socket.AF_INET6 if ":" in family else socket.AF_INET

    arrives, port = free_port(), free_port()
    env = {**os.environ, "TZ_PORTS": f"web:{arrives}:{port}", "TZ_PORTS_HOST": "127.0.0.1"}
    script = str(ROOT / "template/bin/tz-ports")
    with subprocess.Popen([sys.executable, script], env=env, stderr=subprocess.PIPE, text=True) as forwarder:
        try:
            assert "web" in forwarder.stderr.readline()
            url = f"http://127.0.0.1:{arrives}/"
            with contextlib.suppress(OSError), urllib.request.urlopen(url, b"x", timeout=5):
                pytest.fail("something answered before the project did")
            server = Server((family, port), Echo)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            time.sleep(0.1)
            body = os.urandom(3_000_000)
            with urllib.request.urlopen(url, body, timeout=20) as answer:
                assert answer.read() == body[::-1]
            server.shutdown()
        finally:
            forwarder.terminate()
