# Ports

**Planned.** A container has a network of its own, so what listens on its `localhost` is not on the `localhost` of the computer. Today only the databases are published, and the editor forwards the rest while it is open.

A project will declare the ports it serves, and each one has a reach:

| Reach | Who can open it | How |
|---|---|---|
| This computer (default) | `http://localhost:PORT`, with the editor open or closed | `tzacol up` |
| The local network | Other people, at `http://IP-OF-THE-COMPUTER:PORT` | `tzacol up --lan`, until the next `up` without it |

- The port of the project goes in `tzacol.json`. The port of the computer goes in its own file, because it may be taken.
- Docker cannot reach a server that listens only on the `localhost` of the container. A small forwarder inside joins both, so the project does not have to listen on every address.
- Databases are never opened to the network.
- `--lan` prints the address to share and a warning: there is no password in front, and anyone on that network can use what is published.
- A browser does not treat `http://IP` as secure, as it does `localhost`: cookies marked `Secure` and some functions, such as the clipboard, stop working.
- In WSL2 the network of Linux can be apart from the one of Windows. This has to be tested with Docker Desktop and with Docker installed inside WSL2.
