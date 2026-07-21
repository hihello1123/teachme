from django.urls import path

from .consumers import LearningSessionConsumer


websocket_urlpatterns = [
    path("ws/sessions/<int:session_id>/", LearningSessionConsumer.as_asgi()),
]
