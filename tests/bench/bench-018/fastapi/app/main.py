"""BENCH-018, option B: the API prototype in Python with FastAPI.

Same contract as the ASP.NET Core and Django prototypes of tests/bench/bench-018,
taken from golden/saas-b2b/src/Api:

- GET /api/healthz: the process answers, nothing else is touched;
- GET /api/readyz: the notes table exists, Postgres answers SELECT 1 and Valkey
  answers PING, each within 2 s, checked side by side;
- GET /api/notes and POST /api/notes: behind an RS256 token checked against a
  test public key (iss, aud, exp, iat and sub required, 30 s of clock skew); a
  note belongs to the sub of the token.

Settings come from the environment and the files of the Secrets db-auth and
cache-auth. The schema script runs in the background until it succeeds.
Served by Uvicorn, one process, without per-request logs.
"""

import asyncio
import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Annotated

import jwt
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from fastapi import Depends, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg.conninfo import make_conninfo
from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from redis.asyncio import Redis
from starlette.datastructures import Headers

LOGGER = logging.getLogger("bench018")

CHECK_TIMEOUT_S = 2.0
CLOCK_SKEW_S = 30
MAX_REQUEST_BYTES = 16 * 1024
FIRST_RETRY_S = 1.0
MAX_RETRY_S = 30.0
SCHEMA_LOCK_KEY = 0x5AA5_B2B0_0001
SCHEMA = (
    "CREATE TABLE IF NOT EXISTS notes (id uuid PRIMARY KEY, owner text NOT NULL,"
    " body text NOT NULL, created_at timestamptz NOT NULL DEFAULT now())",
    "CREATE INDEX IF NOT EXISTS notes_owner_created_at_idx ON notes (owner, created_at DESC, id DESC)",
)
PROBLEM = "application/problem+json"


def env(key: str) -> str:
    value = os.environ.get(key, "").strip()
    if not value:
        raise RuntimeError(f"{key} is not set.")
    return value


def secret_file(path: str) -> str:
    return Path(path).read_text(encoding="utf-8").rstrip("\r\n")


def problem(status: int, detail: str, **extra: object) -> JSONResponse:
    return JSONResponse({"status": status, "detail": detail, **extra}, status_code=status, media_type=PROBLEM)


class Unauthorized(Exception):
    """The token is missing or invalid; the answer says no more."""


