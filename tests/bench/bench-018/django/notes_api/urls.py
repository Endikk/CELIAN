"""Routes of the prototype, all under /api as in the golden repo."""

from django.urls import path

from notes_api import views

urlpatterns = [
    path("api/healthz", views.healthz),
    path("api/readyz", views.readyz),
    path("api/notes", views.notes),
]
