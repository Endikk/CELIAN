"""WSGI entry point, loaded by each Gunicorn worker (no --preload).

The test public key is read here, so that a missing key stops the process at
start, as in the two other prototypes. The schema thread starts here too, in
the worker, after Django is set up: a thread started before the fork would not
survive it.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "notes_api.settings")
application = get_wsgi_application()

from notes_api import schema, views  # noqa: E402 - need the settings above

views.public_key()
schema.start()
