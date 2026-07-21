import json
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.conf import settings

from .base import BaseLLMProvider
from .prompts import AI_STUDENT_SYSTEM_PROMPT, REPORT_SYSTEM_PROMPT
from ..rubrics import format_topic_rubric


class OllamaLLMProvider(BaseLLMProvider):
    def _generate(self, prompt: str, format_json: bool = False) -> str:
        payload = {
            "model": settings.OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
        }
        if format_json:
            payload["format"] = "json"
        request = Request(
            f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))["response"]
        except (URLError, KeyError, json.JSONDecodeError) as error:
            raise RuntimeError("Ollama 응답을 가져오지 못했습니다. 서버와 모델 설정을 확인해 주세요.") from error

    @staticmethod
    def _conversation(messages) -> str:
        return "\n".join(f"{message.get_role_display()}: {message.content}" for message in messages)

    def generate_student_reply(self, session, messages, reference_context: str = "") -> str:
        prompt = (
            f"{AI_STUDENT_SYSTEM_PROMPT}\n\n학습 주제: {session.topic.name}\n"
            f"강의록 참고 자료:\n{reference_context or '제공된 자료 없음'}\n\n"
            f"대화:\n{self._conversation(messages)}\n\n"
            "참고 자료를 판단 기준으로 사용하되, 정답을 먼저 설명하지 말고 학생의 질문으로 유도하세요. "
            "AI 학생의 다음 응답만 작성하세요."
        )
        return self._generate(prompt)

    def generate_report(self, session, messages, reference_context: str = "") -> dict:
        fields = (
            "summary, accuracy_score, clarity_score, logic_score, example_score, response_score(null), "
            "average_score, misconception_risk(low|medium|high), strong_points, weak_points, "
            "missing_core_concepts, misconceptions, review_recommendations, next_questions, "
            "concept_checks, quality_checks"
        )
        prompt = (
            f"{REPORT_SYSTEM_PROMPT}\n\n학습 과목: {session.subject.name}\n"
            f"학습 주제: {session.topic.name}\n"
            f"학습 목표: {session.topic.description or '제공되지 않음'}\n"
            f"핵심 개념 루브릭:\n{format_topic_rubric(session)}\n"
            f"강의록 참고 자료:\n{reference_context or '제공된 자료 없음'}\n\n"
            f"대화:\n{self._conversation(messages)}\n\n"
            f"다음 키만 가진 JSON 객체로 답하세요: {fields}. "
            "점수 필드는 반드시 0으로 두세요. 최종 점수는 서버가 concept_checks와 quality_checks로 계산합니다."
        )
        try:
            return json.loads(self._generate(prompt, format_json=True))
        except json.JSONDecodeError as error:
            raise RuntimeError("Ollama가 올바른 리포트 형식을 반환하지 않았습니다.") from error
