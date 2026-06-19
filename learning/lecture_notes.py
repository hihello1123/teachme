import re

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
    keywords = set(re.findall(r"[가-힣A-Za-z0-9_]{2,}", f"{session.topic.name} {latest_user_message}".lower()))

    def score(chunk):
        text = chunk.content.lower()
        return sum(keyword in text for keyword in keywords)

    selected = sorted(chunks, key=score, reverse=True)[:limit]
    return "\n\n".join(
        f"[{chunk.material.title} {chunk.page_number}쪽]\n{chunk.content[:characters_per_chunk]}" for chunk in selected
    )
