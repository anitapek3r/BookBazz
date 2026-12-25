import logging
from collections.abc import Mapping

from django.utils.translation import gettext as _
from rest_framework import serializers, status
from rest_framework.exceptions import Throttled
from rest_framework.generics import GenericAPIView
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from books.drafts import mark_owned
from books.models import Genre
from books.serializers import MarketListingSerializer
from config.visitors import client_ip
from users.passwords import is_demo

from . import agent, cover, gemini, shelf, site_help

log = logging.getLogger(__name__)


class ReaderThrottle(UserRateThrottle):
    """Per reader. The demo account is shared by all visitors, so there each address counts as a reader."""

    def get_cache_key(self, request, view):
        ident = f"demo-{client_ip(request)}" if is_demo(request.user) else request.user.pk
        return self.cache_format % {"scope": self.scope, "ident": ident}


class BazzDayThrottle(ReaderThrottle):
    scope = "ai-bazz-day"
    rate = "100/day"


class AgentThrottle(ReaderThrottle):
    scope = "ai-suggest"
    rate = "10/min"  # keeps one user from using up the shared AI credits


class AskThrottle(ReaderThrottle):
    scope = "ai-ask"
    rate = "12/min"


class CoverThrottle(ReaderThrottle):
    scope = "ai-cover"
    rate = "6/min"


class CoverDayThrottle(ReaderThrottle):
    scope = "ai-cover-day"
    rate = "60/day"


class ShelfMinuteThrottle(ReaderThrottle):
    scope = "ai-shelf-minute"
    rate = "3/min"


class ShelfDayThrottle(ReaderThrottle):
    scope = "ai-shelf-day"
    rate = "20/day"  # a shelf is the biggest picture we send, so the most expensive one


class SuggestRequestSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(
        choices=agent.MODES, help_text='"like" = something I\'ll like, "new" = a new genre, "random" = random books'
    )
    genre = serializers.PrimaryKeyRelatedField(
        queryset=Genre.objects.all(),
        required=False,
        allow_null=True,
        default=None,
        help_text='Only for "random": a genre id, or null/omitted for any genre',
    )
    genres = serializers.PrimaryKeyRelatedField(
        queryset=Genre.objects.all(),
        many=True,
        required=False,
        default=list,
        help_text='Only for "like": the genre ids the reader chose (one or more; empty = any genre)',
    )
    language = serializers.ChoiceField(choices=agent.LANGUAGES)
    exclude = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=2**63 - 1),
        required=False,
        default=list,
        max_length=60,
        help_text="Listing ids already shown (Show me more)",
    )


def bazz_unavailable(error) -> Response:
    """No key, no credits, network...: the reason goes to the server log, the reader gets a friendly sentence."""
    log.warning("Bazz can't answer: %s", error)
    return Response(
        {"detail": _("Bazz can't answer right now. Try again in a few minutes.")},
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


class BazzView(GenericAPIView):
    def throttled(self, request, wait):
        raise Throttled(detail=_("That's a lot of questions for one mascot. Try again later."))


def cards(suggestions, request) -> list[dict]:
    """Bazz's picks as market cards with the reason."""
    context = {"request": request}
    return [
        {"listing": MarketListingSerializer(s["listing"], context=context).data, "reason": s["reason"]}
        for s in suggestions
    ]


class AgentSuggestView(BazzView):
    """
    POST /api/agent/suggest/  {"mode": "like"|"new"|"random", "language": "EN"|"HE"|"RU"|"OTHER"|"ANY",
                               "genre": <id>|null (random only), "genres": [ids] (like only), "exclude": [ids]?}
    -> {"source": "ai"|"random", "message": str,
        "suggestions": [{"listing": <market card>, "reason": str}]}   (0-3, always books for sale right now)
    503 = the AI isn't available ("random" works without it)
    """

    serializer_class = SuggestRequestSerializer

    def get_throttles(self):
        data = self.request.data
        random = isinstance(data, Mapping) and data.get("mode") == "random"  # no AI, so it doesn't use up the day
        return [AgentThrottle()] if random else [AgentThrottle(), BazzDayThrottle()]

    def post(self, request):
        params = SuggestRequestSerializer(data=request.data)
        params.is_valid(raise_exception=True)
        data = params.validated_data
        try:
            result = agent.suggest(
                request.user, data["mode"], data["language"], data["exclude"], data["genre"], data["genres"]
            )
        except gemini.AIUnavailable as e:
            return bazz_unavailable(e)
        return Response(
            {
                "source": result["source"],
                "message": result["message"],
                "suggestions": cards(result["suggestions"], request),
            }
        )


class AskRequestSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=site_help.MAX_QUESTION)
    history = serializers.ListField(child=serializers.DictField(), required=False, default=list, max_length=20)


