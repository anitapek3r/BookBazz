"""A wishlist book is wanted in one or more languages; alerts need the right title, author and language."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from books import alerts
from books.models import BundleItem, Genre, Listing, WishlistAlert
from books.text import same_author
from chat.trades import find_matches

User = get_user_model()

EN = ("Pride and Prejudice", "Jane Austen", "EN")
HE = ("גאווה ודעה קדומה", "ג'יין אוסטן", "HE")
RU = ("Гордость и предубеждение", "Джейн Остин", "RU")


def as_translation(book):
    title, author, language = book
    return {"language": language, "title": title, "author": author}


@pytest.fixture
def noa(db):
    return User.objects.create_user(email="noa@example.com", password="x-Strong-pass-1", display_name="Noa")


@pytest.fixture
def dan(db):
    return User.objects.create_user(email="dan@example.com", password="x-Strong-pass-1", display_name="Dan")


def api_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def sell(owner, title, author, language, bundle=()):
    listing = Listing.objects.create(
        owner=owner,
        library="SELL",
        title=title,
        author=author,
        language=language,
        condition="GOOD",
        price=40,
        is_bundle=bool(bundle),
    )
    for item_title, item_author in bundle:
        BundleItem.objects.create(listing=listing, title=item_title, author=item_author)
    alerts.sync_listing(listing)
    return listing


def wish(user, main, *others, expected=201):
    title, author, language = main
    res = api_for(user).post(
        "/api/listings/",
        {
            "library": "BUY",
            "title": title,
            "author": author,
            "language": language,
            "translations": [as_translation(o) for o in others],
            "genres": [Genre.objects.get(name="Classics").id],
        },
        format="json",
    )
    assert res.status_code == expected, res.data
    return res.data


def alerted(user):
    return set(WishlistAlert.objects.filter(user=user).values_list("listing__language", flat=True))


# ---------------------------------------------------------------- language


def test_only_the_wanted_language(noa, dan):
    wish(noa, EN)
    sell(dan, "Pride and Prejudice", "Jane Austen", "RU")
    assert alerted(noa) == set()
    sell(dan, *EN)
    assert alerted(noa) == {"EN"}


def test_several_languages_each_with_its_own_title_and_author(noa, dan):
    data = wish(noa, EN, RU)
    assert data["translations"] == [as_translation(RU)]
    sell(dan, *EN)
    sell(dan, *HE)
    sell(dan, *RU)
    assert alerted(noa) == {"EN", "RU"}


def test_new_wish_finds_every_wanted_language_already_for_sale(noa, dan):
    for book in (EN, HE, RU):
        sell(dan, *book)
    wish(noa, HE, EN)
    assert alerted(noa) == {"EN", "HE"}


def test_a_language_left_empty_uses_the_main_title(noa, dan):
    wish(noa, EN, ("", "", "RU"))
    sell(dan, "Pride and Prejudice", "Jane Austen", "RU")
    assert alerted(noa) == {"RU"}


def test_changing_the_languages_updates_the_alerts(noa, dan):
    for book in (EN, HE, RU):
        sell(dan, *book)
    book = wish(noa, EN, RU)
    url = f"/api/listings/{book['id']}/"
    res = api_for(noa).patch(url, {"translations": [as_translation(HE)]}, format="json")
    assert res.data["translations"] == [as_translation(HE)]
    assert alerted(noa) == {"EN", "HE"}
    api_for(noa).patch(url, {"translations": []}, format="json")
    assert alerted(noa) == {"EN"}
    api_for(noa).patch(url, {"genres": book["genres"]}, format="json")  # languages not sent: unchanged
    assert alerted(noa) == {"EN"}


# ---------------------------------------------------------------- author


def test_same_title_by_another_author_is_not_a_match(noa, dan):
    wish(noa, EN)
    sell(dan, "Pride and Prejudice", "Someone Else", "EN")
    assert alerted(noa) == set()


@pytest.mark.parametrize(
    ("one", "other", "same"),
    [
        ("J.R.R. Tolkien", "JRR tolkien", True),
        ("J.R.R. Tolkien", "Tolkien, J. R. R.", True),
        ("J.K. Rowling", "Joanne Rowling", True),
        ("Antoine de Saint-Exupéry", "Saint Exupery", True),
        ("ג'יין אוסטן", "ג׳יין אוסטן", True),
        ("Frank Herbert", "Brian Herbert", False),
        ("Jane Austen", "", False),
        ("Jane Austen", "Джейн Остин", False),
    ],
)
def test_same_author(one, other, same):
    assert same_author(one, other) is same
    assert same_author(other, one) is same


def test_book_inside_a_bundle_needs_the_right_language_and_author(noa, dan):
    wish(noa, EN, RU)
    novels = [(EN[0], "Jane Austen"), ("Emma", "Jane Austen")]
    sell(dan, "Austen novels", "Jane Austen", "HE", bundle=novels)
    sell(dan, "Other novels", "Various", "EN", bundle=[(EN[0], "Someone Else"), ("Emma", "")])
    assert alerted(noa) == set()
    sell(dan, "Austen novels", "Jane Austen", "EN", bundle=novels)
    alert = WishlistAlert.objects.get(user=noa)
    assert (alert.in_bundle, alert.matched_title) == (True, EN[0])


def test_editing_the_books_of_a_bundle_updates_the_alerts(noa, dan):
    wish(noa, EN)
    offer = sell(dan, "Austen novels", "Jane Austen", "EN", bundle=[(EN[0], ""), ("Emma", "")])
    offer.genres.set(Genre.objects.filter(name="Classics"))
    assert alerted(noa) == {"EN"}
    items = [{"title": "Persuasion"}, {"title": "Emma"}]
    res = api_for(dan).patch(f"/api/listings/{offer.id}/", {"bundle_items": items}, format="json")
    assert res.status_code == 200, res.data
    assert alerted(noa) == set()


# ---------------------------------------------------------------- TRADE uses the same rules


def test_trade_offers_only_books_in_a_wanted_language(noa, dan):
    english, hebrew, russian = (sell(dan, *book) for book in (EN, HE, RU))
    wish(noa, EN, HE)
    assert {listing for listing, _ in find_matches(buyer=dan, seller=noa)} == {english, hebrew}


# ---------------------------------------------------------------- validation


def test_each_language_once(noa):
    wish(noa, EN, EN, expected=400)
    wish(noa, EN, HE, HE, expected=400)
    book = wish(noa, EN, HE)
    res = api_for(noa).patch(f"/api/listings/{book['id']}/", {"language": "HE"}, format="json")
    assert res.status_code == 400


def test_books_for_sale_have_one_language(noa, dan):
    offer = sell(dan, *EN)
    res = api_for(dan).patch(f"/api/listings/{offer.id}/", {"translations": [as_translation(HE)]}, format="json")
    assert res.status_code == 400
