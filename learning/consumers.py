from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .models import LearningSession
from .services import add_user_message, generate_ai_student_reply


class LearningSessionConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.session_id = self.scope["url_route"]["kwargs"]["session_id"]
        if not self.scope["user"].is_authenticated or not await self._is_active_session():
            await self.close(code=4404)
            return
        await self.accept()

    async def receive_json(self, content, **kwargs):
        if content.get("type") != "message" or not isinstance(content.get("content"), str):
            await self.send_json({"type": "error", "message": "올바른 메시지 형식이 아닙니다."})
            return
        message_content = content["content"].strip()
        if not message_content:
            await self.send_json({"type": "error", "message": "설명을 입력해 주세요."})
            return
        try:
            user_message = await self._create_user_message(message_content)
            await self.send_json({"type": "user_message", "content": user_message.content})
            ai_message = await self._create_ai_message()
        except (RuntimeError, ValueError) as error:
            await self.send_json({"type": "error", "message": str(error)})
            return
        await self.send_json({"type": "ai_message", "content": ai_message.content})

    @database_sync_to_async
    def _is_active_session(self):
        return LearningSession.objects.filter(pk=self.session_id, owner=self.scope["user"], status=LearningSession.Status.ACTIVE).exists()

    @database_sync_to_async
    def _create_user_message(self, content):
        return add_user_message(self.session_id, content)

    @database_sync_to_async
    def _create_ai_message(self):
        session = LearningSession.objects.get(pk=self.session_id, owner=self.scope["user"])
        return generate_ai_student_reply(session)
