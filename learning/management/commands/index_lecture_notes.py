import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

import fitz
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from pypdf import PdfReader

from learning.embeddings import generate_embedding
from learning.models import LectureChunk, LectureMaterial, Subject, Topic


FOLDER_SUBJECTS = {
    "discrete-mathematics": "이산수학",
    "java": "Java",
}


def needs_ocr(text):
    compact = re.sub(r"[\s\W_]", "", text)
    return len(compact) < 80 or text.count("\uf0fc") > 10


def ocr_page(page):
    pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "kor+eng"],
        input=pixmap.tobytes("png"),
        capture_output=True,
        check=True,
    )
    return result.stdout.decode("utf-8", errors="replace").strip()


class Command(BaseCommand):
    help = "data/lecture_notes의 PDF를 추출해 SQLite 강의록 색인을 생성합니다."

    def add_arguments(self, parser):
        parser.add_argument("--file", help="색인할 단일 PDF의 data/lecture_notes 기준 상대 경로")
        parser.add_argument(
            "--skip-embeddings",
            action="store_true",
            help="Ollama 임베딩 생성 없이 텍스트 색인만 갱신합니다.",
        )

    def handle(self, *args, **options):
        root = Path(settings.LECTURE_NOTES_DIR)
        if not root.exists():
            raise CommandError(f"강의록 폴더가 없습니다: {root}")

        indexed = 0
        for folder_name, subject_name in FOLDER_SUBJECTS.items():
            subject = Subject.objects.filter(name=subject_name).first()
            if not subject:
                self.stdout.write(self.style.WARNING(f"건너뜀: {subject_name} 과목이 없습니다. seed_learning_data를 먼저 실행하세요."))
                continue
            pdf_paths = sorted((root / folder_name).glob("*.pdf"))
            if options["file"]:
                expected = root / options["file"]
                if expected.parent.name == folder_name and expected.exists():
                    pdf_paths = [expected]
                else:
                    pdf_paths = [path for path in pdf_paths if unquote(path.name) == expected.name]
            for pdf_path in pdf_paths:
                relative_path = str(pdf_path.relative_to(settings.BASE_DIR))
                title = unquote(pdf_path.stem)
                reader = PdfReader(str(pdf_path))
                document = fitz.open(pdf_path)
                material, _ = LectureMaterial.objects.update_or_create(
                    source_path=relative_path,
                    defaults={"subject": subject, "title": title, "page_count": len(reader.pages)},
                )
                LectureChunk.objects.filter(material=material).delete()
                lecture_number = self._lecture_number(title)
                topic = Topic.objects.filter(subject=subject, name=f"{lecture_number}강").first() if lecture_number else None
                for page_number, pdf_page in enumerate(reader.pages, start=1):
                    text = (pdf_page.extract_text() or "").strip()
                    if needs_ocr(text):
                        text = ocr_page(document[page_number - 1])
                    if text:
                        embedding = []
                        if not options["skip_embeddings"]:
                            embedding = generate_embedding(text)
                        LectureChunk.objects.create(
                            material=material,
                            topic=topic,
                            page_number=page_number,
                            content=text,
                            embedding=embedding,
                        )
                indexed += 1
                self.stdout.write(f"색인 완료: {relative_path}")
        self.stdout.write(self.style.SUCCESS(f"강의록 PDF {indexed}개 색인 완료"))

    @staticmethod
    def _lecture_number(title):
        match = re.search(r"(?:_|\s)(\d{1,2})강", title)
        return int(match.group(1)) if match else None
