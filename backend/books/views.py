from django.contrib.auth import get_user_model
from django.db.models import Q
from django.db.models.functions import Lower
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext as _
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import Throttled, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from config.visitors import ReaderThrottle
from users import places

from . import alerts, covers, drafts, services
from . import isbn as isbn_lookup
from .filters import MarketFilter, MarketOrderingFilter
from .models import MAX_PHOTOS, Genre, Listing, ListingPhoto, WishlistAlert
from .permissions import IsOwnerOrReadOnly
from .serializers import (
    AlertIdsSerializer,
    CloseListingSerializer,
    GenreSerializer,
    InsightsSerializer,
    ListingPhotoSerializer,
    ListingSerializer,
    MarketListingSerializer,
    PhotoUploadSerializer,
    StatsSerializer,
    WishlistAlertSerializer,
)

# ?ordering= values for a user's library (A-Z by title or author, case-insensitive)
LIBRARY_ORDERING = {
    "title": [Lower("title").asc()],
    "-title": [Lower("title").desc()],
    "author": [Lower("author").asc(), Lower("title").asc()],
    "-author": [Lower("author").desc(), Lower("title").asc()],
    "newest": ["-created_at"],
    "oldest": ["created_at"],
    "closed": ["-closed_at", "-id"],  # history: most recently sold/bought first
}


class GenreListView(generics.ListAPIView):
    """GET /api/genres/ — the fixed list of genres for the Add Book form and filters."""

    queryset = Genre.objects.all()
    serializer_class = GenreSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None


class ListingPagination(PageNumberPagination):
    """28 per page by default (7 full rows of 4); ?page_size= (max 28) lets the history list ask for 10."""

    page_size = 28
    page_size_query_param = "page_size"
    max_page_size = 28


class NewBookThrottle(ReaderThrottle):
    scope = "new-books"
    rate = "60/hour"  # each can bring 10 photos; a whole shelf of drafts counts once


class PhotoThrottle(ReaderThrottle):
    scope = "photos"
    rate = "300/hour"


