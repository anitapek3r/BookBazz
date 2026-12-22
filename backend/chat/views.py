from datetime import UTC, datetime

from django.db.models import Count, OuterRef, Prefetch, Q, Subquery, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext as _
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from config.throttling import PerUserThrottle
from safety.models import Block
from safety.services import blocked_pairs
from users.permissions import EmailConfirmed

from . import services, trades
from .models import Conversation, Message, Participant, TradeRequest
from .serializers import (
    ConversationSerializer,
    MessageSerializer,
    SendMessageSerializer,
    StartConversationSerializer,
    TradeAnswerSerializer,
    TradeConfirmSerializer,
    TradeSelectSerializer,
    TradeSerializer,
)

MESSAGES_PAGE_SIZE = 50
NEVER = datetime(1970, 1, 1, tzinfo=UTC)  # "cleared_at" of a chat the user hasn't deleted


class MessageThrottle(PerUserThrottle):
    scope = "message"
    rate = "40/min"


class NewChatThrottle(PerUserThrottle):
    scope = "new-chat"
    rate = "30/hour"


class NewTradeThrottle(PerUserThrottle):
    scope = "new-trade"
    rate = "30/hour"


def trades_queryset():
    return TradeRequest.objects.select_related(
        "buyer", "seller", "seller_listing", "selected_listing"
    ).prefetch_related("seller_listing__photos", "selected_listing__photos", "matched_listings__photos")


def open_trades_queryset():
    return trades_queryset().filter(status__in=TradeRequest.OPEN_STATUSES)


def conversations_for(user, include_hidden=False):
    """The user's chats, annotated with unread_count and last_message_id (one query, no N+1). Messages from before
    the user deleted the chat don't count."""
    mine = Participant.objects.filter(conversation=OuterRef("pk"), user=user)
    qs = Conversation.objects.filter(participants__user=user)
    if not include_hidden:
        qs = qs.filter(participants__user=user, participants__hidden=False).exclude(
            participants__user__in=Block.objects.filter(blocker=user).values("blocked")  # users I blocked
        )

    visible = Message.objects.filter(conversation=OuterRef("pk"), created_at__gt=OuterRef("my_cleared"))
    unread = (
        visible.filter(created_at__gt=OuterRef("my_last_read"))
        .exclude(sender=user)
        .values("conversation")
        .annotate(n=Count("id"))
        .values("n")
    )
    last_message = visible.order_by("-created_at", "-id").values("id")[:1]

    return (
        qs.distinct()
        .annotate(
            my_cleared=Coalesce(Subquery(mine.values("cleared_at")[:1]), Value(NEVER)),
            my_last_read=Subquery(mine.values("last_read_at")[:1]),
            unread_count=Coalesce(Subquery(unread), 0),
            last_message_id=Subquery(last_message),
        )
        .select_related("listing")
        .prefetch_related(
            Prefetch("participants", queryset=Participant.objects.select_related("user")),
            "listing__photos",
            Prefetch("trades", queryset=open_trades_queryset(), to_attr="open_trades"),
        )
        .order_by("-last_message_at", "-id")
    )


class ConversationViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    """
    GET    /api/conversations/                     my chats, newest activity first
    POST   /api/conversations/  {listing_id}       message a seller (opens the existing chat if there is one)
    GET    /api/conversations/<id>/
    DELETE /api/conversations/<id>/                delete the chat for me only
    GET    /api/conversations/<id>/messages/?before=<message_id>   50 at a time, oldest first
    POST   /api/conversations/<id>/messages/       {text} and/or {image} (multipart)
    POST   /api/conversations/<id>/read/           mark everything as read
    POST   /api/conversations/<id>/trade/          press TRADE (see TradeViewSet for the next steps)
    """

    serializer_class = ConversationSerializer
    pagination_class = None
    permission_classes = [IsAuthenticated, EmailConfirmed]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        # marking a chat as read is not "writing"
        return [IsAuthenticated()] if self.action == "read" else super().get_permissions()

    def get_throttles(self):
        if self.request.method != "POST":
            return []
        limits = {"create": NewChatThrottle, "messages": MessageThrottle, "trade": NewTradeThrottle}
        return [limits[self.action]()] if self.action in limits else []

    def get_queryset(self):
        # Detail routes also find hidden chats, so you can still open one from a link.
        return conversations_for(self.request.user, include_hidden=self.action != "list")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["last_messages"] = getattr(self, "_last_messages", {})
        context["blocked_pairs"] = blocked_pairs(self.request.user)
        return context

    def _with_last_messages(self, conversations):
        ids = [c.last_message_id for c in conversations if c.last_message_id]
        self._last_messages = Message.objects.in_bulk(ids)
        return conversations

    def list(self, request, *args, **kwargs):
        conversations = self._with_last_messages(list(self.get_queryset()))
        return Response(self.get_serializer(conversations, many=True).data)

    def retrieve(self, request, *args, **kwargs):
        conversation = self.get_object()
        self._with_last_messages([conversation])
        return Response(self.get_serializer(conversation).data)

    def create(self, request, *args, **kwargs):
        serializer = StartConversationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            conversation, created = services.start_conversation(request.user, serializer.validated_data["listing"])
        except services.ChatError as e:
            raise ValidationError({"detail": str(e)}) from e
        conversation = self.get_queryset().get(pk=conversation.pk)
        self._with_last_messages([conversation])
        return Response(
            self.get_serializer(conversation).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )

    def perform_destroy(self, conversation):
        services.hide_conversation(conversation, self.request.user)

    # ------------------------------------------------------------------ messages

    @action(detail=True, methods=["get", "post"])
    def messages(self, request, pk=None):
        conversation = self.get_object()
        if request.method == "POST":
            return self._send(conversation)

        me = conversation.participants.get(user=request.user)
        qs = conversation.messages.select_related("sender").order_by("-created_at", "-id")
        if me.cleared_at:
            qs = qs.filter(created_at__gt=me.cleared_at)

        before = request.query_params.get("before")
        if before:
            if not (before.isdecimal() and len(before) < 19):  # 19 digits may not fit in the database's integers
                raise ValidationError({"before": _("Send the id of a message.")})
            anchor = get_object_or_404(Message, pk=before, conversation=conversation)
            qs = qs.filter(created_at__lte=anchor.created_at).exclude(pk__gte=anchor.pk)
        else:
            services.mark_read(conversation, request.user)  # opening the chat reads it

        page = list(qs[: MESSAGES_PAGE_SIZE + 1])
        has_more = len(page) > MESSAGES_PAGE_SIZE
        page = page[:MESSAGES_PAGE_SIZE][::-1]  # oldest first, ready to display
        return Response({"results": MessageSerializer(page, many=True).data, "has_more": has_more})

    def _send(self, conversation):
        serializer = SendMessageSerializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        try:
            services.check_can_talk(conversation, self.request.user)
        except services.ChatError as e:
            raise ValidationError({"detail": str(e)}) from e
        image = serializer.validated_data.get("image")
        message = services.post_message(
            conversation,
            self.request.user,
            kind=Message.Kind.IMAGE if image else Message.Kind.TEXT,
            text=serializer.validated_data.get("text", ""),
            image=image,
        )
        return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        services.mark_read(self.get_object(), request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def trade(self, request, pk=None):
        conversation = self.get_object()
        try:
            trade = trades.start_trade(conversation, request.user)
        except trades.TradeError as e:
            raise ValidationError({"detail": str(e)}) from e
        return Response(TradeSerializer(trades_queryset().get(pk=trade.pk)).data, status=status.HTTP_201_CREATED)


class TradeViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """
    GET  /api/trades/                       trades I'm part of (?open=true for unfinished ones)
    GET  /api/trades/<id>/
    POST /api/trades/<id>/respond/  {accept: true|false}   the asked participant answers Yes / No
    POST /api/trades/<id>/select/   {listing_id}           seller picks one of the matched books
    POST /api/trades/<id>/confirm/  {approve: true|false}  buyer confirms or rejects the seller's pick
    POST /api/trades/<id>/cancel/                          either participant withdraws an open trade
    Errors: 400 = not allowed in the current state, 403 = not your turn.
    """

    serializer_class = TradeSerializer
    permission_classes = [IsAuthenticated, EmailConfirmed]
    pagination_class = None

    def get_queryset(self):
        user = self.request.user
        qs = trades_queryset().filter(Q(buyer=user) | Q(seller=user))
        if self.request.query_params.get("open") == "true":
            qs = qs.filter(status__in=TradeRequest.OPEN_STATUSES)
        return qs

    def _run(self, action_fn, *args):
        trade = self.get_object()
        try:
            trade = action_fn(trade, self.request.user, *args)
        except trades.NotYourTurn as e:
            raise PermissionDenied(str(e)) from e
        except trades.TradeError as e:
            raise ValidationError({"detail": str(e)}) from e
        return Response(TradeSerializer(self.get_queryset().get(pk=trade.pk)).data)

    def _data(self, serializer_class):
        serializer = serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @action(detail=True, methods=["post"])
    def respond(self, request, pk=None):
        return self._run(trades.respond, self._data(TradeAnswerSerializer)["accept"])

    @action(detail=True, methods=["post"])
    def select(self, request, pk=None):
        return self._run(trades.select_book, self._data(TradeSelectSerializer)["listing_id"])

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        return self._run(trades.confirm, self._data(TradeConfirmSerializer)["approve"])

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._run(trades.cancel)
