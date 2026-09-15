TOPIC_RUBRICS = {
    ("자료구조", "그래프"): [
        "정점(vertex/node)의 의미",
        "간선(edge)의 의미",
        "방향 그래프와 무방향 그래프의 차이",
        "가중치 그래프의 의미",
        "경로와 연결 관계",
        "그래프 탐색 또는 최단 경로 알고리즘과의 관계",
    ],
    ("자료구조", "스택"): [
        "후입선출(LIFO) 원리",
        "push와 pop 연산",
        "top의 의미",
        "스택 오버플로우와 언더플로우",
        "재귀, 실행 취소, 괄호 검사 등 활용 예시",
    ],
    ("자료구조", "큐"): [
        "선입선출(FIFO) 원리",
        "enqueue와 dequeue 연산",
        "front와 rear의 의미",
        "대기열, 작업 스케줄링 등 활용 예시",
    ],
    ("Java", "클래스와 객체"): [
        "클래스와 객체의 차이",
        "필드와 메서드",
        "생성자",
        "인스턴스 생성",
        "캡슐화의 기본 의미",
    ],
    ("Java", "상속"): [
        "상속의 목적",
        "부모 클래스와 자식 클래스",
        "메서드 오버라이딩",
        "super 키워드",
        "상속의 장점과 한계",
    ],
    ("Java", "인터페이스"): [
        "인터페이스의 역할",
        "구현 클래스",
        "추상 메서드",
        "다형성과의 관계",
        "인터페이스와 클래스 상속의 차이",
    ],
    ("Java", "예외처리"): [
        "예외의 의미",
        "try-catch-finally 구조",
        "throw와 throws",
        "checked 예외와 unchecked 예외",
        "예외 처리가 필요한 이유",
    ],
}

SUBJECT_RUBRICS = {
    "이산수학": [
        "핵심 정의",
        "관련 기호와 용어",
        "원리 또는 증명 아이디어",
        "예시와 반례",
        "다른 개념과의 관계",
    ],
}


def get_topic_rubric(session):
    if session.project_id or not session.subject_id or not session.topic_id:
        return []
    return TOPIC_RUBRICS.get((session.subject.name, session.topic.name)) or SUBJECT_RUBRICS.get(session.subject.name, [])


def format_topic_rubric(session):
    rubric = get_topic_rubric(session)
    if not rubric:
        return "제공된 강의록 참고 자료에서 핵심 개념을 추출해 판단하세요."
    return "\n".join(f"- {item}" for item in rubric)
