import re

from .embeddings import cosine_similarity, generate_embedding
from .models import LectureChunk, UserMaterialChunk


TOKEN_PATTERN = re.compile(r"[가-힣A-Za-z0-9_]{2,}")
DEFINITION_QUERY_TERMS = ("뭐야", "무엇", "정의", "설명", "알려")
CATALOG_QUERY_TERMS = ("만 있", "다른", "외에", "종류", "뭐가")
DEFINITION_CONTENT_WEIGHTS = {
    "정의": 0.8,
    "의미": 0.65,
    "개요": 0.45,
    "원리": 0.3,
    "특징": 0.15,
}


def get_lecture_context(session, messages, limit=3, characters_per_chunk=1200):
    if session.project_id:
        project_chunks = list(
            UserMaterialChunk.objects.filter(material__project=session.project, material__status="ready")
            .select_related("material")
        )
        return _search_chunks(project_chunks, session, messages, limit, characters_per_chunk) if project_chunks else ""

    user_chunks = list(
        UserMaterialChunk.objects.filter(material__owner=session.owner, material__status="ready")
        .select_related("material")
    )
    if user_chunks:
        return _search_chunks(user_chunks, session, messages, limit, characters_per_chunk)

    if not session.topic_id or not session.subject_id:
        return ""

    chunks = list(LectureChunk.objects.filter(topic=session.topic).select_related("material"))
    if not chunks:
        chunks = list(
            LectureChunk.objects.filter(material__subject=session.subject, topic__isnull=True).select_related("material")
        )
    if not chunks:
        return ""

    return _search_chunks(chunks, session, messages, limit, characters_per_chunk)


def _tokens(text: str) -> set[str]:
    return set(TOKEN_PATTERN.findall(text.lower()))


def _canonical_content(text: str) -> str:
    return re.sub(r"\W+", "", text).lower()


def _chunk_quality(text: str) -> float:
    tokens = TOKEN_PATTERN.findall(text.lower())
    if not tokens:
        return 0
    substantive_lines = 0
    for line in text.splitlines():
        line_tokens = TOKEN_PATTERN.findall(line.lower())
        korean_characters = len(re.findall(r"[가-힣]", line))
        if len(line_tokens) >= 4 and korean_characters >= 12:
            substantive_lines += 1
    unique_ratio = len(set(tokens)) / len(tokens)
    return (min(substantive_lines / 2, 1) * 0.85) + (unique_ratio * 0.15)


def _is_definition_question(question: str) -> bool:
    return any(term in question for term in DEFINITION_QUERY_TERMS)


def _is_catalog_question(question: str) -> bool:
    return any(term in question for term in CATALOG_QUERY_TERMS)


def _related_concept_list_bonus(text: str, query_text: str) -> float:
    topic_terms = _tokens(query_text)
    distinct_related_terms = 0
    for topic in topic_terms:
        related_terms = set(re.findall(rf"{re.escape(topic)}\s+([가-힣A-Za-z0-9_]+)", text.lower()))
        distinct_related_terms = max(distinct_related_terms, len(related_terms))
    return min(distinct_related_terms / 4, 1) * 0.8


def _definition_bonus(text: str) -> float:
    return max((weight for term, weight in DEFINITION_CONTENT_WEIGHTS.items() if term in text), default=0)


def _rank_chunks(chunks, query_text: str, query_embedding, teacher_mode: bool, intent_text: str | None = None):
    query_terms = _tokens(query_text)
    intent_text = intent_text or query_text
    wants_definition = teacher_mode and _is_definition_question(intent_text)
    wants_catalog = teacher_mode and _is_catalog_question(intent_text)

    def relevance(chunk):
        content = chunk.content.lower()
        keyword_score = sum(term in content for term in query_terms) / max(len(query_terms), 1)
        semantic_score = (cosine_similarity(query_embedding, chunk.embedding) + 1) / 2 if query_embedding and chunk.embedding else 0
        definition_bonus = _definition_bonus(content) if wants_definition else 0
        catalog_bonus = _related_concept_list_bonus(content, query_text) if wants_catalog else 0
        return (semantic_score * 0.55) + (keyword_score * 0.35) + (_chunk_quality(chunk.content) * 0.1) + definition_bonus + catalog_bonus

    return sorted(chunks, key=relevance, reverse=True)


def _build_query_text(session, messages, latest_user_message: str) -> str:
    scope_name = session.project.name if session.project_id else f"{session.subject.name} {session.topic.name}"
    if session.mode != "teacher" or not _is_catalog_question(latest_user_message):
        return f"{scope_name} {latest_user_message}".strip()
    user_messages = [message.content for message in messages if message.role == "user"]
    prior_user_message = user_messages[-2] if len(user_messages) >= 2 else ""
    return f"{scope_name} {prior_user_message} {latest_user_message}".strip()


def _search_chunks(chunks, session, messages, limit, characters_per_chunk):
    latest_user_message = next((message.content for message in reversed(messages) if message.role == "user"), "")
    query_text = _build_query_text(session, messages, latest_user_message)
    embedded_chunks = [chunk for chunk in chunks if chunk.embedding]
    query_embedding = []
    if embedded_chunks:
        try:
            query_embedding = generate_embedding(query_text)
        except RuntimeError:
            pass

    ranked = _rank_chunks(
        chunks,
        query_text,
        query_embedding,
        teacher_mode=session.mode == "teacher",
        intent_text=latest_user_message,
    )
    viable_ranked = [chunk for chunk in ranked if _chunk_quality(chunk.content) >= 0.35]
    if viable_ranked:
        ranked = viable_ranked
    selected = []
    seen_content = set()
    for chunk in ranked:
        canonical_content = _canonical_content(chunk.content)
        if not canonical_content or canonical_content in seen_content:
            continue
        seen_content.add(canonical_content)
        selected.append(chunk)
        if len(selected) == limit:
            break
    return _format_chunks(selected, characters_per_chunk)


def _format_chunks(chunks, characters_per_chunk):
    return "\n\n".join(
        f"[{chunk.material.title} {chunk.page_number}쪽]\n{chunk.content[:characters_per_chunk]}" for chunk in chunks
    )
