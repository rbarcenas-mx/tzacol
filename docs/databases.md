# Databases

```json
"databases": { "postgresql": "18", "redis": "8" }
```

Each one runs in its own container and is ready before yours starts. Its address is in a variable:

| Name | Versions | Variable | Client in the container |
|---|---|---|---|
| `postgresql` | 18, 17 | `DATABASE_URL` | `psql` |
| `mysql` | 9.7, 8.4 | `MYSQL_URL` | `mysql` |
| `mariadb` | 12.3, 11.8 | `MARIADB_URL` | `mariadb` |
| `mongodb` | 9.0, 8.0 | `MONGODB_URL` | `mongosh` |
| `redis` | 8 | `REDIS_URL` | `redis-cli` |

The first version is the default. You can use several at once. If your framework expects another variable, map it in your project.

The user, the password and the database are `app`. They are only for development: the database never opens to your network.

## From your computer

Each database also opens on `localhost`, for the program you use to look at the data. If the usual port is taken, Tzacol takes the next free one and writes it in `.devcontainer/.env`, for example `MYSQL_PORT="3307"`.

## Copies

On your computer, in the folder of the project:

```bash
tzacol.sh backup              # saves every database
tzacol.sh backup list         # the copies there are
tzacol.sh restore latest      # or the name of one, or the start of its name
```

- **`restore` replaces the data of those databases** with the copy. It asks first, and saves what there is now in a copy that ends in `-before-restore`. If a copy cannot be read, it stops and says how to go back.
- The copies are in `my-app-bridge/backup/databases`, outside Git and **not encrypted**. Tzacol never deletes one: when you do not need it, delete its folder.
- An agent in the container can read the copies, but not change them. `backup` and `restore` run only on your computer. An agent that can use the database can still change its data, so make a copy before a migration.
- Each copy is made by the client of the server itself, so the versions always match.

| Database | What is copied | What is not |
|---|---|---|
| PostgreSQL | Every database, the roles and their permissions | |
| MySQL, MariaDB | Every database, with routines, triggers and events | Users that you created |
| MongoDB | Every database and the users | |
| Redis | | Nothing is copied: it is usually a cache |

## Changing the version

The data of each version has its own volume, and Tzacol never deletes one. If you change the version in `tzacol.json`, `up` stops before starting an empty database and says what to do:

```bash
tzacol.sh backup              # still with the previous version
tzacol.sh up --empty          # starts the new one
tzacol.sh restore latest      # puts your data in it
```

To go back, write the previous version again and run `up`: its data is as you left it. A copy only goes to the same version or a newer one.

If a teammate changed the version and you already pulled it, go back to the previous commit first, so that `backup` runs with the version of your data.

## Starting empty

The data survives `tzacol down` and a rebuild. To start empty, delete only its volume:

```bash
tzacol.sh down
docker volume rm my-app-tzacol_mysql-9.7-data
tzacol.sh up
```

## What to know about each one

- **PostgreSQL.** The client in your container is version 17. `psql` works with a server of version 18, but `pg_dump` refuses it: use `tzacol backup`.
- **MySQL** uses the client that Debian ships, which is the one from MariaDB. It does not check the certificate of the server, because the one of the container is signed by itself. When you connect to a server outside, add `--ssl-verify-server-cert`.
- **MongoDB** starts as a single server, so transactions and change streams, which need a replica set, do not work. On Intel and AMD it needs a processor with AVX.
