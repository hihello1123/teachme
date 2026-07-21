import re

from .embeddings import cosine_similarity, generate_embedding
from .models import LectureChunk


def get_lecture_context(session, messages, limit=3, characters_per_chunk=1200):
    chunks = list(LectureChunk.objects.filter(topic=session.topic).select_related("material"))
    if not chunks:
        chunks = list(
            LectureChunk.objects.filter(material__subject=session.subject, topic__isnull=True).select_related("material")
        )
    if not chunks:
        return ""

    latest_user_message = next((message.content for message in reversed(messages) if message.role == "user"), "")
    query_text = f"{session.subject.name} {session.topic.name} {latest_user_message}".strip()
    embedded_chunks = [chunk for chunk in chunks if chunk.embedding]
    if embedded_chunks:
        try:
            query_embedding = generate_embedding(query_text)
        except RuntimeError:
            query_embedding = []
        if query_embedding:
            selected = sorted(
                embedded_chunks,
                key=lambda chunk: cosine_similarity(query_embedding, chunk.embedding),
                reverse=True,
            )[:limit]
            return _format_chunks(selected, characters_per_chunk)

    keywords = set(re.findall(r"[가-힣A-Za-z0-9_]{2,}", f"{session.topic.name} {latest_user_message}".lower()))

    def score(chunk):
        text = chunk.content.lower()
        return sum(keyword in text for keyword in keywords)

    selected = sorted(chunks, key=score, reverse=True)[:limit]
    return _format_chunks(selected, characters_per_chunk)


def _format_chunks(chunks, characters_per_chunk):
    return "\n\n".join(
        f"[{chunk.material.title} {chunk.page_number}쪽]\n{chunk.content[:characters_per_chunk]}" for chunk in chunks
    )
