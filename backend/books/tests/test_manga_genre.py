"""The Manga genre (migration 0009): in the list every form and filter uses, and suggested after a barcode lookup."""

import pytest
from rest_framework.test import APIClient

from books.isbn import match_genres


@pytest.mark.django_db
def test_manga_is_in_the_genre_list():
    names = [g["name"] for g in APIClient().get("/api/genres/").data]
    assert names.count("Manga") == 1
    assert len(names) == 24


@pytest.mark.django_db
def test_manga_is_suggested_from_the_book_subjects():
    assert [g.name for g in match_genres(["Manga"])] == ["Manga"]
    assert [g.name for g in match_genres(["Graphic novels"])] == ["Comics & Graphic Novels"]
