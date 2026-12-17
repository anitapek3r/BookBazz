from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from books import services
from books.models import BundleItem, Genre, Listing

User = get_user_model()
URL = "/api/market/"


@pytest.fixture
def dana(db):
    return User.objects.create_user(email="dana@example.com", password="x-Strong-pass-1", display_name="Dana")


@pytest.fixture
def omer(db):
    return User.objects.create_user(email="omer@example.com", password="x-Strong-pass-1", display_name="Omer")


@pytest.fixture
def api(omer):
    client = APIClient()
    client.force_authenticate(omer)
    return client


def make(
    owner,
    title="Book",
    author="Someone",
    library="SELL",
    price="50",
    language="EN",
    condition="GOOD",
    genres=("Fantasy",),
    bundle=None,
):
    listing = Listing.objects.create(
        owner=owner,
        library=library,
        title=title,
        author=author,
        condition=condition,
        language=language,
        price=Decimal(price),
        is_bundle=bool(bundle),
    )
    listing.genres.set(Genre.objects.filter(name__in=genres))
    for i, item in enumerate(bundle or []):
        t, a = item if isinstance(item, tuple) else (item, "")
        BundleItem.objects.create(listing=listing, title=t, author=a, position=i)
    return listing


def titles(res):
    return [r["title"] for r in res.data["results"]]


def test_requires_login(db):
    assert APIClient().get(URL).status_code == 401


def test_shows_only_active_selling_listings(api, dana):
    make(dana, "For sale")
    make(dana, "On my wishlist", library="BUY")
    services.close_listing(make(dana, "Already sold"), Decimal("10"))
    assert titles(api.get(URL)) == ["For sale"]


def test_card_fields(api, dana):
    make(dana, "Dune", bundle=None)
    card = api.get(URL).data["results"][0]
    assert card["owner"] == {"id": dana.id, "display_name": "Dana", "gender": "", "pickup_cities": []}
    assert card["genre_names"] == ["Fantasy"]
    assert card["book_count"] == 1
    assert "cover_photo" in card and "details" not in card


def test_pagination_30_per_page(api, dana):
    for i in range(65):
        make(dana, f"Book {i:02d}")
    page1 = api.get(URL).data
    assert page1["count"] == 65
    assert len(page1["results"]) == 30
    assert page1["next"] is not None
    page3 = api.get(URL, {"page": 3}).data
    assert len(page3["results"]) == 5
    assert page3["next"] is None
    # every listing appears exactly once across the pages
    seen = [r["id"] for p in (1, 2, 3) for r in api.get(URL, {"page": p}).data["results"]]
    assert len(seen) == len(set(seen)) == 65


def test_market_query_count_does_not_grow_with_results(api, dana):
    for i in range(30):
        make(dana, f"B{i}", bundle=["x", "y"])
    with CaptureQueriesContext(connection) as ctx:
        api.get(URL)
    assert len(ctx.captured_queries) <= 8  # prefetching works (no N+1 queries)


# ---------------------------------------------------------------- search


def test_search_by_title_and_author_case_insensitive(api, dana):
    make(dana, "The Hobbit", author="J.R.R. Tolkien")
    make(dana, "Dune", author="Frank Herbert")
    assert titles(api.get(URL, {"search": "hobbit"})) == ["The Hobbit"]
    assert titles(api.get(URL, {"search": "HERBERT"})) == ["Dune"]


def test_search_by_series_name(api, dana):
    make(dana, "Harry Potter", bundle=["Philosopher's Stone", "Chamber of Secrets"])
    assert titles(api.get(URL, {"search": "harry potter"})) == ["Harry Potter"]


def test_search_finds_bundle_by_book_inside_it_once(api, dana):
    make(
        dana,
        "The Lord of the Rings",
        bundle=[
            ("The Fellowship of the Ring", "Tolkien"),
            ("The Two Towers", "Tolkien"),
            ("The Return of the King", "Tolkien"),
        ],
    )
    make(dana, "Two Towers cookbook", author="Chef")
    res = api.get(URL, {"search": "two towers"})
    assert sorted(titles(res)) == ["The Lord of the Rings", "Two Towers cookbook"]
    # searching an author shared by all 3 inner books still returns the bundle only once
    assert titles(api.get(URL, {"search": "tolkien"})) == ["The Lord of the Rings"]


@pytest.mark.parametrize(
    "query",
    ["JRR tolkien", "j.r.r. TOLKIEN", "J. R. R. Tolkien", "jrrtolkien", "tolkien hobbit", "THE HOBBIT!", "hobbit, the"],
)
def test_search_ignores_capitals_spaces_and_symbols(api, dana, query):
    make(dana, "The Hobbit", author="J.R.R. Tolkien")
    make(dana, "Dune", author="Frank Herbert")
    res = api.get(URL, {"search": query})
    assert titles(res) == ["The Hobbit"]
    assert res.data["results"][0]["author"] == "J.R.R. Tolkien"  # shown as the seller typed it


def test_search_ignores_accents_both_ways(api, dana):
    make(dana, "Cien años de soledad", author="Gabriel García Márquez")
    make(dana, "Les Misérables", author="Victor Hugo")
    assert titles(api.get(URL, {"search": "Gabriel Garcia Marquez"})) == ["Cien años de soledad"]
    assert titles(api.get(URL, {"search": "anos soledad"})) == ["Cien años de soledad"]
    assert titles(api.get(URL, {"search": "misérables"})) == ["Les Misérables"]
    assert titles(api.get(URL, {"search": "MISERABLES"})) == ["Les Misérables"]


