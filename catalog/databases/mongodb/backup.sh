#!/usr/bin/env bash
# backup.sh save|restore FOLDER   Runs in the container of the database, with the tools of its own version.
set -euo pipefail
login=(--username app --password app --authenticationDatabase admin)

case "$1" in
  save)
    mkdir -p "$2"
    # admin holds the users. config and local belong to the server.
    mongosh --quiet "${login[@]}" admin --eval \
      'db.adminCommand({ listDatabases: 1, nameOnly: true }).databases.forEach(d => print(d.name))' |
      while IFS= read -r name; do
        case "$name" in config | local) continue ;; esac
        mongodump --quiet "${login[@]}" --gzip --db "$name" --out "$2" < /dev/null
      done
    ;;
  restore)
    for folder in "$2"/*/; do
      name="$(basename "$folder")"
      [ "$name" = admin ] || mongosh --quiet "${login[@]}" "$name" --eval 'db.dropDatabase()' > /dev/null
    done
    mongorestore --quiet "${login[@]}" --gzip --drop "$2"
    ;;
esac
