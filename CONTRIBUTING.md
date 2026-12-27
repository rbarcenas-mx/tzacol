# Contributing

You need Docker, Python 3.12 or later and `make`.

```bash
pip install pytest ruff jsonschema shellcheck-py
make lint test
make containers   # builds the examples for real; slower
```

## Adding a language, a database or a tool

1. Copy the folder of a similar piece in `catalog/` and change its `module.json`.
2. Write only the parts it needs: `Dockerfile.part` (as root), `Dockerfile.user.part` (as the user) or `service.yml` (a database).
3. It must work on amd64 and arm64. Pin the versions, and verify downloads by checksum.
4. Run `make schema`, add the piece to an example, then run `make golden` and review the diff.

The generator should not need a change. If it does, open an issue first.

## Pull requests

One topic each. Say what changes for the person who uses Tzacol and how you checked it. Names, code and commits are in English; the messages of the wizard go in both `en.json` and `es.json`.
