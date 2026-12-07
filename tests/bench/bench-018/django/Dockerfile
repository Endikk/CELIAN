# BENCH-018, option C: image of the Django prototype. Build context: this
# folder. Same base images, pinned by the same digests, as the FastAPI
# prototype (../fastapi/Dockerfile): Google distroless Python 3 on Debian 13 for
# the runtime, python:3.13-slim-trixie for the build.
# Stages: lock-file (requirements.txt resolved anew with hashes by uv),
# migration-files (makemigrations, written out with --output), then deps,
# runtime.

ARG PYTHON_BUILD=docker.io/library/python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f
ARG PYTHON_RUNTIME=gcr.io/distroless/python3-debian13:nonroot@sha256:72de1dda9d4c52c370e2ef2d93c28e3e1a8193c92058b7dfa42bace38a83d114

FROM ${UV_IMAGE} AS uv

FROM ${PYTHON_BUILD} AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never

# Every package uploaded before EXCLUDE_NEWER only (7 days before the
# benchmark), Django excepted up to DJANGO_NEWER: 6.1.4 is a security release.
FROM build AS lock
ARG EXCLUDE_NEWER=2026-11-28T00:00:00Z
ARG DJANGO_NEWER=2026-12-03T00:00:00Z
COPY requirements.in /src/
RUN uv pip compile /src/requirements.in --generate-hashes --universal \
      --python-version 3.13 --exclude-newer "$EXCLUDE_NEWER" \
      --exclude-newer-package "django=$DJANGO_NEWER" \
      --no-header --output-file /out/requirements.txt

FROM scratch AS lock-file
COPY --from=lock /out/requirements.txt /

# Wheels only, checked against the hashes of requirements.txt, into /deps.
FROM build AS deps
COPY requirements.txt /src/
RUN uv pip install --target /deps --no-deps --require-hashes --only-binary :all: \
      --python /usr/local/bin/python3.13 -r /src/requirements.txt
ENV PYTHONPATH=/deps

FROM deps AS makemigrations
COPY manage.py /app/
COPY notes_api /app/notes_api
WORKDIR /app
# No database here: makemigrations warns that it cannot check the history.
RUN DATABASE_HOST=127.0.0.1 DATABASE_PORT=5432 DATABASE_NAME=build \
      python manage.py makemigrations notes_api --noinput

FROM scratch AS migration-files
COPY --from=makemigrations /app/notes_api/migrations/0001_initial.py /

# Bytecode compiled here, since the root file system is read-only at run time.
FROM deps AS app
COPY notes_api /app/notes_api
RUN python -m compileall -q --invalidation-mode unchecked-hash /deps /app

FROM ${PYTHON_RUNTIME} AS runtime
COPY --from=app /deps /deps
COPY --from=app /app /app
WORKDIR /app
ENV PYTHONPATH=/deps PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=notes_api.settings
USER 65532
# One worker with eight threads; no control socket, whose default path is in a
# home directory that the read-only root file system refuses.
ENTRYPOINT ["/usr/bin/python3", "-m", "gunicorn", "--bind", "0.0.0.0:8080", "--workers", "1", "--threads", "8", "--worker-class", "gthread", "--worker-tmp-dir", "/tmp", "--no-control-socket", "notes_api.wsgi:application"]
