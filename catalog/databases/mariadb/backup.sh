#!/usr/bin/env bash
# backup.sh save|restore FOLDER   Runs in the container of the database, with the client of its own version.
set -euo pipefail

# The password goes neither in the list of processes nor on the disk.
login() { printf '[client]\nuser=root\npassword=app\n'; }

case "$1" in
  save)
    mkdir -p "$2"
    list="$(mariadb --defaults-extra-file=<(login) -Ne "select schema_name from information_schema.schemata
      where schema_name not in ('mysql', 'sys', 'information_schema', 'performance_schema')")"
    mapfile -t names <<< "$list"
    mariadb-dump --defaults-extra-file=<(login) --single-transaction --routines --events --triggers --hex-blob \
      --add-drop-database --databases "${names[@]}" | gzip > "$2/all.sql.gz"
    ;;
  restore)
    gzip -dc "$2/all.sql.gz" | mariadb --defaults-extra-file=<(login)
    ;;
esac
