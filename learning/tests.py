from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import LearningSession, Message, Subject, Topic
from .services import add_user_message, complete_learning_session, start_learning_session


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


class SeedDataCommandTests(TestCase):
    def test_command_is_idempotent(self):
        call_command("seed_learning_data")
        call_command("seed_learning_data")

        self.assertEqual(Subject.objects.count(), 3)
        self.assertEqual(Topic.objects.count(), 12)
