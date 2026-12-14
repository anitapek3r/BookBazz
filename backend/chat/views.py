from django.db.models import Count, OuterRef, Prefetch, Subquery
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from . import services
from .models import Conversation, Message, Participant
from .serializers import ConversationSerializer, MessageSerializer, SendMessageSerializer, StartConversationSerializer

MESSAGES_PAGE_SIZE = 50


def conversations_for(user, include_hidden=False):
    """The user's chats, annotated with unread_count and last_message_id (one query, no N+1)."""
    mine = Participant.objects.filter(conversation=OuterRef("pk"), user=user)
    qs = Conversation.objects.filter(participants__user=user)
    if not include_hidden:
        qs = qs.filter(participants__user=user, participants__hidden=False)

    unread = (
        Message.objects.filter(conversation=OuterRef("pk"), created_at__gt=OuterRef("my_last_read"))
        .exclude(sender=user)
        .values("conversation")
        .annotate(n=Count("id"))
        .values("n")
    )
    last_message = Message.objects.filter(conversation=OuterRef("pk")).order_by("-created_at", "-id").values("id")[:1]

    return (
        qs.distinct()
        .annotate(
            my_last_read=Subquery(mine.values("last_read_at")[:1]),
            unread_count=Coalesce(Subquery(unread), 0),
            last_message_id=Subquery(last_message),
        )
        .select_related("listing")
        .prefetch_related(
            Prefetch("participants", queryset=Participant.objects.select_related("user")),
            "listing__photos",
        )
        .order_by("-last_message_at", "-id")
    )


class ConversationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin,
                          viewsets.GenericViewSet):
    """
    GET    /api/conversations/                     my chats, newest activity first
    POST   /api/conversations/  {listing_id}       message a seller (opens the existing chat if there is one)
    GET    /api/conversations/<id>/
    DELETE /api/conversations/<id>/                delete the chat for me only
    GET    /api/conversations/<id>/messages/?before=<message_id>   50 at a time, oldest first
    POST   /api/conversations/<id>/messages/       {text} and/or {image} (multipart)
    POST   /api/conversations/<id>/read/           mark everything as read
    """

    serializer_class = ConversationSerializer
    pagination_class = None
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        # Detail routes also find hidden chats, so you can still open one from a link.
        return conversations_for(self.request.user, include_hidden=self.action != "list")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["last_messages"] = getattr(self, "_last_messages", {})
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
            raise ValidationError({"detail": str(e)})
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
