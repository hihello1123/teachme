from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from unittest.mock import patch

from .lecture_notes import get_lecture_context
from .models import LectureChunk, LectureMaterial, LearningSession, Message, Subject, Topic
from .services import (
    _normalize_report_data,
    _validate_report_data,
    add_user_message,
    complete_learning_session,
    start_learning_session,
)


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
        report_page = self.client.get(response.url)
        self.assertContains(report_page, "학습 리포트")
        self.assertContains(report_page, "누락된 핵심 개념")
        self.assertContains(report_page, "다음 학습 질문")
        self.assertEqual(len(session.report.next_questions), 3)
        self.assertEqual(session.report.average_score, 70)

    def test_report_validation_rejects_incorrect_average(self):
        data = {
            "summary": "평가 요약",
            "accuracy_score": 70,
            "clarity_score": 70,
            "logic_score": 70,
            "example_score": 70,
            "response_score": None,
            "average_score": 71,
            "misconception_risk": "low",
            "strong_points": "정의를 설명했습니다.",
            "weak_points": "예시가 부족합니다.",
            "missing_core_concepts": "동작 원리",
            "misconceptions": "",
            "review_recommendations": "예시를 추가하세요.",
            "next_questions": ["질문 1", "질문 2", "질문 3"],
        }

        with self.assertRaises(RuntimeError):
            _validate_report_data(data)

    def test_report_normalization_coerces_score_strings_and_average(self):
        data = {
            "summary": "평가 요약",
            "accuracy_score": "70점",
            "clarity_score": "80",
            "logic_score": 60.0,
            "example_score": 50,
            "response_score": "평가 불가",
            "average_score": 100,
            "misconception_risk": "low",
            "strong_points": "정의를 설명했습니다.",
            "weak_points": "예시가 부족합니다.",
            "missing_core_concepts": "동작 원리",
            "misconceptions": "",
            "review_recommendations": "예시를 추가하세요.",
            "next_questions": ["질문 1", "질문 2", "질문 3"],
        }

        normalized = _normalize_report_data(data)

        self.assertEqual(normalized["accuracy_score"], 70)
        self.assertEqual(normalized["clarity_score"], 80)
        self.assertEqual(normalized["logic_score"], 60)
        self.assertIsNone(normalized["response_score"])
        self.assertEqual(normalized["average_score"], 65)
        _validate_report_data(normalized)

    def test_report_normalization_scores_concept_and_quality_checks(self):
        data = {
            "summary": "평가 요약",
            "accuracy_score": 0,
            "clarity_score": 0,
            "logic_score": 0,
            "example_score": 0,
            "response_score": 0,
            "average_score": 0,
            "misconception_risk": "medium",
            "strong_points": "정점을 설명했습니다.",
            "weak_points": "가중치 설명이 부족합니다.",
            "missing_core_concepts": ["경로", "방향성"],
            "misconceptions": "",
            "review_recommendations": "가중치 그래프를 복습하세요.",
            "next_questions": ["질문 1", "질문 2", "질문 3"],
            "concept_checks": [
                {"concept": "정점", "status": "covered", "evidence": "점이라고 설명함"},
                {"concept": "간선", "status": "partial", "evidence": "선이라고만 설명함"},
                {"concept": "가중치", "status": "missing", "evidence": "사용자 발화 근거 없음"},
                {"concept": "경로", "status": "incorrect", "evidence": "잘못 설명함"},
            ],
            "quality_checks": {
                "clarity": "adequate",
                "logic": "weak",
                "examples": "missing",
                "response": "not_applicable",
            },
        }

        normalized = _normalize_report_data(data)

        self.assertEqual(normalized["accuracy_score"], 49)
        self.assertEqual(normalized["clarity_score"], 75)
        self.assertEqual(normalized["logic_score"], 55)
        self.assertEqual(normalized["example_score"], 40)
        self.assertIsNone(normalized["response_score"])
        self.assertEqual(normalized["average_score"], 55)
        self.assertEqual(normalized["missing_core_concepts"], "경로\n방향성")
        self.assertNotIn("concept_checks", normalized)
        self.assertNotIn("quality_checks", normalized)
        _validate_report_data(normalized)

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

    def test_lecture_context_prefers_embedding_similarity(self):
        material = LectureMaterial.objects.create(
            subject=self.subject,
            source_path="data/lecture_notes/data-structures/stack.pdf",
            title="스택 강의록",
            page_count=2,
        )
        LectureChunk.objects.create(
            material=material,
            topic=self.topic,
            page_number=1,
            content="키워드가 많이 들어간 스택 페이지입니다.",
            embedding=[1, 0],
        )
        LectureChunk.objects.create(
            material=material,
            topic=self.topic,
            page_number=2,
            content="의미적으로 더 가까운 후입선출 설명입니다.",
            embedding=[0, 1],
        )
        session = start_learning_session(self.topic.id)

        with patch("learning.lecture_notes.generate_embedding", return_value=[0, 1]):
            context = get_lecture_context(session, list(session.messages.all()), limit=1)

        self.assertIn("후입선출", context)
        self.assertNotIn("키워드가 많이", context)


class SeedDataCommandTests(TestCase):
    def test_command_is_idempotent(self):
        call_command("seed_learning_data")
        call_command("seed_learning_data")

        self.assertEqual(Subject.objects.count(), 2)
        self.assertEqual(Topic.objects.count(), 8)
