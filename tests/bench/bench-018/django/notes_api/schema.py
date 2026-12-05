"""Runs the migrations in the background until they succeed.

The Django way to create the notes table (migrate), kept out of the start of
the process as the golden repo does: until it has run, /api/readyz reports the
database in error, and /api/healthz stays up.
"""

import logging
import threading
import time

from django.core.management import call_command
from django.db import connection

LOGGER = logging.getLogger("bench018")
FIRST_RETRY_S = 1.0
MAX_RETRY_S = 30.0
_ready = threading.Event()


def is_ready() -> bool:
    return _ready.is_set()


def start() -> None:
    threading.Thread(target=_run, name="schema", daemon=True).start()


def _run() -> None:
    delay = FIRST_RETRY_S
    while True:
        try:
            call_command("migrate", interactive=False, verbosity=0)
            _ready.set()
            LOGGER.info("Schema of the notes table is ready.")
            return
        except Exception as error:  # noqa: BLE001 - any failure is retried
            LOGGER.warning("Migrations failed (%s); next attempt in %.0f s.", type(error).__name__, delay)
        finally:
            connection.close()
        time.sleep(delay)
        delay = min(delay * 2, MAX_RETRY_S)
