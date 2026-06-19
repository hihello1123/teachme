from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from .lecture_notes import get_lecture_context
from .models import LectureChunk, LectureMaterial, LearningSession, Message, Subject, Topic
from .services import add_user_message, complete_learning_session, start_learning_session


@override_settings(LLM_PROVIDER="mock")
class LearningFlowTests(TestCase):
    def setUp(self):
        self.subject = Subject.objects.create(name="자료구조")
        self.topic = Topic.objects.create(subject=self.subject, name="스택")

    def test_start_session_creates_ai_greeting(self):
        session = start_learning_session(self.topic.id)

        self.assertEqual(session.status, LearningSession.Status.ACTIVE)
        self.assertEqual(session.messages.count(), 1)
        self.assertEqual(session.messages.first().role, Message.Role.AI_STUDENT)

    def test_mock_learning_flow_creates_report(self):
        start_response = self.client.post(reverse("learning:start_session", args=[self.topic.id]))
        session = LearningSession.objects.get()
        self.assertRedirects(start_response, reverse("learning:session_detail", args=[session.id]))

        response = self.client.post(
            reverse("learning:add_message", args=[session.id]),
            {"content": "스택은 마지막에 넣은 자료를 먼저 꺼내는 자료구조입니다."},
        )
        self.assertRedirects(response, reverse("learning:session_detail", args=[session.id]))
        self.assertEqual(session.messages.count(), 3)

        response = self.client.post(reverse("learning:complete_session", args=[session.id]))
        session.refresh_from_db()
        self.assertEqual(session.status, LearningSession.Status.COMPLETED)
        self.assertRedirects(response, reverse("learning:report_detail", args=[session.report.id]))
        self.assertContains(self.client.get(response.url), "학습 리포트")

    def test_completed_session_is_not_reported_twice(self):
        session = start_learning_session(self.topic.id)
        first_report = complete_learning_session(session.id)
        second_report = complete_learning_session(session.id)

        self.assertEqual(first_report.id, second_report.id)
        self.assertEqual(session.messages.count(), 1)

    def test_completed_session_rejects_new_messages(self):
        session = start_learning_session(self.topic.id)
        complete_learning_session(session.id)

        with self.assertRaises(ValueError):
            add_user_message(session.id, "추가 설명")

    def test_main_navigation_pages_render(self):
        self.assertContains(self.client.get(reverse("learning:home")), "티치미")
        self.assertContains(self.client.get(reverse("learning:subject_list")), "자료구조")
        self.assertContains(self.client.get(reverse("learning:topic_list", args=[self.subject.id])), "스택")
        self.assertContains(self.client.get(reverse("learning:session_list")), "지난 학습 기록")

    def test_session_can_be_deleted_from_history(self):
        session = start_learning_session(self.topic.id)

        response = self.client.post(reverse("learning:delete_session", args=[session.id]))

        self.assertRedirects(response, reverse("learning:session_list"))
        self.assertFalse(LearningSession.objects.filter(pk=session.id).exists())

    def test_lecture_context_prefers_current_topic(self):
        material = LectureMaterial.objects.create(
            subject=self.subject,
            source_path="data/lecture_notes/data-structures/stack.pdf",
            title="스택 강의록",
            page_count=1,
        )
        LectureChunk.objects.create(material=material, topic=self.topic, page_number=1, content="스택은 후입선출 구조입니다.")
        session = start_learning_session(self.topic.id)

        self.assertIn("후입선출", get_lecture_context(session, list(session.messages.all())))


class SeedDataCommandTests(TestCase):
    def test_command_is_idempotent(self):
        call_command("seed_learning_data")
        call_command("seed_learning_data")

        self.assertEqual(Subject.objects.count(), 3)
        self.assertEqual(Topic.objects.count(), 23)
