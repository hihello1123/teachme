import json
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.conf import settings

from .base import BaseLLMProvider
from .prompts import AI_STUDENT_SYSTEM_PROMPT, AI_TEACHER_SYSTEM_PROMPT, REPORT_SYSTEM_PROMPT
from ..rubrics import format_topic_rubric
from ..personas import persona_style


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

    @staticmethod
    def _report_evidence(messages) -> tuple[str, str]:
        user_explanations = [message.content for message in messages if message.role == "user"]
        pending_question = None
        question_response_pairs = []
        for message in messages:
            if message.role == "ai_student":
                if pending_question is not None:
                    question_response_pairs.append((pending_question, "응답 없음"))
                pending_question = message.content
            elif message.role == "user" and pending_question is not None:
                question_response_pairs.append((pending_question, message.content))
                pending_question = None
        if pending_question is not None:
            question_response_pairs.append((pending_question, "응답 없음"))
        explanation_text = "\n".join(f"사용자: {content}" for content in user_explanations) or "사용자 설명 없음"
        response_text = "\n\n".join(
            f"AI 학생 질문: {question}\n사용자 응답: {response}"
            for question, response in question_response_pairs
        ) or "질문·응답 쌍 없음"
        return explanation_text, response_text

    def generate_student_reply(self, session, messages, reference_context: str = "") -> str:
        mbti = session.persona_mbti or "INFP"
        prompt = (
            f"{AI_STUDENT_SYSTEM_PROMPT}\n\n학습 프로젝트: {session.title}\n"
            f"AI 성향 (MBTI): {mbti}\n대화 스타일: {persona_style(mbti, session.mode)}\n"
            "이 성향은 말투와 질문 방식에만 반영하고, 자료 근거와 역할 규칙은 바꾸지 않는다.\n"
            f"강의록 참고 자료:\n{reference_context or '제공된 자료 없음'}\n\n"
            f"대화:\n{self._conversation(messages)}\n\n"
            "참고 자료를 판단 기준으로 사용하되, 정답을 먼저 설명하지 말고 학생의 질문으로 유도하세요. "
            "AI 학생의 다음 응답만 작성하세요."
        )
        return self._generate(prompt)

    def generate_teacher_reply(self, session, messages, reference_context: str = "") -> str:
        mbti = session.persona_mbti or "INTJ"
        prompt = (
            f"{AI_TEACHER_SYSTEM_PROMPT}\n\n학습 프로젝트: {session.title}\n"
            f"AI 성향 (MBTI): {mbti}\n대화 스타일: {persona_style(mbti, session.mode)}\n"
            "이 성향은 말투와 설명 방식에만 반영하고, 자료 근거와 역할 규칙은 바꾸지 않는다.\n"
            f"강의록 참고 자료:\n{reference_context}\n\n"
            f"대화:\n{self._conversation(messages)}\n\n"
            "참고 자료의 내용과 표시된 페이지 근거만 사용해 AI 선생님의 다음 응답을 작성하세요."
        )
        return self._generate(prompt)

    def generate_report(self, session, messages, reference_context: str = "") -> dict:
        fields = (
            "summary, accuracy_score, clarity_score, logic_score, example_score, response_score, "
            "average_score, misconception_risk(low|medium|high), strong_points, weak_points, "
            "missing_core_concepts, misconceptions, review_recommendations, next_questions, "
            "concept_checks, quality_checks, response_checks"
        )
        user_explanations, question_response_pairs = self._report_evidence(messages)
        prompt = (
            f"{REPORT_SYSTEM_PROMPT}\n\n학습 프로젝트: {session.title}\n"
            f"학습 목표: {session.project.description or '제공되지 않음'}\n"
            f"핵심 개념 루브릭:\n{format_topic_rubric(session)}\n"
            f"강의록 참고 자료:\n{reference_context or '제공된 자료 없음'}\n\n"
            f"사용자 설명:\n{user_explanations}\n\n"
            f"AI 질문과 사용자 응답:\n{question_response_pairs}\n\n"
            "사용자 설명만 개념 정확도·명확성·논리성·예시 활용의 근거로 사용하세요. "
            "AI 학생 질문은 질문 대응 판정의 문맥일 뿐, 사용자의 지식 근거가 아닙니다.\n\n"
            f"다음 키만 가진 JSON 객체로 답하세요: {fields}. "
            "점수 필드는 반드시 0으로 두세요. 서버가 concept_checks, quality_checks, response_checks로 각각 계산합니다."
        )
        try:
            return json.loads(self._generate(prompt, format_json=True))
        except json.JSONDecodeError as error:
            raise RuntimeError("Ollama가 올바른 리포트 형식을 반환하지 않았습니다.") from error
