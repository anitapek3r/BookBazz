"""
ASGI entry point: normal HTTP requests go to Django, WebSockets (/ws/...) go to Channels.
`python manage.py runserver` uses this automatically because `daphne` is in INSTALLED_APPS.
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Must run before importing anything that touches models.
django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402

from chat.middleware import JWTAuthMiddleware  # noqa: E402
from chat.routing import websocket_urlpatterns  # noqa: E402
from config.websocket import FrontendOriginValidator  # noqa: E402

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": FrontendOriginValidator(JWTAuthMiddleware(URLRouter(websocket_urlpatterns))),
    }
)
