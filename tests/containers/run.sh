#!/usr/bin/env bash
# Builds and starts one example for real, the way a person would, and checks it.
# Usage: tests/containers/run.sh <example>
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
example="${1:?which example?}"
work="$(mktemp -d)"
project="$work/$example"
bridge="$work/$example-bridge"
mkdir "$project"
cp "$root/examples/$example/tzacol.json" "$project/"
cd "$project"
finish() { docker compose -f "$project/.devcontainer/docker-compose.yml" down -v --rmi local >/dev/null 2>&1 || true; }
trap finish EXIT
step() { printf '\n== %s\n' "$1"; }
inside() { docker compose -f .devcontainer/docker-compose.yml exec -T app "$@"; }
state() { find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum; }

step "up"
"$root/tzacol.sh" up
step "a second up changes nothing"
before="$(state)"
"$root/tzacol.sh" up
[ "$before" = "$(state)" ] || { echo "the second up changed files" >&2; exit 1; }
step "the bridge, both ways"
echo "a note" > note.txt
"$root/tzacol.sh" bridge send "Read this" --ask "Say what the note says" note.txt
grep -q "Say what the note says" <<< "$(inside tz-bridge read 1)"
[ "$(inside cat /state/in/0001-read-this/note.txt)" = "a note" ]
inside tz-bridge reply 1 --note "It says: a note"
grep -q "It says: a note" <<< "$("$root/tzacol.sh" bridge read 1)"
if inside touch /state/in/x 2>/dev/null; then echo "the container can write in /state/in" >&2; exit 1; fi
inside tz-bridge status
[ -f "$bridge/out/STATUS.md" ]
step "files keep their owner"
inside touch /workspace/made-inside
[ "$(stat -c %u made-inside)" = "$(id -u)" ]
step "data survives down"
inside sh -c 'echo kept > /backup/kept'
"$root/tzacol.sh" down
"$root/tzacol.sh" up >/dev/null
[ "$(inside cat /backup/kept)" = kept ]
if grep -q '^  postgresql:' .devcontainer/docker-compose.yml; then
  step "PostgreSQL and Redis answer"
  # shellcheck disable=SC2016  # the variables are the container's
  [ "$(inside sh -c 'psql "$DATABASE_URL" -Atc "select 1"')" = 1 ]
  # shellcheck disable=SC2016
  [ "$(inside sh -c 'redis-cli -u "$REDIS_URL" ping')" = PONG ]
fi
if [ -f .devcontainer/adversary/adversary.json ]; then
  step "the roles of the team"
  app="$(docker compose -f .devcontainer/docker-compose.yml ps -q app)"
  docker cp "$root/tests/containers/fake_api.py" "$app:/tmp/fake_api.py"
  docker cp "$root/tests/containers/team.sh" "$app:/tmp/team.sh"
  inside bash /tmp/team.sh
fi
printf '\n%s works.\n' "$example"
