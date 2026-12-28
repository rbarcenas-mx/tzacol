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
  # shellcheck disable=SC2016
  sql() { inside sh -c 'psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -qAtc "$1"' sh "$1"; }
  version() { sed "s/\"postgresql\": \"[0-9]*\"/\"postgresql\": \"$1\"/" tzacol.json > "$work/new" && cp "$work/new" tzacol.json; }
  step "another version of PostgreSQL does not start empty by surprise"
  sql "create table note (text text); insert into note values ('from 18')"
  version 17
  code=0
  "$root/tzacol.sh" up || code=$?
  [ "$code" = 4 ]
  "$root/tzacol.sh" up --empty > /dev/null
  [ "$(sql 'show server_version_num' | cut -c1-2)" = 17 ]
  step "a copy of 17 goes into 18, and the one from before comes back"
  sql "create role reader; create table note (text text); insert into note values ('from 17'); grant select on note to reader"
  "$root/tzacol.sh" backup
  version 18
  "$root/tzacol.sh" up > /dev/null
  [ "$(sql 'select text from note')" = "from 18" ]
  "$root/tzacol.sh" restore latest --yes
  [ "$(sql "select text || has_table_privilege('reader', 'note', 'select') from note")" = "from 17true" ]
  "$root/tzacol.sh" restore "$("$root/tzacol.sh" backup list | grep -o '[0-9-]*-before-restore')" --yes
  [ "$(sql 'select text from note')" = "from 18" ]
  if inside touch /backup/databases/x 2> /dev/null; then echo "the container can write in the copies" >&2; exit 1; fi
fi
if grep -q '^  mongodb:' .devcontainer/docker-compose.yml; then
  step "MySQL, MariaDB and MongoDB answer, and the user of the project can write"
  # shellcheck disable=SC2016  # the variables are the container's
  inside sh -euc '
    for host in mysql mariadb; do
      mysql -h "$host" -uapp -papp app -Ne "create table t (a int); insert into t values (7); select concat(a, \" on \", version()) from t"
      mysqldump -h "$host" -uapp -papp --no-tablespaces app > /dev/null
    done
    mongosh --quiet "$MONGODB_URL" --eval "db.t.insertOne({ a: 7 }); print(db.t.countDocuments() + \" document on \" + db.version())"
  ' | tee "$work/answers"
  for answer in "7 on 9.7" "7 on 12.3" "1 document on 9.0"; do grep -qF "$answer" "$work/answers"; done
  step "the copies of MySQL, MariaDB and MongoDB come back"
  "$root/tzacol.sh" backup
  # shellcheck disable=SC2016
  look() {
    inside sh -euc '
      for host in mysql mariadb; do mysql -h "$host" -uapp -papp app -Ne "$1"; done
      mongosh --quiet "$MONGODB_URL" --eval "$2"
    ' sh "$@"
  }
  look "delete from t; create table extra (a int)" "db.t.deleteMany({}); db.extra.insertOne({}); 0" > /dev/null
  "$root/tzacol.sh" restore latest --yes
  look "select count(*) from t; show tables" "print(db.t.countDocuments(), db.getCollectionNames())" | tee "$work/back"
  [ "$(tr -d ' \n' < "$work/back")" = "1t1t1['t']" ]
fi
if grep -q '"dotnet"' tzacol.json; then
  step "Java, Go and .NET compile and run"
  inside bash -euc '
    cd "$(mktemp -d)"
    mkdir java go net
    echo "void main() { IO.println(\"hello from Java\"); }" > java/Hello.java
    java java/Hello.java
    printf "module example.com/hello\n\ngo 1.27\n" > go/go.mod
    printf "package main\n\nimport \"fmt\"\n\nfunc main() { fmt.Println(\"hello from Go\") }\n" > go/main.go
    (cd go && go vet . && go run -race .)
    (cd net && dotnet new console > /dev/null && dotnet run)
  ' | tee "$work/hello"
  [ "$(grep -c "^hello from\|^Hello, World" "$work/hello")" = 3 ]
  step "Maven brings what a project needs"
  mkdir -p src/main/java && echo "class App {}" > src/main/java/App.java
  cat > pom.xml <<'POM'
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId><artifactId>app</artifactId><version>1</version>
  <properties><maven.compiler.release>25</maven.compiler.release><project.build.sourceEncoding>UTF-8</project.build.sourceEncoding></properties>
</project>
POM
  inside mvn -B -q package
  [ -f target/app-1.jar ]
fi
if grep -q 'TZ_PORTS:' .devcontainer/docker-compose.yml; then
  step "what listens on localhost inside is seen from this computer, and from the network only with --lan"
  port="$(sed -n 's/^APP_API_PORT="\(.*\)"$/\1/p' .devcontainer/.env)"
  address="$(ip -4 route get 1.1.1.1 | sed -n 's/.* src \([0-9.]*\).*/\1/p')"
  serve() {
    docker compose -f .devcontainer/docker-compose.yml exec -T -d -w /state/in app python3 -m http.server 8000 --bind 127.0.0.1
    for _ in $(seq 20); do
      if curl -fsS -o /dev/null "http://localhost:$port/" 2>/dev/null; then return; fi
      sleep 0.5
    done
    echo "nothing answers on localhost:$port" >&2; exit 1
  }
  serve
  if curl -fsS -m 3 -o /dev/null "http://$address:$port/" 2>/dev/null; then echo "it was already open to the network" >&2; exit 1; fi
  grep -q "http://$address:$port" <<< "$("$root/tzacol.sh" up --lan api)"
  serve
  curl -fsS -o /dev/null "http://$address:$port/"
  "$root/tzacol.sh" up > /dev/null
  serve
  if curl -fsS -m 3 -o /dev/null "http://$address:$port/" 2>/dev/null; then echo "it stayed open to the network" >&2; exit 1; fi
  inside pkill -f http.server || true
  inside pkill -x python3 || true
  sleep 2
  serve
fi
if [ -f .github/workflows/tzacol.yml ]; then
  step "tz-check, inside and the way the workflow runs it"
  git init -q -b main && git add -A && git -c user.name=a -c user.email=a@b commit -qm first
  inside tz-check
  mkdir -p src/shop/domain && echo "import sqlalchemy" > src/shop/domain/order.py
  for how in "inside tz-check" "python3 .devcontainer/bin/tz-check --base main"; do
    code=0
    said="$($how)" || code=$?
    if [ "$code" != 1 ] || ! grep -q "depends on the package sqlalchemy" <<< "$said"; then echo "$how: $code, $said" >&2; exit 1; fi
  done
fi
if [ -f .devcontainer/agents/agents.json ]; then
  step "the roles of the team"
  app="$(docker compose -f .devcontainer/docker-compose.yml ps -q app)"
  docker cp "$root/tests/containers/fake_api.py" "$app:/tmp/fake_api.py"
  docker cp "$root/tests/containers/team.sh" "$app:/tmp/team.sh"
  inside bash /tmp/team.sh
fi
printf '\n%s works.\n' "$example"
