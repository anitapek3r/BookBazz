from django.contrib.auth import get_user_model
from django.db.models import Q
from django.db.models.functions import Lower
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.filters import SearchFilter
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend

from .models import MAX_PHOTOS, MIN_PHOTOS, Genre, Listing, ListingPhoto
from .permissions import IsOwnerOrReadOnly
from . import isbn as isbn_lookup
from . import services
from .filters import MarketFilter, MarketOrderingFilter
from .serializers import (
    CloseListingSerializer,
    GenreSerializer,
    ListingPhotoSerializer,
    ListingSerializer,
    MarketListingSerializer,
    PhotoUploadSerializer,
    StatsSerializer,
)

# ?ordering= values for a user's library (A-Z by title or author, case-insensitive)
LIBRARY_ORDERING = {
    "title": [Lower("title").asc()],
    "-title": [Lower("title").desc()],
    "author": [Lower("author").asc(), Lower("title").asc()],
    "-author": [Lower("author").desc(), Lower("title").asc()],
    "newest": ["-created_at"],
    "oldest": ["created_at"],
}


class GenreListView(generics.ListAPIView):
    """GET /api/genres/ — the fixed list of genres for the Add Book form and filters."""

    queryset = Genre.objects.all()
    serializer_class = GenreSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None


class ListingViewSet(viewsets.ModelViewSet):
    """
    /api/listings/          GET   = my listings (?library=SELL|BUY &status= &ordering=title|-title|author|-author|newest)
                            POST  = add a book or bundle (multipart, with uploaded_photos)
    /api/listings/<id>/     GET   = one listing (mine, or anyone's active listing)
                            PATCH = edit my listing     DELETE = delete my listing
    /api/listings/<id>/photos/            POST   = add a photo (field: image)
    /api/listings/<id>/photos/<photo_id>/ DELETE = remove a photo
    /api/listings/<id>/close/   POST {final_price} = mark Sold (Selling) / Bought (Buying)
    /api/listings/<id>/reopen/  POST = undo Sold/Bought
    """

    serializer_class = ListingSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrReadOnly]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def base_queryset(self):
        return Listing.objects.select_related("owner").prefetch_related("genres", "photos", "bundle_items")

    def get_queryset(self):
        user = self.request.user
        qs = self.base_queryset()

        if self.action != "list":
            # Detail views: all my own listings, plus anyone's ACTIVE listing (selling or wishlist —
            # libraries are public). Sold/bought history stays private to its owner.
            return qs.filter(Q(owner=user) | Q(status=Listing.Status.ACTIVE))

        qs = qs.filter(owner=user)
        params = self.request.query_params

        library = params.get("library")
        if library:
            if library not in Listing.Library.values:
                raise ValidationError({"library": "Use SELL or BUY."})
            qs = qs.filter(library=library)

        listing_status = params.get("status")
        if listing_status:
            if listing_status not in Listing.Status.values:
                raise ValidationError({"status": "Use ACTIVE, SOLD or BOUGHT."})
            qs = qs.filter(status=listing_status)

        ordering = params.get("ordering", "newest")
        if ordering not in LIBRARY_ORDERING:
            raise ValidationError({"ordering": f"Use one of: {', '.join(LIBRARY_ORDERING)}."})
        return qs.order_by(*LIBRARY_ORDERING[ordering])

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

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
            services.close_listing(listing, serializer.validated_data["final_price"])
        except services.ListingStateError as e:
            raise ValidationError({"detail": str(e)})
        return Response(self.get_serializer(listing).data)

    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        listing = self._owned()
        try:
            services.reopen_listing(listing)
        except services.ListingStateError as e:
            raise ValidationError({"detail": str(e)})
        return Response(self.get_serializer(listing).data)

    # ------------------------------------------------------------------ photos

    @action(detail=True, methods=["post"], url_path="photos")
    def add_photo(self, request, pk=None):
        listing = self.get_object()
        if listing.photos.count() >= MAX_PHOTOS:
            raise ValidationError({"image": f"A listing can have at most {MAX_PHOTOS} photos."})
        serializer = PhotoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        last = listing.photos.order_by("-position").first()
        photo = ListingPhoto.objects.create(
            listing=listing, image=serializer.validated_data["image"], position=(last.position + 1) if last else 0
        )
        return Response(ListingPhotoSerializer(photo, context={"request": request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["delete"], url_path=r"photos/(?P<photo_id>\d+)")
    def delete_photo(self, request, pk=None, photo_id=None):
        listing = self.get_object()
        photo = get_object_or_404(ListingPhoto, pk=photo_id, listing=listing)
        if listing.photos.count() <= MIN_PHOTOS:
            raise ValidationError({"image": f"A listing must keep at least {MIN_PHOTOS} photo."})
        photo.image.delete(save=False)
        photo.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class StatsView(generics.GenericAPIView):
    """GET /api/profile/stats/ — the logged-in user's dashboard numbers."""

    serializer_class = StatsSerializer

    def get(self, request):
        return Response(StatsSerializer(services.user_stats(request.user)).data)


class MarketView(generics.ListAPIView):
    """
    GET /api/market/ — every ACTIVE listing in anyone's Selling library, 30 per page.

    ?search=     title, series name, author — also the books *inside* bundles (bundle returned once)
    ?language= ?condition= ?genre= ?is_bundle= ?min_price= ?max_price=   (see books/filters.py)
    ?ordering=price | -price | newest (default)
    ?page=2
    """

    serializer_class = MarketListingSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, MarketOrderingFilter]
    filterset_class = MarketFilter
    search_fields = ["title", "author", "bundle_items__title", "bundle_items__author"]
    ordering_fields = ["price", "created_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return (
            Listing.objects.filter(library=Listing.Library.SELL, status=Listing.Status.ACTIVE)
            .select_related("owner")
            .prefetch_related("genres", "photos", "bundle_items")
        )


class IsbnLookupView(generics.GenericAPIView):
    """
    GET /api/isbn/<isbn>/ — look up a scanned/typed ISBN on Open Library to pre-fill the Add Book form.
    400 invalid ISBN · 404 not found · 503 Open Library unavailable.
    """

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
    Another user's public libraries: their ACTIVE Selling library and Buying library (wishlist), 30 per page.
    """

    serializer_class = MarketListingSerializer

    def get_queryset(self):
        params = self.request.query_params
        library = params.get("library", Listing.Library.SELL)
        if library not in Listing.Library.values:
            raise ValidationError({"library": "Use SELL or BUY."})
        ordering = params.get("ordering", "newest")
        if ordering not in LIBRARY_ORDERING:
            raise ValidationError({"ordering": f"Use one of: {', '.join(LIBRARY_ORDERING)}."})
        owner = get_object_or_404(get_user_model(), pk=self.kwargs["user_id"], is_active=True)
        return (
            Listing.objects.filter(owner=owner, library=library, status=Listing.Status.ACTIVE)
            .select_related("owner")
            .prefetch_related("genres", "photos", "bundle_items")
            .order_by(*LIBRARY_ORDERING[ordering], "-id")
        )
