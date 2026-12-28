## Sandbox

Your commands run in a sandbox: they write only in the project and a few folders, and they reach only a list of domains. When it blocks something, do not look for a way around it. Say what you need, and the person decides whether to add it to `sandbox` in `tzacol.json`.

These run outside it, and only as a command of their own, without a pipe, `;`, a loop or `$(...)`:

{outside}

A server that you start inside the sandbox has a `localhost` of its own, which nobody else reaches. The same happens with databases: they are not visible from inside.
