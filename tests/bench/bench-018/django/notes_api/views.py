"""Views of the BENCH-018 Django prototype.

Same contract as the ASP.NET Core and FastAPI prototypes of tests/bench/bench-018,
taken from golden/saas-b2b/src/Api:

- GET /api/healthz: the process answers, nothing else is touched;
- GET /api/readyz: the migrations have run, Postgres answers SELECT 1 and
  Valkey answers PING, each within 2 s;
- GET /api/notes and POST /api/notes: behind an RS256 token checked against a
  test public key (iss, aud, exp, iat and sub required, 30 s of clock skew); a
  note belongs to the sub of the token.

Plain Django views and the ORM, served by Gunicorn (one worker, threads).
"""

import functools
import json
import logging
from pathlib import Path

import jwt
import redis
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.db import connection
from django.http import HttpRequest, JsonResponse

from notes_api import schema
from notes_api.models import Note

LOGGER = logging.getLogger("bench018")
CLOCK_SKEW_S = 30
DEFAULT_LIMIT = 20
MAX_LIMIT = 50
MAX_BODY_CHARACTERS = 500
MAX_REQUEST_BYTES = settings.DATA_UPLOAD_MAX_MEMORY_SIZE
PROBLEM = "application/problem+json"


@functools.cache
def public_key():
    """The test public key, read once; wsgi.py reads it at start, so a missing key stops the process."""
    return load_pem_public_key(Path(settings.AUTH_PUBLIC_KEY_FILE).read_bytes())


CACHE = redis.Redis(
    host=settings.CACHE_HOST,
    port=settings.CACHE_PORT,
    password=settings.CACHE_PASSWORD,
    socket_connect_timeout=2,
    socket_timeout=1,
    client_name="bench-018-django",
)


def problem(status: int, detail: str, **extra: object) -> JsonResponse:
    return JsonResponse({"status": status, "detail": detail, **extra}, status=status, content_type=PROBLEM)


def invalid(field: str, message: str) -> JsonResponse:
    return problem(400, "One or more validation errors occurred.", errors={field: [message]})


def subject_of(request: HttpRequest) -> str | None:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    try:
        claims = jwt.decode(
            token,
            public_key(),
            algorithms=["RS256"],
            audience=settings.AUTH_AUDIENCE,
            issuer=settings.AUTH_ISSUER,
            leeway=CLOCK_SKEW_S,
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.InvalidTokenError as error:
        LOGGER.warning("Token refused (%s).", type(error).__name__)
        return None
    subject = claims.get("sub")
    return subject if isinstance(subject, str) and subject.strip() else None


def require_token(view):
    @functools.wraps(view)
    def wrapper(request: HttpRequest, *args, **kwargs):
        subject = subject_of(request)
        if subject is None:
            response = problem(401, "A valid access token is required.")
            response["WWW-Authenticate"] = "Bearer"
            return response
        return view(request, subject, *args, **kwargs)

    return wrapper


def as_json(note: Note) -> dict[str, str]:
    return {"id": str(note.id), "body": note.body, "createdAt": note.created_at.isoformat()}


def healthz(_request: HttpRequest) -> JsonResponse:
    return JsonResponse({"status": "ok"})


def _database_ok() -> bool:
    if not schema.is_ready():
        return False
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            return cursor.fetchone() == (1,)
    except Exception:  # noqa: BLE001 - any failure is an error, without detail
        return False


def _cache_ok() -> bool:
    try:
        return CACHE.ping() is True
    except Exception:  # noqa: BLE001 - any failure is an error, without detail
        return False


def readyz(_request: HttpRequest) -> JsonResponse:
    database_ok = _database_ok()
    cache_ok = _cache_ok()
    ready = database_ok and cache_ok
    body = {
        "status": "ready" if ready else "unavailable",
        "database": "ok" if database_ok else "error",
        "cache": "ok" if cache_ok else "error",
    }
    return JsonResponse(body, status=200 if ready else 503)


@require_token
def notes(request: HttpRequest, subject: str) -> JsonResponse:
    if request.method == "GET":
        return _list(request, subject)
    if request.method == "POST":
        return _create(request, subject)
    response = problem(405, "Use GET or POST.")
    response["Allow"] = "GET, POST"
    return response


def _list(request: HttpRequest, subject: str) -> JsonResponse:
    values = request.GET.getlist("limit")
    limit = DEFAULT_LIMIT
    if values:
        value = values[0]
        if len(values) > 1 or not value.isdigit() or not 1 <= int(value) <= MAX_LIMIT:
            return invalid("limit", "Must be an integer from 1 to 50.")
        limit = int(value)
    rows = Note.objects.filter(owner=subject).order_by("-created_at", "-id")[:limit]
    return JsonResponse({"items": [as_json(note) for note in rows]})


def _create(request: HttpRequest, subject: str) -> JsonResponse:
    if request.content_type != "application/json":
        return problem(415, "Send the note as application/json.")
    try:
        payload = json.loads(request.body)
    except RequestDataTooBig:
        return problem(413, f"The request body is limited to {MAX_REQUEST_BYTES} bytes.")
    except ValueError:
        return invalid("body", "Send a JSON object with a 'body' field.")
    if not isinstance(payload, dict) or set(payload) != {"body"} or not isinstance(payload["body"], str):
        return invalid("body", "Send a JSON object whose only field is 'body', a string.")
    body = payload["body"].strip()
    if not 1 <= len(body) <= MAX_BODY_CHARACTERS or "\x00" in body:
        return invalid("body", "Must hold 1 to 500 characters once trimmed, without the NUL character.")
    note = Note.objects.create(owner=subject, body=body)
    response = JsonResponse(as_json(note), status=201)
    response["Location"] = f"/api/notes/{note.id}"
    return response
