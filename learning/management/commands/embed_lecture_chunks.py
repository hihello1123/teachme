from django.core.management.base import BaseCommand

from learning.embeddings import generate_embedding
from learning.models import LectureChunk


class Command(BaseCommand):
    help = "기존 강의록 텍스트 조각에 Ollama 임베딩을 생성합니다."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, help="처리할 최대 강의록 조각 수")
        parser.add_argument("--refresh", action="store_true", help="이미 저장된 임베딩도 다시 생성합니다.")

    def handle(self, *args, **options):
        chunks = LectureChunk.objects.select_related("material", "topic").order_by("id")
        if not options["refresh"]:
            chunks = chunks.filter(embedding=[])
        if options["limit"]:
            chunks = chunks[: options["limit"]]

        embedded = 0
        for chunk in chunks:
            chunk.embedding = generate_embedding(chunk.content)
            chunk.save(update_fields=["embedding"])
            embedded += 1
            self.stdout.write(f"임베딩 완료: {chunk.material.title} {chunk.page_number}쪽")

        self.stdout.write(self.style.SUCCESS(f"강의록 조각 {embedded}개 임베딩 완료"))
