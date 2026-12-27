# The image the generator runs in. It needs no network and no packages: Python's standard library is enough.
FROM python:3.13-slim-trixie
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/tzacol/src TZACOL_HOME=/tzacol
COPY VERSION /tzacol/VERSION
COPY src /tzacol/src
COPY catalog /tzacol/catalog
COPY template /tzacol/template
ENTRYPOINT ["python", "-m", "tzacol"]
