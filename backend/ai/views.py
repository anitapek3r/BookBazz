from rest_framework import serializers, status
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response

from books import isbn as isbn_lookup
from books.models import Genre
from books.serializers import MarketListingSerializer
from config.throttling import PerUserThrottle

from . import agent, details, gemini


class AgentThrottle(PerUserThrottle):
    scope = "agent"
    rate = "10/min"  # keeps one user from using up the shared free Gemini quota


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
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
        max_length=60,
        help_text="Listing ids already shown (Show me more)",
    )


class AgentSuggestView(GenericAPIView):
    """
    POST /api/agent/suggest/  {"mode": "like"|"new"|"random", "language": "EN"|"HE"|"RU"|"OTHER"|"ANY",
                               "genre": <id>|null (random only), "genres": [ids] (like only), "exclude": [ids]?}
    -> {"source": "gemini"|"builtin"|"random", "ai_enabled": bool, "message": str,
        "suggestions": [{"listing": <market card>, "reason": str}]}   (0-3, always books for sale right now)
    """

    serializer_class = SuggestRequestSerializer
    throttle_classes = [AgentThrottle]

    def post(self, request):
        params = SuggestRequestSerializer(data=request.data)
        params.is_valid(raise_exception=True)
        data = params.validated_data
        result = agent.suggest(
            request.user, data["mode"], data["language"], data["exclude"], data["genre"], data["genres"]
        )
        context = {"request": request}
        return Response(
            {
                "source": result["source"],
                "ai_enabled": gemini.enabled(),
                "message": result["message"],
                "suggestions": [
                    {"listing": MarketListingSerializer(s["listing"], context=context).data, "reason": s["reason"]}
                    for s in result["suggestions"]
                ],
            }
        )


class IsbnDetailsView(GenericAPIView):
    """
    GET /api/isbn/<isbn>/details/ -> {"details": str, "source": "gemini"|"description"|"none"}
    A short "Details" text for the Add Book form, written from the book's description. 400 / 404 / 503 like the lookup.
    """

    throttle_classes = [AgentThrottle]

    def get(self, request, isbn):
        try:
            return Response(details.listing_details(isbn))
        except isbn_lookup.InvalidIsbn as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except isbn_lookup.IsbnNotFound as e:
            return Response({"detail": str(e)}, status=status.HTTP_404_NOT_FOUND)
        except isbn_lookup.LookupUnavailable as e:
            return Response({"detail": str(e)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
