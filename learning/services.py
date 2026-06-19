from django.db import transaction
from django.utils import timezone

from .lecture_notes import get_lecture_context
from .llm import get_llm_provider
from .models import EvaluationReport, LearningSession, Message, Topic


def start_learning_session(topic_id):
    topic = Topic.objects.select_related("subject").get(pk=topic_id)
    session = LearningSession.objects.create(
        subject=topic.subject,
        topic=topic,
        title=f"{topic.subject.name} - {topic.name}",
    )
    Message.objects.create(
        session=session,
        role=Message.Role.AI_STUDENT,
        content=f"선생님, {topic.name}에 대해 제가 이해할 수 있게 설명해 주세요.",
    )
    return session


def add_user_message(session_id, content):
    session = LearningSession.objects.get(pk=session_id)
    if session.status != LearningSession.Status.ACTIVE:
        raise ValueError("완료된 학습 세션에는 메시지를 추가할 수 없습니다.")
    return Message.objects.create(session=session, role=Message.Role.USER, content=content.strip())


def generate_ai_student_reply(session):
    if session.status != LearningSession.Status.ACTIVE:
        raise ValueError("완료된 학습 세션에는 응답을 생성할 수 없습니다.")
    conversation = list(session.messages.all())
    reference_context = get_lecture_context(session, conversation)
    reply = get_llm_provider().generate_student_reply(session, conversation, reference_context)
    return Message.objects.create(session=session, role=Message.Role.AI_STUDENT, content=reply)


def _validate_report_data(data):
    score_fields = [
        "accuracy_score",
        "clarity_score",
        "logic_score",
        "example_score",
        "response_score",
    ]
    required = ["summary", *score_fields, "misconception_risk", "strong_points", "weak_points", "review_recommendations"]
    missing = [field for field in required if field not in data]
    if missing:
        raise RuntimeError("LLM 리포트에 필수 항목이 없습니다.")
    if any(not isinstance(data[field], int) or not 0 <= data[field] <= 100 for field in score_fields):
        raise RuntimeError("LLM 리포트의 점수 형식이 올바르지 않습니다.")
    if data["misconception_risk"] not in EvaluationReport.MisconceptionRisk.values:
        raise RuntimeError("LLM 리포트의 오개념 위험도 형식이 올바르지 않습니다.")


def generate_evaluation_report(session):
    conversation = list(session.messages.all())
    data = get_llm_provider().generate_report(session, conversation, get_lecture_context(session, conversation))
    _validate_report_data(data)
    return EvaluationReport.objects.create(session=session, **data)


@transaction.atomic
def complete_learning_session(session_id):
    session = LearningSession.objects.select_for_update().get(pk=session_id)
    if session.status == LearningSession.Status.COMPLETED:
        return session.report
    report = generate_evaluation_report(session)
    session.status = LearningSession.Status.COMPLETED
    session.ended_at = timezone.now()
    session.save(update_fields=["status", "ended_at"])
    return report
