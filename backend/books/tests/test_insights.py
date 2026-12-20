"""GET /api/profile/insights/ — the Explore My Stats page (genre chart) and the paged history list."""

from datetime import datetime
from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APIClient

from books import services
from books.tests.test_close_and_stats import api, dana, make, omer  # noqa: F401  (fixtures)

INSIGHTS = "/api/profile/insights/"


def close(listing, price, when):
    services.close_listing(listing, Decimal(price))
    listing.closed_at = timezone.make_aware(when)
    listing.save(update_fields=["closed_at"])


def test_genres_bought_counts_books_bundle_as_n(api, dana):
    close(make(dana, "BUY", "Dune", genres=("Science Fiction",)), "40", datetime(2026, 12, 1))
    close(
        make(dana, "BUY", "LOTR", genres=("Fantasy", "Adventure"), bundle=["A", "B", "C"]), "120", datetime(2026, 12, 2)
    )
    close(make(dana, "BUY", "Eragon", genres=("Fantasy",)), "30", datetime(2026, 12, 3))
    make(dana, "BUY", "Wished only", genres=("Romance",))  # still on the wishlist: not bought
    close(make(dana, "SELL", "Sold one", genres=("Horror",)), "20", datetime(2026, 12, 3))  # sold, not bought

    data = api.get(INSIGHTS).data
    assert data["genres_bought"] == [
        {"genre": "Fantasy", "books": 4},
        {"genre": "Adventure", "books": 3},
        {"genre": "Science Fiction", "books": 1},
    ]
    assert data["books_bought"] == 5  # the stats numbers are included too


def test_insights_are_private(dana, omer):
    close(make(omer, "BUY", "Omer's book"), "10", datetime(2026, 12, 1))
    client = APIClient()
    client.force_authenticate(dana)
    assert client.get(INSIGHTS).data["genres_bought"] == []
    assert APIClient().get(INSIGHTS).status_code == 401


def test_history_ordering_most_recent_first(api, dana):
    close(make(dana, "SELL", "Older"), "10", datetime(2026, 11, 1))
    close(make(dana, "SELL", "Newer"), "10", datetime(2026, 12, 1))
    titles = [r["title"] for r in api.get("/api/listings/", {"status": "SOLD", "ordering": "closed"}).data["results"]]
    assert titles == ["Newer", "Older"]


def test_history_ten_per_page(api, dana):
    for i in range(12):
        close(make(dana, "BUY", f"Book {i}"), "10", datetime(2026, 12, 1, i))
    first = api.get("/api/listings/", {"status": "BOUGHT", "ordering": "closed", "page_size": 10}).data
    assert first["count"] == 12 and len(first["results"]) == 10 and first["next"]
    second = api.get("/api/listings/", {"status": "BOUGHT", "ordering": "closed", "page_size": 10, "page": 2}).data
    assert len(second["results"]) == 2
    capped = api.get("/api/listings/", {"page_size": 500}).data  # can't ask for more than 28
    assert len(capped["results"]) == 12
