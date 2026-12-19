"""Deletes a photo's file when its database row goes (a deleted book, message or account leaves no photos behind)."""

import logging

from django.db import transaction

log = logging.getLogger(__name__)


def delete_file_after_commit(field_file) -> None:
    if not field_file:
        return
    storage, name = field_file.storage, field_file.name

    def go():
        try:
            storage.delete(name)
        except Exception:  # the row is gone either way; a leftover file must not break the request
            log.exception("A photo file could not be deleted: %s", name)

    transaction.on_commit(go)
