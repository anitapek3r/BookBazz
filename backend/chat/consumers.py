from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .services import user_group

UNAUTHORIZED = 4001  # custom close code: the frontend should refresh the token and reconnect


class ChatConsumer(AsyncJsonWebsocketConsumer):
    """
    One WebSocket per logged-in browser tab: ws(s)://<host>/ws/chat/?token=<access JWT>

    Server -> client events:
        {"type": "message", "conversation_id": 12, "message": {...same shape as the REST API...}}
        {"type": "trade",   "conversation_id": 12, "trade":   {...same shape as /api/trades/<id>/...}}
        {"type": "alert",   "alert": {...same shape as /api/alerts/...}, "unseen_count": 3}   (wishlist alerts)
    Client -> server:
        {"type": "ping"}  ->  {"type": "pong"}      (keep-alive; messages are SENT through the REST API)
    """

    async def connect(self):
        user = self.scope.get("user")
        if user is None or not user.is_authenticated:
            # accept first: a socket refused before that always closes with 1006 in a browser, never with our code
            await self.accept()
            await self.close(code=UNAUTHORIZED)
            return
        self.group = user_group(user.id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, "group"):
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") == "ping":
            await self.send_json({"type": "pong"})

    async def chat_message(self, event):
        """Handler for group_send({"type": "chat.message", ...}) from services.broadcast_message."""
        await self.send_json(
            {"type": "message", "conversation_id": event["conversation_id"], "message": event["message"]}
        )

    async def alert_new(self, event):
        """Handler for group_send({"type": "alert.new", ...}) from books.alerts.broadcast."""
        await self.send_json({"type": "alert", "alert": event["alert"], "unseen_count": event["unseen_count"]})

    async def session_ended(self, event):
        """The account was suspended or deleted, or has a new password (safety.services): this connection must not stay open."""
        await self.close(code=UNAUTHORIZED)

    async def chat_trade(self, event):
        """Handler for group_send({"type": "chat.trade", ...}) from trades._broadcast_trade."""
        await self.send_json({"type": "trade", "conversation_id": event["conversation_id"], "trade": event["trade"]})
