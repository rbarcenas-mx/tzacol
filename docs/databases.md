# Databases

```json
"databases": { "postgresql": "18", "redis": "8" }
```

Each one runs in its own container and is ready before yours starts. Its address is in a variable:

| Name | Versions | Variable | Client in the container |
|---|---|---|---|
| `postgresql` | 18, 17 | `DATABASE_URL` | `psql` |
| `postgis` | 18, 17, with PostGIS 3 | `POSTGIS_URL` | `psql` |
| `mysql` | 9.7, 8.4 | `MYSQL_URL` | `mysql` |
| `mariadb` | 12.3, 11.8 | `MARIADB_URL` | `mariadb` |
| `mongodb` | 9.0, 8.0 | `MONGODB_URL` | `mongosh` |
| `redis` | 8 | `REDIS_URL` | `redis-cli` |

The first version is the default. You can use several at once. If your framework expects another variable, map it in your project.

The user, the password and the database are `app`. They are only for development: the database never opens to your network.

## From your computer

Each database also opens on `localhost`, for the program you use to look at the data. If the usual port is taken, Tzacol takes the next free one and writes it in `.devcontainer/.env`, for example `MYSQL_PORT="3307"`.

## Your data

The data survives `tzacol down` and a rebuild. To start empty, delete only its volume:

```bash
tzacol.sh down
docker volume rm my-app-tzacol_mysql-data
tzacol.sh up
```

**Before you change the version, export the data.** A server may refuse the files of another version, and going back is not always possible.

## What to know about each one

- **PostgreSQL and PostGIS.** The `pg_dump` in the container is version 17 and refuses a server of version 18. Meanwhile, run it in the container of the database: `docker compose -f .devcontainer/docker-compose.yml exec -T postgresql pg_dump -U app app > dump.sql`, from your computer.
- **PostGIS** is added to the official PostgreSQL image when you run `tzacol up`, because its own image has no version for ARM. The extension is already created in `app`.
- **MySQL** uses the client that Debian ships, which is the one from MariaDB. It does not check the certificate of the server, because the one of the container is signed by itself. When you connect to a server outside, add `--ssl-verify-server-cert`.
- **MongoDB** starts as a single server, so transactions and change streams, which need a replica set, do not work. On Intel and AMD it needs a processor with AVX.