class CreateNote(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    body: str = Field(min_length=1, max_length=500, pattern=r"^[^\x00]*$")


class NoteResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: uuid.UUID
    body: str
    created_at: datetime


class NoteListResponse(BaseModel):
    items: list[NoteResponse]


async def init_schema(app: FastAPI) -> None:
    delay = FIRST_RETRY_S
    while True:
        try:
            async with app.state.pool.connection() as conn, conn.transaction():
                await conn.execute("SELECT pg_advisory_xact_lock(%s)", (SCHEMA_LOCK_KEY,))
                for statement in SCHEMA:
                    await conn.execute(statement)
            app.state.schema_ready = True
            LOGGER.info("Schema of the notes table is ready.")
            return
        except Exception as error:  # noqa: BLE001 - any failure is retried
            LOGGER.warning("Schema script failed (%s); next attempt in %.0f s.", type(error).__name__, delay)
        await asyncio.sleep(delay)
        delay = min(delay * 2, MAX_RETRY_S)


@asynccontextmanager
async def lifespan(app: FastAPI):
    conninfo = make_conninfo(
        host=env("DATABASE_HOST"),
        port=env("DATABASE_PORT"),
        dbname=env("DATABASE_NAME"),
        user=secret_file("/run/secrets/db-auth/username"),
        password=secret_file("/run/secrets/db-auth/password"),
        sslmode="disable",
        connect_timeout=2,
        application_name="bench-018-fastapi",
    )
    app.state.pool = AsyncConnectionPool(conninfo, min_size=1, max_size=10, open=False)
    await app.state.pool.open(wait=False)
    app.state.cache = Redis(
        host=env("CACHE_HOST"),
        port=int(env("CACHE_PORT")),
        password=secret_file("/run/secrets/cache-auth/password"),
        socket_connect_timeout=2,
        socket_timeout=1,
        client_name="bench-018-fastapi",
    )
    app.state.public_key = load_pem_public_key(Path(env("AUTH_PUBLIC_KEY_FILE")).read_bytes())
    app.state.issuer = env("AUTH_ISSUER")
    app.state.audience = env("AUTH_AUDIENCE")
    app.state.schema_ready = False
    schema_task = asyncio.create_task(init_schema(app))
    yield
    schema_task.cancel()
    await app.state.pool.close()
    await app.state.cache.aclose()


class BoundNoteRequests:
    """POST /api/notes: JSON only, 16 KiB at most, refused before the body is read.

    A plain ASGI middleware: the decorator form of FastAPI wraps every request
    in BaseHTTPMiddleware, which would cost the other routes too.
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http" and scope["method"] == "POST" and scope["path"] == "/api/notes":
            headers = Headers(scope=scope)
            length = headers.get("content-length", "")
            refusal = None
            if not headers.get("content-type", "").startswith("application/json"):
                refusal = problem(415, "Send the note as application/json.")
            elif not length.isdigit():
                refusal = problem(411, "Send a Content-Length header.")
            elif int(length) > MAX_REQUEST_BYTES:
                refusal = problem(413, f"The request body is limited to {MAX_REQUEST_BYTES} bytes.")
            if refusal is not None:
                await refusal(scope, receive, send)
                return
        await self.app(scope, receive, send)


app = FastAPI(lifespan=lifespan)
app.add_middleware(BoundNoteRequests)


@app.exception_handler(Unauthorized)
async def unauthorized_handler(_request: Request, _error: Unauthorized) -> JSONResponse:
    response = problem(401, "A valid access token is required.")
    response.headers["WWW-Authenticate"] = "Bearer"
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(_request: Request, error: RequestValidationError) -> JSONResponse:
    errors: dict[str, list[str]] = {}
    for item in error.errors():
        field = str(item["loc"][-1]) if item["loc"] else "request"
        errors.setdefault(field, []).append(item["msg"])
    return problem(400, "One or more validation errors occurred.", errors=errors)


def current_subject(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise Unauthorized
    try:
        claims = jwt.decode(
            token,
            request.app.state.public_key,
            algorithms=["RS256"],
            audience=request.app.state.audience,
            issuer=request.app.state.issuer,
            leeway=CLOCK_SKEW_S,
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.InvalidTokenError as error:
        LOGGER.warning("Token refused (%s).", type(error).__name__)
        raise Unauthorized from None
    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise Unauthorized
    return subject


Subject = Annotated[str, Depends(current_subject)]


async def check(probe) -> bool:
    try:
        return await asyncio.wait_for(probe(), CHECK_TIMEOUT_S)
    except Exception:  # noqa: BLE001 - any failure is an error, without detail
        return False


@app.get("/api/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/readyz")
async def readyz(request: Request) -> JSONResponse:
    state = request.app.state

    async def database() -> bool:
        if not state.schema_ready:
            return False
        async with state.pool.connection(timeout=CHECK_TIMEOUT_S) as conn:
            cursor = await conn.execute("SELECT 1")
            return await cursor.fetchone() == (1,)

    async def cache() -> bool:
        return await state.cache.ping() is True

    database_ok, cache_ok = await asyncio.gather(check(database), check(cache))
    ready = database_ok and cache_ok
    body = {
        "status": "ready" if ready else "unavailable",
        "database": "ok" if database_ok else "error",
        "cache": "ok" if cache_ok else "error",
    }
    return JSONResponse(body, status_code=200 if ready else 503)


@app.get("/api/notes")
async def list_notes(
    request: Request,
    subject: Subject,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> NoteListResponse:
    async with request.app.state.pool.connection() as conn:
        cursor = await conn.execute(
            "SELECT id, body, created_at FROM notes WHERE owner = %s ORDER BY created_at DESC, id DESC LIMIT %s",
            (subject, limit),
        )
        rows = await cursor.fetchall()
    return NoteListResponse(items=[NoteResponse(id=r[0], body=r[1], created_at=r[2]) for r in rows])


@app.post("/api/notes", status_code=201)
async def create_note(request: Request, response: Response, subject: Subject, note: CreateNote) -> NoteResponse:
    note_id = uuid.uuid4()
    async with request.app.state.pool.connection() as conn:
        cursor = await conn.execute(
            "INSERT INTO notes (id, owner, body) VALUES (%s, %s, %s) RETURNING created_at",
            (note_id, subject, note.body),
        )
        row = await cursor.fetchone()
    response.headers["Location"] = f"/api/notes/{note_id}"
    return NoteResponse(id=note_id, body=note.body, created_at=row[0])
