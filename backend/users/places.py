"""
City search through OpenStreetMap's free Nominatim API (no key), used when a seller adds a pickup city.
https://nominatim.org/release-docs/latest/api/Search/

Nominatim's usage policy: max 1 request per second, a real User-Agent, cache results, no search-as-you-type.
So the frontend searches only when the user presses "Find", results are cached for a day, and requests are
spaced at least 1 second apart across the whole server.
"""

import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request

from django.core.cache import cache
from django.utils import translation
from django.utils.translation import gettext as _

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "BookBazz/1.0 (student project; https://github.com/anitapek3r/BookBazz)"
TIMEOUT_SECONDS = 6
CACHE_SECONDS = 60 * 60 * 24
MAX_RESULTS = 6
PLACE_TYPES = {"city", "town", "village", "suburb", "hamlet", "municipality", "neighbourhood"}


class PlacesUnavailable(Exception):
    """Nominatim is down, slow or rate-limiting us."""


def _wait_for_turn():
    """Space requests at least 1 second apart (Nominatim policy). Uses the cache as a shared clock."""
    for _attempt in range(20):
        if cache.add("nominatim:lock", True, timeout=1):
            return
        time.sleep(0.1)


def _fetch(query: str, language: str) -> list:
    params = urllib.parse.urlencode(
        {"q": query, "format": "jsonv2", "addressdetails": 1, "limit": 10, "accept-language": language}
    )
    request = urllib.request.Request(f"{NOMINATIM_URL}?{params}", headers={"User-Agent": USER_AGENT})
    _wait_for_turn()
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise PlacesUnavailable(_("City search is not responding right now. Try again in a minute.")) from exc


def _short_name(item: dict) -> str:
    address = item.get("address") or {}
    for key in ("city", "town", "village", "municipality", "suburb", "hamlet"):
        if address.get(key):
            return address[key]
    return item.get("name") or item.get("display_name", "").split(",")[0]


def search_cities(query: str) -> list[dict]:
    """[{"name", "full_name", "latitude", "longitude"}] — cities/towns only, best match first."""
    query = " ".join((query or "").split())
    if len(query) < 2:
        return []
    language = translation.get_language() or "en"  # city names in the reader's language (Haifa / חיפה)
    key = f"places:{language}:" + query.lower()
    cached = cache.get(key)
    if cached is not None:
        return cached
    results, seen = [], set()
    for item in _fetch(query, language):
        kind = item.get("addresstype") or item.get("type")
        if kind not in PLACE_TYPES:
            continue
        name = _short_name(item)
        full_name = item.get("display_name", name)
        if full_name in seen:
            continue
        seen.add(full_name)
        results.append(
            {
                "name": name,
                "full_name": full_name,
                "latitude": round(float(item["lat"]), 6),
                "longitude": round(float(item["lon"]), 6),
            }
        )
        if len(results) == MAX_RESULTS:
            break
    cache.set(key, results, CACHE_SECONDS)
    return results


def distance_km(lat1, lon1, lat2, lon2) -> float:
    """Great-circle distance (haversine)."""
    lat1, lon1, lat2, lon2 = map(math.radians, map(float, (lat1, lon1, lat2, lon2)))
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def owners_near(latitude: float, longitude: float, radius_km: float) -> set[int]:
    """Ids of users with at least one pickup city within radius_km of the point."""
    from .models import PickupCity

    dlat = radius_km / 111.0  # cheap bounding box in the database first, exact distance in Python after
    dlon = radius_km / (111.0 * max(math.cos(math.radians(latitude)), 0.01))
    rows = PickupCity.objects.filter(
        latitude__range=(latitude - dlat, latitude + dlat),
        longitude__range=(longitude - dlon, longitude + dlon),
    ).values_list("user_id", "latitude", "longitude")
    return {uid for uid, lat, lon in rows if distance_km(latitude, longitude, lat, lon) <= radius_km}
