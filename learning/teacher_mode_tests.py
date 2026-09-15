from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.test import TestCase

from .llm.ollama import OllamaLLMProvider
from .llm.prompts import AI_TEACHER_SYSTEM_PROMPT
from .models import LearningSession, Message, Project, UserMaterial, UserMaterialChunk
from .services import complete_learning_session, generate_ai_teacher_reply, start_learning_session


class TeacherModeServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="teacher@example.com", email="teacher@example.com", password="safe-password")
        self.project = Project.objects.create(owner=self.user, name="운영체제")

    def test_teacher_prompt_prohibits_ungrounded_placeholder_labels(self):
        self.assertIn("`(Concept)`", AI_TEACHER_SYSTEM_PROMPT)
        self.assertIn("임의의 영어 분류 라벨", AI_TEACHER_SYSTEM_PROMPT)

    def test_teacher_prompt_does_not_deny_concepts_listed_in_context(self):
        self.assertIn("열거", AI_TEACHER_SYSTEM_PROMPT)
        self.assertIn("없다고 단정하지 않는다", AI_TEACHER_SYSTEM_PROMPT)

    def test_starts_a_teacher_session_with_a_teacher_intro_message(self):
        session = start_learning_session(self.project, self.user, mode="teacher")

        self.assertEqual(session.mode, LearningSession.Mode.TEACHER)
        self.assertEqual(session.messages.get().role, Message.Role.AI_TEACHER)

    def test_start_session_saves_the_selected_mbti_persona(self):
        session = start_learning_session(self.project, self.user, mode="teacher", persona_mbti="ENFP")

        self.assertEqual(session.persona_mbti, "ENFP")

    def test_teacher_generation_prompt_includes_the_session_mbti_style(self):
        session = start_learning_session(self.project, self.user, mode="teacher", persona_mbti="ENFP")
        Message.objects.create(session=session, role=Message.Role.USER, content="교착 상태가 뭐야?")
        provider = OllamaLLMProvider()

        with patch.object(provider, "_generate", return_value="응답") as generate:
            provider.generate_teacher_reply(session, list(session.messages.all()), "[운영체제 12쪽]\n교착 상태는...")

        self.assertIn("AI 성향 (MBTI): ENFP", generate.call_args.args[0])
        self.assertIn("대화 스타일:", generate.call_args.args[0])

    @patch("learning.services.get_llm_provider")
    @patch("learning.services.get_lecture_context", return_value="[운영체제 12쪽]\n교착 상태는...")
    def test_teacher_reply_uses_project_material_context(self, get_lecture_context, get_llm_provider):
        session = start_learning_session(self.project, self.user, mode="teacher")
        Message.objects.create(session=session, role=Message.Role.USER, content="교착 상태가 뭐야?")
        provider = Mock()
        provider.generate_teacher_reply.return_value = "교착 상태는 자원을 서로 기다리는 상태예요.\n근거: 운영체제 12쪽"
        get_llm_provider.return_value = provider

        reply = generate_ai_teacher_reply(session)

        self.assertEqual(reply.role, Message.Role.AI_TEACHER)
        provider.generate_teacher_reply.assert_called_once()
        self.assertEqual(provider.generate_teacher_reply.call_args.args[2], "[운영체제 12쪽]\n교착 상태는...")
        get_lecture_context.assert_called_once()

    @patch("learning.services.get_llm_provider")
    @patch("learning.services.get_lecture_context", return_value="")
    def test_teacher_reply_refuses_to_guess_without_material_context(self, get_lecture_context, get_llm_provider):
        session = start_learning_session(self.project, self.user, mode="teacher")
        Message.objects.create(session=session, role=Message.Role.USER, content="자료 밖의 질문")

        reply = generate_ai_teacher_reply(session)

        self.assertEqual(reply.role, Message.Role.AI_TEACHER)
        self.assertIn("근거를 찾지 못했어요", reply.content)
        get_llm_provider.assert_not_called()
        get_lecture_context.assert_called_once()

    def test_completes_a_teacher_session_without_creating_a_report(self):
        session = start_learning_session(self.project, self.user, mode="teacher")

        result = complete_learning_session(session.id)

        session.refresh_from_db()
        self.assertIsNone(result)
        self.assertEqual(session.status, LearningSession.Status.COMPLETED)
        self.assertFalse(hasattr(session, "report"))
