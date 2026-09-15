import re
import json

from django.db import transaction
from django.utils import timezone

from .lecture_notes import get_lecture_context
from .llm import get_llm_provider
from .models import EvaluationReport, LearningSession, MBTI_CHOICES, Message, Project


DEFAULT_PERSONA_MBTI = {
    LearningSession.Mode.STUDENT: "INFP",
    LearningSession.Mode.TEACHER: "INTJ",
}


def start_learning_session(project, owner=None, mode=LearningSession.Mode.STUDENT, persona_mbti=None):
    if mode not in LearningSession.Mode.values:
        raise ValueError("지원하지 않는 학습 모드입니다.")
    persona_mbti = persona_mbti or DEFAULT_PERSONA_MBTI[mode]
    if persona_mbti not in dict(MBTI_CHOICES):
        raise ValueError("지원하지 않는 MBTI 설정입니다.")
    session = LearningSession.objects.create(
        owner=owner,
        project=project,
        title=project.name,
        mode=mode,
        persona_mbti=persona_mbti,
    )
    if mode == LearningSession.Mode.TEACHER:
        role = Message.Role.AI_TEACHER
        content = "업로드한 자료를 바탕으로 설명해 드릴게요. 궁금한 개념이나 페이지를 질문해 주세요."
    else:
        role = Message.Role.AI_STUDENT
        content = "선생님, 올려 주신 자료에서 먼저 설명해 보고 싶은 내용을 알려주세요."
    Message.objects.create(session=session, role=role, content=content)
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


def generate_ai_teacher_reply(session):
    if session.status != LearningSession.Status.ACTIVE:
        raise ValueError("완료된 학습 세션에는 응답을 생성할 수 없습니다.")
    conversation = list(session.messages.all())
    reference_context = get_lecture_context(session, conversation)
    if not reference_context.strip():
        reply = "업로드된 자료에서 이 질문에 대한 근거를 찾지 못했어요. 관련 PDF나 페이지를 추가해 주세요."
    else:
        reply = get_llm_provider().generate_teacher_reply(session, conversation, reference_context)
    return Message.objects.create(session=session, role=Message.Role.AI_TEACHER, content=reply)


def generate_ai_reply(session):
    if session.mode == LearningSession.Mode.TEACHER:
        return generate_ai_teacher_reply(session)
    return generate_ai_student_reply(session)


def _validate_report_data(data):
    if not isinstance(data, dict):
        raise RuntimeError("LLM 리포트가 JSON 객체가 아닙니다.")
    required_score_fields = [
        "accuracy_score",
        "clarity_score",
        "logic_score",
        "example_score",
    ]
    required = [
        "summary",
        *required_score_fields,
        "response_score",
        "average_score",
        "misconception_risk",
        "strong_points",
        "weak_points",
        "missing_core_concepts",
        "misconceptions",
        "review_recommendations",
        "next_questions",
    ]
    missing = [field for field in required if field not in data]
    if missing:
        raise RuntimeError("LLM 리포트에 필수 항목이 없습니다.")
    unexpected = set(data) - set(required)
    if unexpected:
        raise RuntimeError("LLM 리포트에 허용되지 않은 항목이 있습니다.")
    if any(type(data[field]) is not int or not 0 <= data[field] <= 100 for field in required_score_fields):
        raise RuntimeError("LLM 리포트의 점수 형식이 올바르지 않습니다.")
    if data["response_score"] is not None and (
        type(data["response_score"]) is not int or not 0 <= data["response_score"] <= 100
    ):
        raise RuntimeError("LLM 리포트의 질문 대응력 점수 형식이 올바르지 않습니다.")
    if type(data["average_score"]) is not int or not 0 <= data["average_score"] <= 100:
        raise RuntimeError("LLM 리포트의 평균 점수 형식이 올바르지 않습니다.")
    evaluated_scores = [data[field] for field in required_score_fields]
    expected_average = int(sum(evaluated_scores) / len(evaluated_scores) + 0.5)
    if data["average_score"] != expected_average:
        raise RuntimeError("LLM 리포트의 평균 점수가 항목별 점수와 일치하지 않습니다.")
    if data["misconception_risk"] not in EvaluationReport.MisconceptionRisk.values:
        raise RuntimeError("LLM 리포트의 오개념 위험도 형식이 올바르지 않습니다.")
    text_fields = [
        "summary",
        "strong_points",
        "weak_points",
        "missing_core_concepts",
        "misconceptions",
        "review_recommendations",
    ]
    if any(not isinstance(data[field], str) for field in text_fields):
        raise RuntimeError("LLM 리포트의 텍스트 형식이 올바르지 않습니다.")
    if (
        not isinstance(data["next_questions"], list)
        or len(data["next_questions"]) != 3
        or any(not isinstance(question, str) or not question.strip() for question in data["next_questions"])
    ):
        raise RuntimeError("LLM 리포트의 다음 질문 형식이 올바르지 않습니다.")


