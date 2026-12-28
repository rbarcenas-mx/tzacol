#!/usr/bin/env bash
# Tzacol launcher for macOS, Linux and WSL2. It only needs Docker: the generator runs in a container that sees this
# project and nothing else, and this script starts the environment. Works with the Bash 3.2 that macOS includes.
set -euo pipefail

usage() {
  cat <<'USAGE'
Usage: tzacol <command>     (run it inside your project)

  init [--advanced]         asks about the project and writes tzacol.json
       [--yes]              writes it with what it detects, without asking
  check                     says what would be generated, without writing
  up [--overwrite]          generates what is missing, builds and starts the environment
     [--lan [NAMES]]        opens ports of the project to your network, until the next up without it
     [--bridge FOLDER]      where the bridge lives on this computer (remembered)
     [--ca FILE]            adds a company root certificate (.crt, PEM)
     [--empty]              starts the new version of a database without the data of the previous one
  upgrade                   the same as up, after updating Tzacol
  shell                     opens a terminal inside
  down                      stops the environment; data stays
  backup                    saves a copy of the databases in the bridge
  backup list               the copies there are
  restore NAME|latest       puts one back, after saving what there is now [--yes]
  bridge list|read|send|reply ...
                            messages with the agent inside the container
  version

Language of the questions: TZACOL_LANG=es or en.
USAGE
}

fail() { echo "tzacol: $*" >&2; exit 1; }

