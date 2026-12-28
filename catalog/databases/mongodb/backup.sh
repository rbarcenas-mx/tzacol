#!/usr/bin/env bash
# backup.sh save|restore FOLDER   Runs in the container of the database, with the tools of its own version.
set -euo pipefail
login=(--username app --password app --authenticationDatabase admin)

# These tools tell every step. It only matters when something fails.
run() {
  local said
  said="$("$@" 2>&1)" || { echo "$said" >&2; exit 1; }
}

case "$1" in
  save)
    # All at once: one by one, mongorestore does not find the version of the server and refuses the users.
    run mongodump "${login[@]}" --gzip --out "$2"
    ;;
  restore)
    for folder in "$2"/*/; do
      name="$(basename "$folder")"
      case "$name" in admin | config) continue ;; esac
      run mongosh --quiet "${login[@]}" "$name" --eval 'db.dropDatabase()'
    done
    # config belongs to the server, not to the project.
    run mongorestore "${login[@]}" --gzip --drop --nsExclude 'config.*' "$2"
    ;;
esac
