# BENCH-018, option B: image of the FastAPI prototype. Build context: this
# folder. Runtime: Google distroless Python 3 on Debian 13 (no shell, no package
# manager, user nonroot, UID 65532), pinned by digest; the build stage is the
# image its documentation asks for, python:3.13-slim-trixie, so that the wheels
# match the Python 3.13 of the runtime (distroless python3/README.md).
# Stages: lock-file (requirements.txt resolved anew with hashes by uv, written
# out with docker build --target lock-file --output), then deps, runtime.

ARG PYTHON_BUILD=docker.io/library/python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f
ARG PYTHON_RUNTIME=gcr.io/distroless/python3-debian13:nonroot@sha256:72de1dda9d4c52c370e2ef2d93c28e3e1a8193c92058b7dfa42bace38a83d114

FROM ${UV_IMAGE} AS uv

FROM ${PYTHON_BUILD} AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never

# Every package uploaded before this date only: 7 days before the benchmark.
FROM build AS lock
ARG EXCLUDE_NEWER=2026-11-28T00:00:00Z
COPY requirements.in /src/
RUN uv pip compile /src/requirements.in --generate-hashes --universal \
      --python-version 3.13 --exclude-newer "$EXCLUDE_NEWER" \
      --no-header --output-file /out/requirements.txt

FROM scratch AS lock-file
COPY --from=lock /out/requirements.txt /

# Wheels only, checked against the hashes of requirements.txt, into /deps;
# bytecode compiled here, since the root file system is read-only at run time.
FROM build AS deps
COPY requirements.txt /src/
RUN uv pip install --target /deps --no-deps --require-hashes --only-binary :all: \
      --python /usr/local/bin/python3.13 -r /src/requirements.txt
COPY app /app/app
RUN python -m compileall -q --invalidation-mode unchecked-hash /deps /app

FROM ${PYTHON_RUNTIME} AS runtime
COPY --from=deps /deps /deps
COPY --from=deps /app /app
WORKDIR /app
ENV PYTHONPATH=/deps PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532
ENTRYPOINT ["/usr/bin/python3", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log", "--loop", "uvloop", "--http", "httptools"]
