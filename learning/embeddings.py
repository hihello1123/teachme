import json
import math
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.conf import settings


def generate_embedding(text):
    text = text.strip()
    if not text:
        return []
    payload = {
        "model": settings.OLLAMA_EMBEDDING_MODEL,
        "prompt": text,
    }
    request = Request(
        f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/embeddings",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=60) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (URLError, json.JSONDecodeError) as error:
        raise RuntimeError("Ollama 임베딩을 생성하지 못했습니다. 서버와 임베딩 모델 설정을 확인해 주세요.") from error
    embedding = data.get("embedding")
    if not isinstance(embedding, list):
        raise RuntimeError("Ollama 임베딩 응답 형식이 올바르지 않습니다.")
    return embedding


def cosine_similarity(left, right):
    if not left or not right or len(left) != len(right):
        return 0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0
    return dot / (left_norm * right_norm)