def test_search_hebrew_and_russian(api, dana):
    """Hebrew vowel points and geresh don't matter; Russian is case-insensitive even on SQLite."""
    make(dana, "הָאָרִי פּוֹטֶר", author="ג׳יי קיי רולינג", language="HE")
    make(dana, "Война и мир", author="Лев Толстой", language="RU")
    assert titles(api.get(URL, {"search": "הארי פוטר"})) == ["הָאָרִי פּוֹטֶר"]
    assert titles(api.get(URL, {"search": "גיי קיי"})) == ["הָאָרִי פּוֹטֶר"]
    assert titles(api.get(URL, {"search": "ВОЙНА"})) == ["Война и мир"]


def test_search_inside_bundle_ignores_symbols(api, dana):
    make(dana, "Harry Potter", author="J.K. Rowling", bundle=["Harry Potter and the Philosopher's Stone", "Chamber"])
    assert titles(api.get(URL, {"search": "philosophers stone"})) == ["Harry Potter"]


def test_only_symbols_searches_nothing(api, dana):
    make(dana, "Dune")
    assert api.get(URL, {"search": "!!! ..."}).data["count"] == 1  # nothing to search for -> everything


def test_editing_a_bundle_updates_what_finds_it(dana):
    client = APIClient()
    client.force_authenticate(dana)
    listing = make(dana, "Dune Saga", bundle=["Dune", "Dune Messiah"])
    res = client.patch(
        f"/api/listings/{listing.id}/",
        {"title": "Dune Saga", "bundle_items": '[{"title": "Children of Dune"}, {"title": "God Emperor"}]'},
    )
    assert res.status_code == 200, res.data
    listing.refresh_from_db()
    assert "messiah" not in listing.search_text and "godemperor" in listing.search_text


def test_migration_fills_existing_listings(dana):
    from importlib import import_module

    from django.apps import apps

    listing = make(dana, "The Hobbit", author="J.R.R. Tolkien", bundle=[("Book Two", "Ana")])
    Listing.objects.update(search_text="")
    import_module("books.migrations.0005_listing_search_text").fill_search_text(apps, None)
    listing.refresh_from_db()
    assert listing.search_text == "|thehobbit|jrrtolkien|booktwo|ana|"


def test_search_no_results(api, dana):
    make(dana, "Dune")
    assert api.get(URL, {"search": "zzz"}).data["count"] == 0


# ---------------------------------------------------------------- filters


def test_filter_language(api, dana):
    make(dana, "English", language="EN")
    make(dana, "Hebrew", language="HE")
    make(dana, "Russian", language="RU")
    assert titles(api.get(URL, {"language": "HE"})) == ["Hebrew"]
    assert sorted(titles(api.get(URL, {"language": ["HE", "RU"]}))) == ["Hebrew", "Russian"]


def test_filter_condition(api, dana):
    make(dana, "Mint", condition="NEW")
    make(dana, "Worn", condition="ACCEPTABLE")
    assert titles(api.get(URL, {"condition": "NEW"})) == ["Mint"]


def test_filter_genre_no_duplicates(api, dana):
    make(dana, "Both", genres=("Fantasy", "Classics"))
    make(dana, "Horror only", genres=("Horror",))
    fantasy, classics = Genre.objects.get(name="Fantasy"), Genre.objects.get(name="Classics")
    assert titles(api.get(URL, {"genre": fantasy.id})) == ["Both"]
    assert titles(api.get(URL, {"genre": [fantasy.id, classics.id]})) == ["Both"]  # appears once


def test_filter_bundles(api, dana):
    make(dana, "Single")
    make(dana, "Set", bundle=["a", "b"])
    assert titles(api.get(URL, {"is_bundle": "true"})) == ["Set"]
    assert titles(api.get(URL, {"is_bundle": "false"})) == ["Single"]


def test_filter_price_range(api, dana):
    for p in ("5", "20", "80"):
        make(dana, f"P{p}", price=p)
    assert titles(api.get(URL, {"min_price": 10, "max_price": 50})) == ["P20"]


def test_invalid_filter_value(api, dana):
    assert api.get(URL, {"language": "FR"}).status_code == 400


def test_filters_and_search_combine(api, dana):
    make(dana, "Dune", language="EN")
    make(dana, "Dune", language="HE")
    make(dana, "Emma", language="HE")
    res = api.get(URL, {"search": "dune", "language": "HE"})
    assert res.data["count"] == 1


# ---------------------------------------------------------------- sorting


def test_sort_by_price(api, dana):
    make(dana, "Mid", price="20")
    make(dana, "Cheap", price="5")
    make(dana, "Pricey", price="99.90")
    assert titles(api.get(URL, {"ordering": "price"})) == ["Cheap", "Mid", "Pricey"]
    assert titles(api.get(URL, {"ordering": "-price"})) == ["Pricey", "Mid", "Cheap"]


def test_default_sort_newest_first(api, dana):
    make(dana, "Old")
    make(dana, "New")
    assert titles(api.get(URL)) == ["New", "Old"]
    assert titles(api.get(URL, {"ordering": "newest"})) == ["New", "Old"]
