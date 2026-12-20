"""The Fiction genre (migration 0010): in every genre list, and suggested only when a subject says nothing more exact."""

import pytest
from rest_framework.test import APIClient

from books.isbn import match_genres


@pytest.mark.django_db
def test_fiction_is_in_the_genre_list():
    names = [g["name"] for g in APIClient().get("/api/genres/").data]
    assert names.count("Fiction") == 1


@pytest.mark.django_db
def test_fiction_is_suggested_only_without_a_more_exact_genre():
    assert [g.name for g in match_genres(["Fiction", "Fiction, general"])] == ["Fiction"]
    assert [g.name for g in match_genres(["Fantasy fiction"])] == ["Fantasy"]
    assert [g.name for g in match_genres(["Science fiction"])] == ["Science Fiction"]
    assert [g.name for g in match_genres(["Historical fiction"])] == ["Historical Fiction"]
    assert match_genres(["Non-fiction"]) == []
