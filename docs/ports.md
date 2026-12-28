# Ports

A container has a network of its own, so what listens on its `localhost` is not on the `localhost` of your computer. Declare the ports your project serves, each with a name:

```json
"ports": { "web": 5173, "api": 8000 }
```

`tzacol up` opens them and says where:

```
web: http://localhost:5173
api: http://localhost:8000
```

They work with the editor open or closed. If another program already uses a number, Tzacol takes the next free one for this computer and keeps it.

**You do not have to change your server.** Listening on `localhost` inside the container, the usual default, is enough. Docker cannot reach that address, so a small program, `tz-ports`, receives what Docker delivers and passes it on.

## Showing it to others on your network

```bash
tzacol.sh up --lan web          # only web; several: --lan web,api
```

It prints the address to share, such as `http://192.168.1.5:5173`. The next `up` without `--lan` closes it. Databases are never opened.

Before you share it:

- **There is no password in front.** Anyone on that network can use it, and change its data. Do it on a network you trust, and make a backup first if the data matters.
- **Open only what a browser needs.** If your web server passes `/api` on to the API, open `web` and nothing else.
- **Your project sees every visit as local,** because `tz-ports` passes it on from inside. Do not use `--lan` if your project gives more permissions to `localhost`.
- **`http://IP` is not `localhost` for a browser.** Cookies marked `Secure` and some functions, such as the clipboard, stop working. Try it with the IP before you show it.
- **`up --lan` creates the container again,** and so does closing it. What was running inside stops: save your work and start your server again.

## If others cannot open it

First try `http://YOUR-IP:PORT` on your own computer. If it opens there and not on another one, the firewall or the network is blocking it. Some Wi-Fi networks do not let their devices see each other.

**Docker installed inside WSL2.** By default WSL2 has a network apart from the one of Windows, so other computers do not reach it. `up --lan` warns you. With Docker Desktop this does not apply. There are two ways, and both change Windows, so Tzacol does not do it for you:

- On Windows 11 22H2 or later, share the network of Windows: put `networkingMode=mirrored` under `[wsl2]` in `%UserProfile%\.wslconfig`, and allow the port in the Hyper-V firewall.
- Otherwise, forward the port from Windows with `netsh interface portproxy`.

Microsoft explains both in [Accessing network applications with WSL](https://learn.microsoft.com/en-us/windows/wsl/networking).

## What has been tested

CI opens a port on Linux, on amd64 and arm64: from the computer, from its network address only with `--lan`, and closed again. Showing it from Windows, a Mac or WSL2 to another computer has not been tested yet.