class ListingViewSet(viewsets.ModelViewSet):
    """
    /api/listings/          GET   = my listings (?library=SELL|BUY &status= &ordering=title|-title|author|-author|newest)
                            POST  = add a book or bundle (multipart, with uploaded_photos)
    /api/listings/<id>/     GET   = one listing (mine, or anyone's active listing)
                            PATCH = edit my listing     DELETE = delete my listing
    /api/listings/<id>/photos/            POST   = add a photo (field: image)
    /api/listings/<id>/photos/<photo_id>/ PATCH  = replace its picture (field: image)   DELETE = remove a photo
    /api/listings/<id>/photos/<photo_id>/cover/   POST = make it the cover (first photo)
    /api/listings/<id>/photos/<photo_id>/rotate/  POST = turn it a quarter to the right
    /api/listings/<id>/close/   POST {final_price} or {traded: true} = mark Sold (Selling) / Bought (Buying)
    /api/listings/<id>/reopen/  POST = undo Sold/Bought
    /api/listings/drafts/       POST {books: [{title, author, language}]} = save books from a shelf photo as drafts
    /api/listings/<id>/publish/ POST = save a draft's form and put it up for sale
    """

    serializer_class = ListingSerializer
    pagination_class = ListingPagination
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrReadOnly]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_throttles(self):
        if self.action in ("create", "save_drafts"):
            return [NewBookThrottle()]
        if self.action in ("add_photo", "change_photo", "rotate_photo"):
            return [PhotoThrottle()]
        return []

    def throttled(self, request, wait):
        raise Throttled(detail=_("That's a lot of books and photos at once. Try again in an hour."))

    def get_serializer(self, *args, **kwargs):
        if self.action == "partial_update" and args and args[0].status == Listing.Status.DRAFT:
            return drafts.DraftEditSerializer(*args, context=self.get_serializer_context(), **kwargs)
        return super().get_serializer(*args, **kwargs)

    def base_queryset(self):
        return Listing.objects.select_related("owner").prefetch_related(
            "genres", "photos", "bundle_items", "translations", "owner__pickup_cities"
        )

    def get_queryset(self):
        user = self.request.user
        qs = self.base_queryset()

        if self.action != "list":
            # Detail views: all my own listings, plus anyone's ACTIVE listing (selling or wishlist —
            # libraries are public). Sold/bought history stays private to its owner.
            return qs.filter(Q(owner=user) | Q(pk__in=Listing.objects.visible_to(user).values("pk")))

        qs = qs.filter(owner=user)
        params = self.request.query_params

        library = params.get("library")
        if library:
            if library not in Listing.Library.values:
                raise ValidationError({"library": _("Use SELL or BUY.")})
            qs = qs.filter(library=library)

        listing_status = params.get("status")
        if listing_status:
            if listing_status not in Listing.Status.values:
                raise ValidationError({"status": _("Use ACTIVE, SOLD, BOUGHT, HIDDEN or DRAFT.")})
            qs = qs.filter(status=listing_status)

        ordering = params.get("ordering", "newest")
        if ordering not in LIBRARY_ORDERING:
            raise ValidationError({"ordering": _("Use one of: {choices}.").format(choices=", ".join(LIBRARY_ORDERING))})
        return qs.order_by(*LIBRARY_ORDERING[ordering])

    def perform_create(self, serializer):
        listing = serializer.save(owner=self.request.user)
        if not listing.cover_url and not listing.photos.exists():
            services.refresh_cover(listing)  # wishlist book, no cover picked: use Open Library's best match
        covers.warm([listing.cover_url])
        alerts.sync_listing(listing)  # a wished book is now for sale / a new wish is already for sale

    def perform_update(self, serializer):
        before = (serializer.instance.title, serializer.instance.author, serializer.instance.isbn)
        listing = serializer.save()
        picked = "cover_url" in serializer.validated_data
        if not picked and (listing.title, listing.author, listing.isbn) != before:
            services.refresh_cover(listing)
        covers.warm([listing.cover_url])
        alerts.sync_listing(listing)  # the title or the books in the bundle may have changed

    def perform_destroy(self, listing):
        services.delete_listing(listing)

    # ------------------------------------------------------------------ drafts

    @action(detail=False, methods=["post"], url_path="drafts")
    def save_drafts(self, request):
        serializer = drafts.DraftsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            created = drafts.create_drafts(request.user, serializer.validated_data["books"])
        except drafts.TooManyDrafts as e:
            raise ValidationError({"detail": str(e)}) from e
        ids = [listing.pk for listing in reversed(created)]  # in the order they were sent
        return Response({"created": len(created), "ids": ids}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        listing = self._owned()
        try:
            drafts.publish(request.user, listing.pk, request.data, self.get_serializer_context())
        except services.ListingStateError as e:
            raise ValidationError({"detail": str(e)}) from e
        return Response(self.get_serializer(self.get_object()).data)

    # ------------------------------------------------------------------ sold / bought

    def _owned(self):
        listing = self.get_object()
        if listing.owner_id != self.request.user.id:
            self.permission_denied(self.request, message="Only the owner can do this.")
        return listing

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        listing = self._owned()
        serializer = CloseListingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            services.close_listing(listing, **serializer.validated_data)
        except services.ListingStateError as e:
            raise ValidationError({"detail": str(e)}) from e
        return Response(self.get_serializer(listing).data)

    @action(detail=True, methods=["post"], url_path="final-price")
    def final_price(self, request, pk=None):
        listing = self._owned()
        serializer = CloseListingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            services.change_final_price(listing, **serializer.validated_data)
        except services.ListingStateError as e:
            raise ValidationError({"detail": str(e)}) from e
        return Response(self.get_serializer(self.get_object()).data)

    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        listing = self._owned()
        try:
            services.reopen_listing(listing)
        except services.ListingStateError as e:
            raise ValidationError({"detail": str(e)}) from e
        return Response(self.get_serializer(listing).data)

    # ------------------------------------------------------------------ photos

    def _with_photos(self):
        """My listing, if its photos can be changed."""
        listing = self.get_object()
        if listing.status == Listing.Status.HIDDEN:
            raise ValidationError({"detail": _("A moderator removed this listing. You can only delete it.")})
        return listing

    @action(detail=True, methods=["post"], url_path="photos")
    def add_photo(self, request, pk=None):
        listing = self._with_photos()
        if listing.photos.count() >= MAX_PHOTOS:
            raise ValidationError({"image": _("A listing can have at most {max} photos.").format(max=MAX_PHOTOS)})
        serializer = PhotoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        last = listing.photos.order_by("-position").first()
        photo = ListingPhoto.objects.create(
            listing=listing, image=serializer.validated_data["image"], position=(last.position + 1) if last else 0
        )
        return Response(
            ListingPhotoSerializer(photo, context={"request": request}).data, status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["patch", "delete"], url_path=r"photos/(?P<photo_id>\d+)")
    def change_photo(self, request, pk=None, photo_id=None):
        listing = self._with_photos()
        photo = get_object_or_404(ListingPhoto, pk=photo_id, listing=listing)
        if request.method == "PATCH":  # the same photo with another background: keeps its place in the list
            serializer = PhotoUploadSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            services.replace_photo(photo, serializer.validated_data["image"])
            return Response(ListingPhotoSerializer(photo, context={"request": request}).data)
        if listing.photos.count() <= listing.min_photos:
            raise ValidationError({"image": _("A book for sale must keep at least one photo.")})
        services.delete_photo(photo)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path=r"photos/(?P<photo_id>\d+)/cover")
    def set_cover(self, request, pk=None, photo_id=None):
        photo = get_object_or_404(ListingPhoto, pk=photo_id, listing=self._with_photos())
        photos = services.make_cover(photo)
        return Response(ListingPhotoSerializer(photos, many=True, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path=r"photos/(?P<photo_id>\d+)/rotate")
    def rotate_photo(self, request, pk=None, photo_id=None):
        photo = get_object_or_404(ListingPhoto, pk=photo_id, listing=self._with_photos())
        services.rotate_photo(photo)
        return Response(ListingPhotoSerializer(photo, context={"request": request}).data)


class CoverSearchThrottle(ReaderThrottle):
    scope = "cover-search"
    rate = "30/min"


class CoverSearchView(generics.GenericAPIView):
    """
    GET /api/covers/search/?title=dune&author=herbert — covers from Open Library to choose from for a wishlist book.
    -> {"results": [{cover_url, thumb_url, title, author, year}]}   (up to 12)   · 503 if Open Library is down
    """

    throttle_classes = [CoverSearchThrottle]

    def get(self, request):
        title = request.query_params.get("title", "")
        if len(title.strip()) < 2:
            raise ValidationError({"title": _("Type at least 2 letters of the title.")})
        try:
            results = covers.search_covers(title, request.query_params.get("author", ""))
        except isbn_lookup.LookupUnavailable:
            return Response(
                {"detail": _("Open Library is not responding. Try again, or upload your own photo.")},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({"results": results})


class StatsView(generics.GenericAPIView):
    """GET /api/profile/stats/ — the logged-in user's dashboard numbers."""

    serializer_class = StatsSerializer

    def get(self, request):
        return Response(StatsSerializer(services.user_stats(request.user)).data)


class InsightsView(generics.GenericAPIView):
    """
    GET /api/profile/insights/ — the Explore My Stats page: the dashboard numbers plus
    genres_bought [{genre, books}] (a bundle counts its number of books).
    """

    serializer_class = InsightsSerializer

    def get(self, request):
        return Response(InsightsSerializer(services.user_insights(request.user)).data)


class MarketView(generics.ListAPIView):
    """
    GET /api/market/ — every ACTIVE listing in anyone's Selling library, 28 per page.

    ?search=     title, series name, author — also the books *inside* bundles (bundle returned once)
    ?language= ?condition= ?genre= ?is_bundle= ?min_price= ?max_price=   (see books/filters.py)
    ?near_lat=32.79&near_lon=34.99&radius_km=25   only sellers with a pickup city within that distance
    ?ordering=price | -price | newest (default)
    ?page=2
    """

    serializer_class = MarketListingSerializer
    filter_backends = [DjangoFilterBackend, MarketOrderingFilter]
    filterset_class = MarketFilter
    ordering_fields = ["price", "created_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        qs = (
            Listing.objects.visible_to(self.request.user)
            .filter(library=Listing.Library.SELL)
            .select_related("owner")
            .prefetch_related("genres", "photos", "bundle_items", "owner__pickup_cities")
        )
        near = near_point(self.request.query_params)
        if near:
            qs = qs.filter(owner_id__in=places.owners_near(*near))
        return qs


MAX_RADIUS_KM = 200


def near_point(params):
    """(lat, lon, radius_km) from ?near_lat=&near_lon=&radius_km= (default 25 km), or None if not given."""
    if "near_lat" not in params and "near_lon" not in params:
        return None
    try:
        lat, lon = float(params["near_lat"]), float(params["near_lon"])
        radius = float(params.get("radius_km", 25))
    except (KeyError, ValueError):
        raise ValidationError({"near": _("near_lat and near_lon must both be numbers.")}) from None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or not (0 < radius <= MAX_RADIUS_KM):
        raise ValidationError(
            {"near": _("Invalid point, or radius not between 1 and {max} km.").format(max=MAX_RADIUS_KM)}
        )
    return lat, lon, radius


class IsbnThrottle(ReaderThrottle):
    scope = "isbn"
    rate = "30/min"  # protects the free book databases


class IsbnLookupView(generics.GenericAPIView):
    """
    GET /api/isbn/<isbn>/ — look up a scanned/typed ISBN on Open Library to pre-fill the Add Book form.
    400 invalid ISBN · 404 not found · 503 Open Library unavailable.
    """

    throttle_classes = [IsbnThrottle]

    def get(self, request, isbn):
        try:
            return Response(isbn_lookup.lookup_isbn(isbn))
        except isbn_lookup.InvalidIsbn as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except isbn_lookup.IsbnNotFound as e:
            return Response({"detail": str(e)}, status=status.HTTP_404_NOT_FOUND)
        except isbn_lookup.LookupUnavailable as e:
            return Response({"detail": str(e)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)


class UserLibraryView(generics.ListAPIView):
    """
    GET /api/users/<user_id>/listings/?library=SELL|BUY&ordering=title|-title|author|-author|newest
    Another user's public libraries: their ACTIVE Selling library and Buying library (wishlist), 28 per page.
    """

    serializer_class = MarketListingSerializer

    def get_queryset(self):
        params = self.request.query_params
        library = params.get("library", Listing.Library.SELL)
        if library not in Listing.Library.values:
            raise ValidationError({"library": _("Use SELL or BUY.")})
        ordering = params.get("ordering", "newest")
        if ordering not in LIBRARY_ORDERING:
            raise ValidationError({"ordering": _("Use one of: {choices}.").format(choices=", ".join(LIBRARY_ORDERING))})
        owner = get_object_or_404(get_user_model(), pk=self.kwargs["user_id"], is_active=True)
        return (
            Listing.objects.visible_to(self.request.user)
            .filter(owner=owner, library=library)
            .select_related("owner")
            .prefetch_related("genres", "photos", "bundle_items", "owner__pickup_cities")
            .order_by(*LIBRARY_ORDERING[ordering], "-id")
        )


# ---------------------------------------------------------------------- wishlist alerts


class AlertListView(APIView):
    """
    GET    /api/alerts/ -> {unseen_count, results: [30 newest alerts]}: books from my wishlist that are for sale.
    DELETE /api/alerts/ -> delete ("Clear all") every alert of mine -> {unseen_count: 0}.
    """

    def delete(self, request):
        WishlistAlert.objects.filter(user=request.user, dismissed_at__isnull=True).update(dismissed_at=timezone.now())
        return Response({"unseen_count": alerts.unseen_count(request.user)})

    def get(self, request):
        latest = alerts.visible(request.user)[:30]
        return Response(
            {
                "unseen_count": alerts.unseen_count(request.user),
                "results": WishlistAlertSerializer(latest, many=True, context={"request": request}).data,
            }
        )


class AlertReadView(APIView):
    """POST /api/alerts/read/ {ids?: [..]} -> marks those alerts (or all of mine) as seen -> {unseen_count}."""

    def post(self, request):
        mine = WishlistAlert.objects.filter(user=request.user, seen_at__isnull=True)
        body = AlertIdsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        ids = body.validated_data["ids"]
        if ids is not None:
            mine = mine.filter(id__in=ids)
        mine.update(seen_at=timezone.now())
        return Response({"unseen_count": alerts.unseen_count(request.user)})


class AlertDismissView(APIView):
    """
    DELETE /api/alerts/<id>/ -> delete one of my alerts;  DELETE /api/alerts/ (AlertListView) -> delete all of them.
    Deleted alerts are hidden for good (books.alerts: dismissed_at) -> {unseen_count}.
    """

    def delete(self, request, pk):
        alert = get_object_or_404(WishlistAlert, pk=pk, user=request.user, dismissed_at__isnull=True)
        alert.dismissed_at = timezone.now()
        alert.save(update_fields=["dismissed_at"])
        return Response({"unseen_count": alerts.unseen_count(request.user)})