source_path="${BASH_SOURCE[0]}"
while [ -L "$source_path" ]; do
  link="$(readlink "$source_path")"
  case "$link" in /*) source_path="$link" ;; *) source_path="$(dirname "$source_path")/$link" ;; esac
done
TZACOL_ROOT="$(cd "$(dirname "$source_path")" && pwd -P)"
PROJECT="$(pwd -P)"
VERSION="$(tr -d '[:space:]' < "$TZACOL_ROOT/VERSION")"
IMAGE="tzacol:$VERSION"
COMPOSE_FILE="$PROJECT/.devcontainer/docker-compose.yml"
ENV_FILE="$PROJECT/.devcontainer/.env"

language() {
  local wanted="${TZACOL_LANG:-${LC_ALL:-${LC_MESSAGES:-${LANG:-en}}}}"
  case "$wanted" in es*) echo es ;; *) echo en ;; esac
}

need_docker() {
  command -v docker >/dev/null 2>&1 || fail "Docker is not installed. See https://docs.docker.com/get-started/get-docker/"
  docker info >/dev/null 2>&1 || fail "Docker is not answering. Start Docker and try again."
  docker compose version >/dev/null 2>&1 || fail "Docker Compose is missing (docker compose version)."
}

need_image() {
  # The image carries a fingerprint of its sources, so an update of Tzacol always rebuilds it.
  local want have
  want="$(cd "$TZACOL_ROOT" && find VERSION generator src catalog template -type f ! -name '*.pyc' -print | LC_ALL=C sort \
    | while IFS= read -r file; do cksum "$file"; done | cksum | cut -d' ' -f1)"
  have="$(docker image inspect --format '{{index .Config.Labels "tzacol.sources"}}' "$IMAGE" 2>/dev/null || true)"
  if [ "$want" != "$have" ]; then
    echo "Preparing Tzacol $VERSION..." >&2
    docker build -q -t "$IMAGE" --label "tzacol.sources=$want" -f "$TZACOL_ROOT/generator/Dockerfile" "$TZACOL_ROOT" >/dev/null
  fi
}

used_ports() {
  if command -v ss >/dev/null 2>&1; then ss -Htln 2>/dev/null | awk '{print $4}'
  elif command -v lsof >/dev/null 2>&1; then lsof -nP -iTCP -sTCP:LISTEN 2>/dev/null | awk 'NR>1 {print $9}'
  fi | sed 's/.*[:.]//' | grep -E '^[0-9]+$' | sort -un | paste -sd, - || true
}

generator() {
  local flags="-i"
  if [ -t 0 ] && [ -t 1 ]; then flags="-it"; fi
  local ids=() bridge=() copies=()
  # On Linux with AppArmor, the sandbox of the agent needs a profile that a person installs once: docs/sandbox.md
  if [ -f /etc/apparmor.d/tzacol-sandbox ]; then ids=(-e TZACOL_APPARMOR=tzacol-sandbox); fi
  if [ "$(uname -s)" = Linux ] && [ "$(id -u)" != 0 ]; then ids+=(-e "TZACOL_UID=$(id -u)" -e "TZACOL_GID=$(id -g)"); fi
  if [ -n "${BRIDGE:-}" ]; then bridge=(-e "TZACOL_BRIDGE=$BRIDGE"); fi
  if [ -n "${COPIES:-}" ]; then copies=(-v "$COPIES:/copies" -e TZACOL_COPIES=/copies); fi
  docker run --rm $flags --network none --user "$(id -u):$(id -g)" \
    -v "$PROJECT:/project" \
    -e TZACOL_PROJECT=/project -e "TZACOL_PROJECT_NAME=$(basename "$PROJECT")" -e "TZACOL_LANG=$(language)" \
    -e "TZACOL_VOLUMES=$(docker volume ls -q --filter name=-tzacol_ | paste -sd, -)" \
    -e "TZACOL_USED_PORTS=$(used_ports)" -e "TZACOL_LAN_IP=${LAN_IP:-}" \
    -e "TZACOL_GIT_NAME=$(git config --global user.name 2>/dev/null || true)" \
    -e "TZACOL_GIT_EMAIL=$(git config --global user.email 2>/dev/null || true)" \
    ${ids[@]+"${ids[@]}"} ${bridge[@]+"${bridge[@]}"} ${copies[@]+"${copies[@]}"} "$IMAGE" "$@"
}

lan_ip() {
  # The address other computers use. In WSL2 it is the one of Windows, not the one of Linux.
  if command -v powershell.exe >/dev/null 2>&1; then
    # shellcheck disable=SC2016  # the variables are PowerShell's
    powershell.exe -NoProfile -Command '(Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway } | Select-Object -First 1).IPv4Address.IPAddress' \
      2>/dev/null < /dev/null | tr -d '\r' | head -1
  elif [ "$(uname -s)" = Darwin ]; then
    ipconfig getifaddr "$(route -n get default 2>/dev/null | awk '/interface:/ {print $2}')" 2>/dev/null
  else
    ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p' | head -1
  fi || true
}

apart_from_windows() {
  # Docker installed inside WSL2: by default its network is not the one of Windows, and nobody outside reaches it.
  grep -qi microsoft /proc/version 2>/dev/null || return 1
  case "$(docker info --format '{{.OperatingSystem}}' 2>/dev/null)" in *"Docker Desktop"*) return 1 ;; esac
  [ "$(wslinfo --networking-mode 2>/dev/null)" != mirrored ]
}

project_name() {
  sed -n 's/^name: \(.*\)-tzacol$/\1/p' "$COMPOSE_FILE" 2>/dev/null | head -1
}

need_environment() {
  [ -f "$COMPOSE_FILE" ] || fail "there is no environment here yet. Run: tzacol init, then tzacol up"
}

bridge_folder() {
  local saved
  saved="$(sed -n 's/^TZACOL_BRIDGE="\(.*\)"$/\1/p' "$ENV_FILE" 2>/dev/null | sed 's/\\\(.\)/\1/g')"
  if [ -n "$saved" ]; then echo "$saved"; else echo "$(dirname "$PROJECT")/$(project_name)-bridge"; fi
}

compose() { docker compose -f "$COMPOSE_FILE" "$@"; }

cmd_up() {
  local overwrite="" ca="" lan="" empty=""
  BRIDGE=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --overwrite) overwrite="--overwrite"; shift ;;
      --empty) empty="--empty"; shift ;;
      --lan) lan="--lan="; shift; if [ $# -gt 0 ] && [ "${1#--}" = "$1" ]; then lan="--lan=$1"; shift; fi ;;
      --bridge) [ -n "${2:-}" ] || fail "--bridge needs a folder"; mkdir -p "$2"; BRIDGE="$(cd "$2" && pwd -P)"; shift 2 ;;
      --ca) [ -f "${2:-}" ] || fail "--ca needs a file that exists"; ca="$2"; shift 2 ;;
      *) fail "unknown option: $1" ;;
    esac
  done
  if [ -n "$ca" ]; then
    grep -q 'BEGIN CERTIFICATE' "$ca" || fail "$ca is not a PEM certificate (it must contain BEGIN CERTIFICATE)"
  fi
  generator generate ${overwrite:+"$overwrite"} ${lan:+"$lan"} ${empty:+"$empty"}
  if [ -n "$ca" ]; then tr -d '\r' < "$ca" > "$PROJECT/.devcontainer/certs/company.crt"; fi
  local folder
  folder="$(bridge_folder)"
  mkdir -p "$folder/in" "$folder/out" "$folder/backup/databases"
  compose up -d --build --wait
  compose exec -T app tz-setup
  echo
  echo "Ready. Bridge: $folder"
  LAN_IP=""
  if [ -n "$lan" ]; then LAN_IP="$(lan_ip)"; fi
  generator ports
  if [ -n "$lan" ] && apart_from_windows; then
    echo "Note: Docker runs inside WSL2, whose network other computers do not reach. See $TZACOL_ROOT/docs/ports.md"
  fi
  echo "Next: tzacol shell, or open the folder in your editor and choose \"Reopen in Container\"."
  if ! ssh-add -l >/dev/null 2>&1; then
    echo "Note: there is no SSH key loaded on this computer, so git push will not work inside. See $TZACOL_ROOT/docs/ssh.md"
  fi
}

# Each database brings its own backup.sh, which runs in its container: the client is always of the version of the server.
in_database() {  # save|restore DATABASE COPY
  local inside=/tmp/tzacol-copy
  compose exec -T "$2" rm -rf /tmp/tzacol-copy < /dev/null || return 1
  compose cp "$TZACOL_ROOT/catalog/databases/$2/backup.sh" "$2:/tmp/tzacol-backup.sh" > /dev/null || return 1
  if [ "$1" = restore ]; then compose cp "$3/$2" "$2:$inside" > /dev/null || return 1; fi
  compose exec -T "$2" bash /tmp/tzacol-backup.sh "$1" "$inside" < /dev/null || return 1
  if [ "$1" = save ]; then compose cp "$2:$inside" "$3/$2" > /dev/null || return 1; fi
  compose exec -T "$2" rm -rf /tmp/tzacol-copy < /dev/null
}

need_copies() {
  need_environment
  COPIES="$(bridge_folder)/backup/databases"
  mkdir -p "$COPIES"
  export COMPOSE_PROGRESS=quiet  # it would tell every file it moves
}

save_copy() {  # NAME
  local names name
  names="$(generator copies databases)" || exit $?
  # shellcheck disable=SC2086  # one word for each database
  compose up -d --no-recreate --wait $names
  mkdir "$COPIES/$1"
  for name in $names; do
    echo "Copying $name..."
    in_database save "$name" "$COPIES/$1" || fail "$name could not be copied. $COPIES/$1 is incomplete: you can delete it."
  done
  generator copies note "$1"
}

cmd_backup() {
  need_copies
  case "${1:-}" in
    "") save_copy "$(date +%Y-%m-%d-%H%M%S)"; echo "In: $COPIES" ;;
    list) generator copies list ;;
    *) fail "unknown option: $1" ;;
  esac
}

cmd_restore() {
  need_copies
  local picked name before
  picked="$(generator copies choose "$@")" || exit $?
  # shellcheck disable=SC2086  # the copy, and then its databases
  set -- $picked
  name="$1"; shift
  before="$(date +%Y-%m-%d-%H%M%S)-before-restore"
  save_copy "$before"
  for database in "$@"; do
    echo "Restoring $database..."
    in_database restore "$database" "$COPIES/$name" || fail "$database could not be restored. To go back: tzacol restore $before"
  done
  echo "Done. To go back to what there was: tzacol restore $before"
}

cmd_bridge() {
  need_environment
  local folder flags="-i"
  folder="$(bridge_folder)"
  [ -d "$folder/in" ] || fail "the bridge does not exist yet. Run: tzacol up"
  if [ -t 0 ] && [ -t 1 ]; then flags="-it"; fi
  # Files to send are read from the current folder.
  docker run --rm $flags --network none --user "$(id -u):$(id -g)" -v "$PROJECT:/project:ro" -w /project \
    -v "$folder/in:/bridge/in" -v "$folder/out:/bridge/out:ro" -e TZ_IN_DIR=/bridge/in -e TZ_OUT_DIR=/bridge/out \
    -e "TZ_BRIDGE_SHOWN=$folder" \
    "$IMAGE" bridge "$@"
}

command="${1:-help}"
[ $# -eq 0 ] || shift
case "$command" in
  help|-h|--help) usage ;;
  version|--version) echo "$VERSION" ;;
  init|check) need_docker; need_image; generator "$command" "$@" ;;
  up|upgrade) need_docker; need_image; cmd_up "$@" ;;
  shell) need_docker; need_environment; compose exec app bash "$@" ;;
  down) need_docker; need_environment; compose down "$@" ;;
  backup) need_docker; need_image; cmd_backup "$@" ;;
  restore) need_docker; need_image; cmd_restore "$@" ;;
  bridge) need_docker; need_image; cmd_bridge "$@" ;;
  *) echo "tzacol: unknown command: $command" >&2; usage >&2; exit 2 ;;
esac
