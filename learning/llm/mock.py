from .base import BaseLLMProvider


class MockLLMProvider(BaseLLMProvider):
    def generate_student_reply(self, session, messages, reference_context: str = "") -> str:
        recent_content = messages[-1].content if messages else ""
        topic = session.project.name if session.project_id else session.title
        if "예" not in recent_content and "예시" not in recent_content:
            question = "간단한 예시를 들어서 설명해 주실 수 있나요?"
        elif topic in {"스택", "큐"}:
            question = "그렇다면 스택과 큐는 자료를 꺼내는 순서가 어떻게 다른가요?"
        elif topic == "그래프":
            question = "정점과 간선이 각각 무엇을 의미하는지 제 말로 이해할 수 있게 설명해 주세요."
        else:
            question = "그 개념이 실제로 언제 쓰이는지도 알려주실 수 있나요?"
        return f"제가 이해한 바로는 {recent_content[:80]}라는 뜻이군요. {question}"

    def generate_teacher_reply(self, session, messages, reference_context: str = "") -> str:
        latest_question = messages[-1].content if messages else ""
        source = reference_context.split("\n", 1)[0].strip("[]") if reference_context else "업로드 자료"
        return f"자료를 기준으로 설명하면, {reference_context[:220]}\n\n질문 ‘{latest_question[:80]}’에 대한 핵심을 위 내용에서 확인해 보세요.\n근거: {source}"

    def generate_report(self, session, messages, reference_context: str = "") -> dict:
        user_messages = [message.content for message in messages if message.role == "user"]
        latest_explanation = user_messages[-1] if user_messages else "설명이 입력되지 않았습니다"
        explanation_count = len(user_messages)
        accuracy_score = 75 if explanation_count else 50
        clarity_score = 78 if explanation_count else 50
        logic_score = 72 if explanation_count else 50
        example_score = 70 if "예" in latest_explanation else 55
        response_checks = [
            {
                "status": "answered" if explanation_count else "unanswered",
                "evidence": "사용자 설명이 있음" if explanation_count else "사용자 설명이 없음",
            }
        ]
        response_score = 0
        average_score = int((accuracy_score + clarity_score + logic_score + example_score) / 4 + 0.5)
        return {
            "summary": (
                f"{session.title} 프로젝트 자료를 {explanation_count}회 설명하며 핵심을 정리했습니다. "
                f"마지막 설명은 ‘{latest_explanation[:100]}’였습니다."
            ),
            "accuracy_score": accuracy_score,
            "clarity_score": clarity_score,
            "logic_score": logic_score,
            "example_score": example_score,
            "response_score": response_score,
            "average_score": average_score,
            "misconception_risk": "medium" if explanation_count else "high",
            "strong_points": "핵심 용어를 자신의 말로 설명하려고 시도했습니다.",
            "weak_points": "개념 사이의 차이와 구체적인 예시를 더 보완해 보세요.",
            "missing_core_concepts": "동작 원리와 경계 조건을 설명하지 않았습니다.",
            "misconceptions": "",
            "review_recommendations": (
                f"{session.title} 자료의 핵심 개념을 한 문장으로 다시 정리하고, "
                "서로 다른 사례 두 가지에 적용해 보세요."
            ),
            "next_questions": [
                "자료의 핵심 원리를 단계별로 설명할 수 있나요?",
                "자료의 개념이 적용되는 구체적인 예시를 하나 들어볼 수 있나요?",
                "자료에서 자주 혼동하는 조건이나 예외는 무엇인가요?",
            ],
            "response_checks": response_checks,
        }
