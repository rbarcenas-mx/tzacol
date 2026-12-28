.PHONY: test lint schema golden containers

test:
	PYTHONPATH=src python3 -m pytest -q

lint:
	ruff check .
	ruff format --check .
	shellcheck tzacol.sh catalog/databases/*/backup.sh tests/containers/run.sh tests/containers/team.sh template/bin/tz-setup template/bin/tz-paths

# After changing the catalog or the manifest
schema:
	PYTHONPATH=src python3 -m tzacol schema > schema/tzacol.schema.json

# After changing what is generated, on purpose. Review the diff.
golden:
	UPDATE_GOLDEN=1 PYTHONPATH=src python3 -m pytest -q tests/golden

# Needs Docker
containers:
	for example in minimal python-api node-web compiled databases team-review; do tests/containers/run.sh "$$example" || exit 1; done