class AgentAskView(BazzView):
    """
    POST /api/agent/ask/  {"question": str, "history": [{"from": "me"|"bazz", "text": str}]?}
    -> {"answer": str, "suggestions": [{"listing": <market card>, "reason": str}],
        "market_query": str}
    Bazz answers a question about the site (no suggestions), or finds up to 3 books described in plain words;
    market_query = the Market address that shows all of them ("" if there are no more).
    503 = the AI isn't available
    """

    serializer_class = AskRequestSerializer
    throttle_classes = [AskThrottle, BazzDayThrottle]

    def post(self, request):
        params = AskRequestSerializer(data=request.data)
        params.is_valid(raise_exception=True)
        try:
            result = site_help.ask(request.user, params.validated_data["question"], params.validated_data["history"])
        except gemini.AIUnavailable as e:
            return bazz_unavailable(e)
        return Response({**result, "suggestions": cards(result["suggestions"], request)})


def photo_problem(image) -> Response | None:
    """The 400 answer for a missing or too big photo, or None if it can be read."""
    if not image:
        return Response({"image": [_("No file was submitted.")]}, status=status.HTTP_400_BAD_REQUEST)
    if image.size > 10 * 1024 * 1024:
        return Response({"detail": _("The photo is too big (max 10 MB).")}, status=status.HTTP_400_BAD_REQUEST)
    return None


class ReadCoverView(GenericAPIView):
    """
    POST /api/ai/read-cover/  multipart {image}
    -> {"title", "series", "author", "language", "genre_ids", "genre_names"}   read from a photo of the front cover.
    422 = no cover could be read · 503 = the AI isn't available (no key, quota used up, network)
    """

    parser_classes = [MultiPartParser]
    throttle_classes = [CoverThrottle, CoverDayThrottle]

    def post(self, request):
        image = request.FILES.get("image")
        if problem := photo_problem(image):
            return problem
        try:
            return Response(cover.read_cover(image))
        except cover.NotACover:
            return Response(
                {"detail": _("No book cover could be read in this photo. Try a sharp photo of the front cover.")},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except gemini.AIUnavailable as e:
            log.warning("Reading a cover failed: %s", e)
            return Response(
                {
                    "detail": _(
                        "Reading a cover needs the AI, which isn't available right now. Scan the barcode or type the title."
                    )
                },  # noqa: E501
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )


class ReadShelfView(GenericAPIView):
    """
    POST /api/ai/read-shelf/  multipart {image}
    -> {"books": [{"title", "author", "language", "owned"}]}   the books whose spines could be read (1-40). Nothing is
    saved. owned = the reader already has this book for sale or as a draft.
    422 = not a picture, or no book could be read · 429 = too many photos · 503 = the AI isn't available
    """

    parser_classes = [MultiPartParser]
    throttle_classes = [ShelfMinuteThrottle, ShelfDayThrottle]

    def throttled(self, request, wait):
        # our own sentence: the usual one would say "available in 71000 seconds"
        raise Throttled(detail=_("You've reached the limit for shelf photos. Try again later."))

    def post(self, request):
        image = request.FILES.get("image")
        if problem := photo_problem(image):
            return problem
        try:
            return Response({"books": mark_owned(request.user, shelf.read_shelf(image))})
        except shelf.NoBooks:
            return Response(
                {"detail": _("No books could be read in this photo. Try a sharp, closer photo with good light.")},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except gemini.AIUnavailable as e:
            log.warning("Reading a shelf failed: %s", e)
            return Response(
                {"detail": _("Reading a shelf needs the AI, which isn't available right now.")},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
