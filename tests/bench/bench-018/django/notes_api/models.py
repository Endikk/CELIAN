"""The notes table of the prototype, the same columns as the golden repo."""

import uuid

from django.db import models


class Note(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.TextField()
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notes"
        indexes = [models.Index(fields=["owner", "-created_at", "-id"], name="notes_owner_created_at_idx")]
