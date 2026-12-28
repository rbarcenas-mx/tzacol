#!/usr/bin/env bash
# backup.sh save|restore FOLDER   Runs in the container of the database, with the client of its own version.
set -euo pipefail
export PGUSER=app PGDATABASE=template1

databases() { psql -Atc "select datname from pg_database where not datistemplate order by 1"; }
sql() { psql -v ON_ERROR_STOP=1 -qAtc "$1" > /dev/null; }

case "$1" in
  save)
    mkdir -p "$2"
    pg_dumpall --roles-only > "$2/roles.sql"
    databases | while IFS= read -r name; do
      pg_dump --format=custom --file "$2/$name.dump" --dbname "$name" < /dev/null
    done
    ;;
  restore)
    # A role that already exists gives an error, and that is fine.
    psql -q -f "$2/roles.sql" > /dev/null 2>&1 || true
    for file in "$2"/*.dump; do
      name="$(basename "$file" .dump)"
      old=""
      # What is there now steps aside, and comes back if the copy cannot be read.
      if databases | grep -xF "$name" > /dev/null; then
        old="$name before restoring"
        sql "alter database \"$name\" allow_connections false"
        sql "select pg_terminate_backend(pid, 5000) from pg_stat_activity where datname = '$name'"
        sql "alter database \"$name\" rename to \"$old\""
      fi
      if ! pg_restore --exit-on-error --create --dbname template1 "$file"; then
        if databases | grep -xF "$name" > /dev/null; then sql "drop database \"$name\" with (force)"; fi
        if [ -n "$old" ]; then
          sql "alter database \"$old\" rename to \"$name\""
          sql "alter database \"$name\" allow_connections true"
        fi
        exit 1
      fi
      if [ -n "$old" ]; then sql "drop database \"$old\""; fi
    done
    ;;
esac