def _coerce_score(value, allow_null=False):
    if value is None and allow_null:
        return None
    if isinstance(value, bool):
        raise RuntimeError("LLM 리포트의 점수 형식이 올바르지 않습니다.")
    if isinstance(value, int):
        score = value
    elif isinstance(value, float) and value.is_integer():
        score = int(value)
    elif isinstance(value, str):
        if allow_null and value.strip() in {"", "null", "평가 불가"}:
            return None
        match = re.fullmatch(r"\s*(\d{1,3})\s*(?:점|%)?\s*", value)
        if not match:
            raise RuntimeError("LLM 리포트의 점수 형식이 올바르지 않습니다.")
        score = int(match.group(1))
    else:
        raise RuntimeError("LLM 리포트의 점수 형식이 올바르지 않습니다.")
    if not 0 <= score <= 100:
        raise RuntimeError("LLM 리포트의 점수 형식이 올바르지 않습니다.")
    return score


def _clamp_score(score):
    return max(0, min(100, int(score + 0.5)))


def _score_accuracy_from_concept_checks(concept_checks):
    if not isinstance(concept_checks, list) or not concept_checks:
        return None
    weights = {
        "covered": 1,
        "partial": 0.5,
        "missing": 0,
        "incorrect": 0,
    }
    statuses = [
        check.get("status")
        for check in concept_checks
        if isinstance(check, dict) and check.get("status") in weights
    ]
    if not statuses:
        return None
    coverage = sum(weights[status] for status in statuses) / len(statuses)
    incorrect_ratio = statuses.count("incorrect") / len(statuses)
    missing_ratio = statuses.count("missing") / len(statuses)
    score = 35 + (60 * coverage) - (25 * incorrect_ratio) - (10 * missing_ratio)
    score = _clamp_score(score)
    if incorrect_ratio:
        score = min(score, 60)
    if coverage < 0.4:
        score = min(score, 65)
    return score


def _score_quality(value, allow_not_applicable=False):
    scores = {
        "excellent": 90,
        "adequate": 75,
        "weak": 55,
        "missing": 40,
    }
    if allow_not_applicable and value == "not_applicable":
        return None
    return scores.get(value)


def _coerce_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(_coerce_text(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _score_response_from_checks(response_checks):
    if not isinstance(response_checks, list):
        return None
    weights = {
        "answered": 1,
        "partial": 0.5,
        "unanswered": 0,
    }
    statuses = [
        check.get("status")
        for check in response_checks
        if isinstance(check, dict) and check.get("status") in weights
    ]
    if not statuses:
        return 0
    return _clamp_score(100 * sum(weights[status] for status in statuses) / len(statuses))


def _normalize_report_data(data):
    if not isinstance(data, dict):
        return data
    normalized = data.copy()
    concept_score = _score_accuracy_from_concept_checks(normalized.get("concept_checks"))
    quality_checks = normalized.get("quality_checks") if isinstance(normalized.get("quality_checks"), dict) else {}
    score_fields = [
        "accuracy_score",
        "clarity_score",
        "logic_score",
        "example_score",
    ]
    if concept_score is not None:
        normalized["accuracy_score"] = concept_score
    elif "accuracy_score" in normalized:
        normalized["accuracy_score"] = _coerce_score(normalized["accuracy_score"])

    quality_score_fields = {
        "clarity_score": ("clarity", False),
        "logic_score": ("logic", False),
        "example_score": ("examples", False),
    }
    for field, (quality_key, _allow_not_applicable) in quality_score_fields.items():
        score = _score_quality(quality_checks.get(quality_key))
        if score is not None:
            normalized[field] = score
        elif field in normalized:
            normalized[field] = _coerce_score(normalized[field])

    response_score = _score_response_from_checks(normalized.get("response_checks"))
    normalized["response_score"] = response_score
    if all(field in normalized for field in score_fields):
        scores = [normalized[field] for field in score_fields]
        normalized["average_score"] = int(sum(scores) / len(scores) + 0.5)
    for field in [
        "summary",
        "strong_points",
        "weak_points",
        "missing_core_concepts",
        "misconceptions",
        "review_recommendations",
    ]:
        if field in normalized:
            normalized[field] = _coerce_text(normalized[field])
    normalized.pop("concept_checks", None)
    normalized.pop("quality_checks", None)
    normalized.pop("response_checks", None)
    return normalized


def generate_evaluation_report(session):
    conversation = list(session.messages.all())
    reference_context = get_lecture_context(session, conversation, limit=6, characters_per_chunk=1400)
    data = get_llm_provider().generate_report(session, conversation, reference_context)
    data = _normalize_report_data(data)
    _validate_report_data(data)
    data.pop("average_score")
    report, _ = EvaluationReport.objects.update_or_create(session=session, defaults=data)
    return report


@transaction.atomic
def complete_learning_session(session_id):
    session = LearningSession.objects.select_for_update().get(pk=session_id)
    if session.mode == LearningSession.Mode.STUDENT:
        return generate_evaluation_report(session)
    if session.status == LearningSession.Status.COMPLETED:
        return None
    session.status = LearningSession.Status.COMPLETED
    session.ended_at = timezone.now()
    session.save(update_fields=["status", "ended_at"])
    return None
