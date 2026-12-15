from django.contrib import admin

from .models import Conversation, Message, Participant, TradeRequest


class ParticipantInline(admin.TabularInline):
    model = Participant
    extra = 0


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    fields = ("created_at", "sender", "kind", "text", "image")
    readonly_fields = ("created_at",)


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "listing", "created_at", "last_message_at")
    inlines = [ParticipantInline, MessageInline]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "sender", "kind", "text", "created_at")
    list_filter = ("kind",)
    search_fields = ("text",)


@admin.register(TradeRequest)
class TradeRequestAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "conversation",
        "status",
        "buyer",
        "seller",
        "seller_listing",
        "selected_listing",
        "created_at",
    )
    list_filter = ("status",)
