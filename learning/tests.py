import importlib
import json
from pathlib import Path

from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.core.management import call_command
from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from unittest.mock import patch

from .lecture_notes import get_lecture_context
from .llm.ollama import OllamaLLMProvider
from .models import EmailVerification, EvaluationReport, LectureChunk, LectureMaterial, LearningPersonaPreference, LearningSession, Message, Project, Subject, Topic, UserMaterial, UserMaterialChunk
from .services import (
    _normalize_report_data,
    _validate_report_data,
    add_user_message,
    complete_learning_session,
    start_learning_session,
)
from config.asgi import application


@override_settings(LLM_PROVIDER="mock")
class LearningFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="student@example.com", email="student@example.com", password="safe-password", is_active=True)
        EmailVerification.objects.create(user=self.user, expires_at=timezone.now() + timezone.timedelta(days=1), verified_at=timezone.now())
        self.project = Project.objects.create(owner=self.user, name="자료구조 시험 대비")
        self.client.force_login(self.user)

    def ready_material(self, project=None, title="프로젝트 자료"):
        return UserMaterial.objects.create(
            owner=self.user,
            project=project or self.project,
            title=title,
            file="materials/project.pdf",
            status="ready",
        )

    def test_project_detail_offers_separate_student_and_teacher_start_buttons(self):
        response = self.client.get(reverse("learning:project_detail", args=[self.project.id]))

        self.assertContains(response, "AI 학생 모드")
        self.assertNotContains(response, "내 설명을 질문으로 점검해요")
        self.assertContains(response, 'name="mode" value="student"')
        self.assertContains(response, "AI 선생님 모드")
        self.assertContains(response, 'name="mode" value="teacher"')

    def test_project_start_session_uses_submitted_mbti_persona(self):
        self.ready_material()

        response = self.client.post(
            reverse("learning:project_start_session", args=[self.project.id]),
            {"mode": LearningSession.Mode.TEACHER, "persona_mbti": "ENFP"},
        )
        session = LearningSession.objects.get(project=self.project)

        self.assertRedirects(response, reverse("learning:session_detail", args=[session.id]))
        self.assertEqual(session.persona_mbti, "ENFP")

    def test_settings_modal_preferences_are_used_for_new_sessions(self):
        self.ready_material()
        settings_response = self.client.post(
            reverse("learning:persona_preferences"),
            {"student_mbti": "ISFJ", "teacher_mbti": "ENFP", "next": reverse("learning:project_detail", args=[self.project.id])},
        )

        self.assertRedirects(settings_response, reverse("learning:project_detail", args=[self.project.id]))
        response = self.client.post(
            reverse("learning:project_start_session", args=[self.project.id]),
            {"mode": LearningSession.Mode.TEACHER},
        )
        session = LearningSession.objects.get(project=self.project)

        self.assertRedirects(response, reverse("learning:session_detail", args=[session.id]))
        self.assertEqual(session.persona_mbti, "ENFP")
        self.assertContains(self.client.get(reverse("learning:project_detail", args=[self.project.id])), 'value="ENFP" selected', html=False)

    def test_settings_modal_saves_chat_shortcut_preference(self):
        response = self.client.post(
            reverse("learning:persona_preferences"),
            {
                "student_mbti": "INFP",
                "teacher_mbti": "INTJ",
                "composer_shortcut": "enter_send",
                "next": reverse("learning:project_detail", args=[self.project.id]),
            },
        )
        preference = LearningPersonaPreference.objects.get(user=self.user)

        self.assertRedirects(response, reverse("learning:project_detail", args=[self.project.id]))
        self.assertEqual(preference.composer_shortcut, "enter_send")
        page = self.client.get(reverse("learning:project_detail", args=[self.project.id]))
        self.assertContains(page, 'name="composer_shortcut"')
        self.assertContains(page, 'value="enter_send" selected')
        self.assertContains(page, 'class="settings-section"')
        self.assertContains(page, "AI 성향 설정")
        self.assertContains(page, "AI 학생 MBTI")
        self.assertContains(page, "AI 선생님 MBTI")
        self.assertContains(page, "메시지 입력 방식")
        self.assertContains(page, '<b>ISTJ</b>: 정확한 사실과 순서를 차분하게 확인')
        self.assertContains(page, '<b>ENTJ</b>: 목표와 우선순위를 명확히 하며 효율적으로 이끈다')

    def test_chat_page_exposes_the_saved_shortcut_mode_to_the_composer(self):
        preference = LearningPersonaPreference.objects.create(user=self.user, composer_shortcut="enter_send")
        session = start_learning_session(self.project, self.user)

        page = self.client.get(reverse("learning:session_detail", args=[session.id]))

        self.assertEqual(preference.composer_shortcut, "enter_send")
        self.assertContains(page, 'data-composer-shortcut="enter_send"')
        self.assertContains(page, 'placeholder="AI 학생에게 개념을 설명해 주세요. · Enter: 보내기 · Shift/Ctrl/⌘+Enter: 줄바꿈"')
        self.assertContains(page, "function insertLineBreak()")
        self.assertContains(page, "if (composerShortcut === 'enter_send' && modifierHeld) {")
        self.assertContains(page, "messageInput.setRangeText('\\n', messageInput.selectionStart, messageInput.selectionEnd, 'end');")
        self.assertContains(page, "const shouldSend = composerShortcut === 'enter_send' ? !modifierHeld : modifierHeld;")

    def test_project_history_uses_the_same_session_row_layout_as_past_learning(self):
        session = start_learning_session(self.project, self.user, mode=LearningSession.Mode.TEACHER)

        page = self.client.get(reverse("learning:project_detail", args=[self.project.id]))

        self.assertContains(page, '<article class="card session-row">')
        self.assertContains(page, 'class="session-link"')
        self.assertContains(page, session.get_mode_display())
        self.assertContains(page, 'action="/sessions/%s/delete/"' % session.id)

    def test_teacher_chat_labels_the_ai_teacher_and_renders_markdown_lists(self):
        session = start_learning_session(self.project, self.user, mode=LearningSession.Mode.TEACHER)
        Message.objects.create(session=session, role=Message.Role.AI_TEACHER, content="핵심 내용:\n* 첫 번째 항목\n* 두 번째 항목")

        response = self.client.get(reverse("learning:session_detail", args=[session.id]))

        self.assertContains(response, "AI 선생님")
        self.assertContains(response, '<ul><li>첫 번째 항목</li><li>두 번째 항목</li></ul>', html=True)

    def test_start_session_creates_ai_greeting(self):
        session = start_learning_session(self.project, self.user)

        self.assertEqual(session.status, LearningSession.Status.ACTIVE)
        self.assertEqual(session.messages.count(), 1)
        self.assertEqual(session.messages.first().role, Message.Role.AI_STUDENT)

    def test_websocket_accepts_the_active_session_owner(self):
        session = start_learning_session(self.project, self.user)
        self.client.force_login(self.user)
        session_cookie = self.client.cookies["sessionid"].value

        async def connect_and_disconnect():
            communicator = WebsocketCommunicator(
                application,
                f"/ws/sessions/{session.id}/",
                headers=[
                    (b"cookie", f"sessionid={session_cookie}".encode()),
                    (b"origin", b"http://127.0.0.1:8000"),
                ],
            )
            connected, _ = await communicator.connect()
            if connected:
                await communicator.disconnect()
            return connected

        self.assertTrue(async_to_sync(connect_and_disconnect)())

    def test_mock_learning_flow_creates_report(self):
        self.ready_material()
        start_response = self.client.post(reverse("learning:project_start_session", args=[self.project.id]))
        session = LearningSession.objects.get()
        self.assertRedirects(start_response, reverse("learning:session_detail", args=[session.id]))

        response = self.client.post(
            reverse("learning:add_message", args=[session.id]),
            {"content": "스택은 마지막에 넣은 자료를 먼저 꺼내는 자료구조입니다."},
        )
        self.assertRedirects(response, reverse("learning:session_detail", args=[session.id]))
        self.assertEqual(session.messages.count(), 3)

        response = self.client.post(reverse("learning:create_report", args=[session.id]))
        session.refresh_from_db()
        report = EvaluationReport.objects.get(session=session)
        self.assertEqual(session.status, LearningSession.Status.ACTIVE)
        self.assertRedirects(response, reverse("learning:report_detail", args=[report.id]))
        report_page = self.client.get(response.url)
        self.assertContains(report_page, "학습 리포트")
        self.assertContains(report_page, "내 설명 점수")
        self.assertContains(report_page, "질문 대응 점수")
        self.assertContains(report_page, "누락된 핵심 개념")
        self.assertContains(report_page, "다음 학습 질문")
        self.assertEqual(len(report.next_questions), 3)
        self.assertEqual(report.average_score, 70)

    def test_student_report_snapshots_keep_the_session_active_and_are_listed_separately(self):
        self.ready_material()
        session = start_learning_session(self.project, self.user)
        self.client.post(
            reverse("learning:add_message", args=[session.id]),
            {"content": "스택은 마지막에 넣은 자료를 먼저 꺼내는 자료구조입니다."},
        )

        first_report_response = self.client.post(reverse("learning:create_report", args=[session.id]))
        session.refresh_from_db()
        first_report = EvaluationReport.objects.get(session=session)

        self.assertEqual(session.status, LearningSession.Status.ACTIVE)
        self.assertRedirects(first_report_response, reverse("learning:report_detail", args=[first_report.id]))
        follow_up_response = self.client.post(
            reverse("learning:add_message", args=[session.id]),
            {"content": "예를 들면 접시를 쌓아 두었다가 맨 위 접시부터 꺼냅니다."},
        )
        self.assertRedirects(follow_up_response, reverse("learning:session_detail", args=[session.id]))

        second_report_response = self.client.post(reverse("learning:create_report", args=[session.id]))
        session.refresh_from_db()

        self.assertEqual(session.status, LearningSession.Status.ACTIVE)
        self.assertEqual(EvaluationReport.objects.filter(session=session).count(), 2)
        second_report = EvaluationReport.objects.filter(session=session).latest("created_at")
        self.assertNotEqual(second_report.id, first_report.id)
        self.assertRedirects(second_report_response, reverse("learning:report_detail", args=[second_report.id]))
        chat_page = self.client.get(reverse("learning:session_detail", args=[session.id]))
        self.assertContains(chat_page, "지금까지의 대화내역으로 리포트 뽑기")
        self.assertContains(chat_page, "리포트 목록")

    def test_completed_teacher_session_returns_to_session_list_without_a_report(self):
        self.ready_material()
        start_response = self.client.post(
            reverse("learning:project_start_session", args=[self.project.id]),
            {"mode": LearningSession.Mode.TEACHER},
        )
        session = LearningSession.objects.get()
        self.assertRedirects(start_response, reverse("learning:session_detail", args=[session.id]))

        complete_response = self.client.post(reverse("learning:complete_session", args=[session.id]))
        self.assertRedirects(complete_response, reverse("learning:session_list"))

        project_page = self.client.get(reverse("learning:project_detail", args=[self.project.id]))
        self.assertEqual(project_page.status_code, 200)
        self.assertContains(project_page, "AI 선생님")

        session_page = self.client.get(reverse("learning:session_detail", args=[session.id]))
        self.assertRedirects(session_page, reverse("learning:session_list"))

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

    def test_report_normalization_scores_question_responses_separately(self):
        data = {
            "summary": "평가 요약",
            "accuracy_score": 70,
            "clarity_score": 70,
            "logic_score": 70,
            "example_score": 70,
            "response_score": 0,
            "average_score": 0,
            "misconception_risk": "medium",
            "strong_points": "핵심 개념을 설명했습니다.",
            "weak_points": "예시가 부족합니다.",
            "missing_core_concepts": "",
            "misconceptions": "",
            "review_recommendations": "예시를 추가하세요.",
            "next_questions": ["질문 1", "질문 2", "질문 3"],
            "response_checks": [
                {"status": "answered", "evidence": "질문에 근거와 함께 답함"},
                {"status": "partial", "evidence": "일부만 답함"},
                {"status": "unanswered", "evidence": "답변 없음"},
            ],
        }

        normalized = _normalize_report_data(data)

        self.assertEqual(normalized["response_score"], 50)
        self.assertEqual(normalized["average_score"], 70)
        _validate_report_data(normalized)

    def test_ollama_report_prompt_separates_user_explanations_from_ai_questions(self):
        session = start_learning_session(self.project, self.user)
        user_message = Message.objects.create(session=session, role=Message.Role.USER, content="사용자만 설명한 문장")
        ai_message = Message.objects.create(session=session, role=Message.Role.AI_STUDENT, content="AI만 먼저 말한 문장")
        provider = OllamaLLMProvider()

        with patch.object(provider, "_generate", return_value=json.dumps({"ok": True})) as generate:
            provider.generate_report(session, [session.messages.first(), user_message, ai_message], "PDF 근거")

        prompt = generate.call_args.args[0]
        self.assertIn("사용자 설명:\n사용자: 사용자만 설명한 문장", prompt)
        self.assertIn("AI 질문과 사용자 응답:", prompt)

    def test_completing_student_session_marks_it_ended_without_creating_a_report(self):
        session = start_learning_session(self.project, self.user)

        result = complete_learning_session(session.id)
        session.refresh_from_db()

        self.assertIsNone(result)
        self.assertEqual(session.status, LearningSession.Status.COMPLETED)
        self.assertIsNotNone(session.ended_at)
        self.assertFalse(EvaluationReport.objects.filter(session=session).exists())
        with self.assertRaises(ValueError):
            add_user_message(session.id, "추가 설명")

    def test_completed_teacher_session_rejects_new_messages(self):
        session = start_learning_session(self.project, self.user, mode=LearningSession.Mode.TEACHER)
        complete_learning_session(session.id)

        with self.assertRaises(ValueError):
            add_user_message(session.id, "추가 질문")

    def test_main_navigation_pages_render(self):
        self.assertContains(self.client.get(reverse("learning:home")), "티치미")
        self.assertContains(self.client.get(reverse("learning:project_list")), "내 학습 프로젝트")
        self.assertContains(self.client.get(reverse("learning:session_list")), "지난 학습 기록")

    def test_project_detail_groups_materials_and_history_in_tabs(self):
        response = self.client.get(reverse("learning:project_detail", args=[self.project.id]))

        self.assertContains(response, "AI 학생 모드")
        self.assertContains(response, "AI 선생님 모드")
        self.assertContains(response, 'id="materials-tab"', html=False)
        self.assertContains(response, 'id="history-tab"', html=False)
        self.assertContains(response, "PDF 자료를 올려주세요")

    def test_project_scopes_material_embeddings_and_learning_session(self):
        project = Project.objects.create(owner=self.user, name="운영체제 중간고사")
        other_project = Project.objects.create(owner=self.user, name="네트워크 스터디")
        material = UserMaterial.objects.create(owner=self.user, project=project, title="프로젝트 자료", file="materials/project.pdf", status="ready")
        other_material = UserMaterial.objects.create(owner=self.user, project=other_project, title="다른 프로젝트 자료", file="materials/other.pdf", status="ready")
        UserMaterialChunk.objects.create(material=material, page_number=1, content="이 프로젝트에서만 찾아야 하는 후입선출 설명입니다.", embedding=[])
        UserMaterialChunk.objects.create(material=other_material, page_number=1, content="다른 프로젝트의 비공개 설명입니다.", embedding=[])

        response = self.client.post(reverse("learning:project_start_session", args=[project.id]))
        session = LearningSession.objects.get(project=project)

        self.assertRedirects(response, reverse("learning:session_detail", args=[session.id]))
        self.assertEqual(session.project, project)
        context = get_lecture_context(session, list(session.messages.all()))
        self.assertIn("후입선출", context)
        self.assertNotIn("비공개", context)

    def test_teacher_context_prioritizes_definition_pages_and_removes_duplicate_pages(self):
        material = UserMaterial.objects.create(owner=self.user, project=self.project, title="2강", file="materials/lesson-2.pdf", status="ready")
        repeated_list = "유비쿼터스 컴퓨팅 관련 영역을 나열한 반복 목록입니다."
        UserMaterialChunk.objects.create(material=material, page_number=5, content=repeated_list, embedding=[])
        UserMaterialChunk.objects.create(material=material, page_number=13, content=repeated_list, embedding=[])
        UserMaterialChunk.objects.create(
            material=material,
            page_number=9,
            content="유비쿼터스 컴퓨팅의 정의: 언제 어디서나 다양한 단말기와 통신망을 통해 원하는 서비스를 이용하는 환경을 지향한다.",
            embedding=[],
        )
        session = start_learning_session(self.project, self.user, mode=LearningSession.Mode.TEACHER)
        Message.objects.create(session=session, role=Message.Role.USER, content="유비쿼터스 컴퓨팅이 뭐야?")

        context = get_lecture_context(session, list(session.messages.all()))

        self.assertTrue(context.startswith("[2강 9쪽]"))
        self.assertEqual(context.count(repeated_list), 1)

    def test_teacher_follow_up_only_question_prefers_related_concept_list(self):
        overview = self.ready_material(title="1강")
        detail = self.ready_material(title="2강")
        UserMaterialChunk.objects.create(
            material=overview,
            page_number=5,
            content="유비쿼터스 컴퓨팅, 유비쿼터스 사회, 유비쿼터스 혁명, 유비쿼터스 기술, 유비쿼터스 서비스, 유비쿼터스 공간, 유비쿼터스 환경",
            embedding=[1, 0],
        )
        UserMaterialChunk.objects.create(
            material=detail,
            page_number=20,
            content="유비쿼터스 컴퓨팅 환경은 모든 곳에 컴퓨터를 내장시켜 언제나 사용할 수 있는 방식이다. 모든 곳에 항상 편재하는 컴퓨터를 이용한다.",
            embedding=[0, 1],
        )
        session = start_learning_session(self.project, self.user, mode=LearningSession.Mode.TEACHER)
        Message.objects.create(session=session, role=Message.Role.USER, content="유비쿼터스가 뭐에요?")
        Message.objects.create(session=session, role=Message.Role.AI_TEACHER, content="유비쿼터스 컴퓨팅은 모든 곳에서 컴퓨터를 사용하는 환경입니다.")
        Message.objects.create(session=session, role=Message.Role.USER, content="유비쿼터스 컴퓨팅만 있나요?")

        with patch("learning.lecture_notes.generate_embedding", return_value=[0, 1]):
            context = get_lecture_context(session, list(session.messages.all()), limit=1)

        self.assertIn("유비쿼터스 사회", context)
        self.assertIn("유비쿼터스 환경", context)

    def test_project_is_not_accessible_to_another_user(self):
        owner = User.objects.create_user(username="owner@example.com", email="owner@example.com", password="safe-password", is_active=True)
        project = Project.objects.create(owner=owner, name="개인 프로젝트")

        response = self.client.get(reverse("learning:project_detail", args=[project.id]))

        self.assertEqual(response.status_code, 404)

    @patch("learning.views.enqueue_user_material_index")
    def test_project_upload_queues_multiple_pdfs_for_background_indexing(self, enqueue_index):
        first_pdf = SimpleUploadedFile("first.pdf", b"%PDF-1.4 first")
        second_pdf = SimpleUploadedFile("second.pdf", b"%PDF-1.4 second")

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse("learning:project_material_upload", args=[self.project.id]),
                {"files": [first_pdf, second_pdf]},
            )

        self.assertRedirects(response, reverse("learning:project_detail", args=[self.project.id]))
        materials = list(UserMaterial.objects.filter(project=self.project).order_by("id"))
        self.assertEqual(len(materials), 2)
        self.assertEqual(enqueue_index.call_args_list, [
            ((materials[0].id,), {}),
            ((materials[1].id,), {}),
        ])

    @override_settings(MAX_USER_MATERIAL_FILES_PER_UPLOAD=1)
    @patch("learning.views.enqueue_user_material_index")
    def test_project_upload_accepts_any_file_count_when_within_user_storage_quota(self, enqueue_index):
        files = [SimpleUploadedFile(f"file-{index}.pdf", b"%PDF-1.4 document") for index in range(4)]

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse("learning:project_material_upload", args=[self.project.id]),
                {"files": files},
            )

        self.assertRedirects(response, reverse("learning:project_detail", args=[self.project.id]))
        self.assertEqual(UserMaterial.objects.filter(project=self.project).count(), 4)
        self.assertEqual(enqueue_index.call_count, 4)

    @override_settings(MAX_USER_MATERIAL_TOTAL_STORAGE=10)
    def test_project_upload_rejects_files_that_exceed_the_user_storage_quota(self):
        pdf = SimpleUploadedFile("first.pdf", b"%PDF-1.4 first")

        response = self.client.post(
            reverse("learning:project_material_upload", args=[self.project.id]),
            {"files": [pdf]},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "자료 저장 공간")
        self.assertFalse(UserMaterial.objects.filter(project=self.project).exists())

    def test_session_can_be_deleted_from_history(self):
        session = start_learning_session(self.project, self.user)

        response = self.client.post(reverse("learning:delete_session", args=[session.id]))

        self.assertRedirects(response, reverse("learning:session_list"))
        self.assertFalse(LearningSession.objects.filter(pk=session.id).exists())

    def test_lecture_context_uses_project_materials(self):
        material = self.ready_material()
        UserMaterialChunk.objects.create(material=material, page_number=1, content="스택은 후입선출 구조입니다.")
        session = start_learning_session(self.project, self.user)

        self.assertIn("후입선출", get_lecture_context(session, list(session.messages.all())))

    def test_lecture_context_prefers_embedding_similarity(self):
        material = self.ready_material()
        UserMaterialChunk.objects.create(
            material=material,
            page_number=1,
            content="키워드가 많이 들어간 스택 페이지입니다.",
            embedding=[1, 0],
        )
        UserMaterialChunk.objects.create(
            material=material,
            page_number=2,
            content="의미적으로 더 가까운 후입선출 설명입니다.",
            embedding=[0, 1],
        )
        session = start_learning_session(self.project, self.user)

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


class StaticFileConfigurationTests(TestCase):
    @override_settings(DEBUG=True)
    def test_debug_urls_register_and_locate_the_project_stylesheet(self):
        import config.urls

        urls = importlib.reload(config.urls)
        patterns = [str(pattern.pattern) for pattern in urls.urlpatterns]

        self.assertIn("^static/(?P<path>.*)$", patterns)
        self.assertIsNotNone(finders.find("css/style.css"))

    def test_report_list_actions_are_separated_from_the_last_report(self):
        stylesheet = Path(finders.find("css/style.css")).read_text()

        self.assertIn(".report-list-actions { margin-top: 1.5rem; }", stylesheet)

    def test_settings_tooltip_can_escape_the_dialog_without_scrolling_it(self):
        stylesheet = Path(finders.find("css/style.css")).read_text()

        self.assertIn(".settings-dialog { overflow: visible; }", stylesheet)
