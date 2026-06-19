from abc import ABC, abstractmethod


class BaseLLMProvider(ABC):
    @abstractmethod
    def generate_student_reply(self, session, messages, reference_context: str = "") -> str:
        """사용자 설명에 대한 AI 학생의 응답을 만든다."""

    @abstractmethod
    def generate_report(self, session, messages, reference_context: str = "") -> dict:
        """학습 대화 기반의 평가 리포트를 만든다."""
