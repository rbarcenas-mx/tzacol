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
  upgrade                   the same as up, after updating Tzacol
  shell                     opens a terminal inside
  down                      stops the environment; data stays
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
  local ids=() bridge=()
  # On Linux with AppArmor, the sandbox of the agent needs a profile that a person installs once: docs/sandbox.md
  if [ -f /etc/apparmor.d/tzacol-sandbox ]; then ids=(-e TZACOL_APPARMOR=tzacol-sandbox); fi
  if [ "$(uname -s)" = Linux ] && [ "$(id -u)" != 0 ]; then ids+=(-e "TZACOL_UID=$(id -u)" -e "TZACOL_GID=$(id -g)"); fi
  if [ -n "${BRIDGE:-}" ]; then bridge=(-e "TZACOL_BRIDGE=$BRIDGE"); fi
  docker run --rm $flags --network none --user "$(id -u):$(id -g)" \
    -v "$PROJECT:/project" \
    -e TZACOL_PROJECT=/project -e "TZACOL_PROJECT_NAME=$(basename "$PROJECT")" -e "TZACOL_LANG=$(language)" \
    -e "TZACOL_USED_PORTS=$(used_ports)" -e "TZACOL_LAN_IP=${LAN_IP:-}" \
    -e "TZACOL_GIT_NAME=$(git config --global user.name 2>/dev/null || true)" \
    -e "TZACOL_GIT_EMAIL=$(git config --global user.email 2>/dev/null || true)" \
    ${ids[@]+"${ids[@]}"} ${bridge[@]+"${bridge[@]}"} "$IMAGE" "$@"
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
  local overwrite="" ca="" lan=""
  BRIDGE=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --overwrite) overwrite="--overwrite"; shift ;;
      --lan) lan="--lan="; shift; if [ $# -gt 0 ] && [ "${1#--}" = "$1" ]; then lan="--lan=$1"; shift; fi ;;
      --bridge) [ -n "${2:-}" ] || fail "--bridge needs a folder"; mkdir -p "$2"; BRIDGE="$(cd "$2" && pwd -P)"; shift 2 ;;
      --ca) [ -f "${2:-}" ] || fail "--ca needs a file that exists"; ca="$2"; shift 2 ;;
      *) fail "unknown option: $1" ;;
    esac
  done
  if [ -n "$ca" ]; then
    grep -q 'BEGIN CERTIFICATE' "$ca" || fail "$ca is not a PEM certificate (it must contain BEGIN CERTIFICATE)"
  fi
  generator generate ${overwrite:+"$overwrite"} ${lan:+"$lan"}
  if [ -n "$ca" ]; then tr -d '\r' < "$ca" > "$PROJECT/.devcontainer/certs/company.crt"; fi
  local folder
  folder="$(bridge_folder)"
  mkdir -p "$folder/in" "$folder/out" "$folder/backup"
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
  bridge) need_docker; need_image; cmd_bridge "$@" ;;
  *) echo "tzacol: unknown command: $command" >&2; usage >&2; exit 2 ;;
esac
