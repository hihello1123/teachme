import re
import subprocess

import fitz
from django.utils import timezone
from pypdf import PdfReader

from .embeddings import generate_embedding
from .models import UserMaterial, UserMaterialChunk


class MaterialProcessingError(RuntimeError):
    pass


def needs_ocr(text: str) -> bool:
    compact = re.sub(r"[\s\W_]", "", text)
    return len(compact) < 80 or text.count("\uf0fc") > 10


def ocr_page(page) -> str:
    pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "kor+eng"],
        input=pixmap.tobytes("png"),
        capture_output=True,
        check=True,
    )
    return result.stdout.decode("utf-8", errors="replace").strip()


def index_user_material(material):
    material.status = UserMaterial.Status.PROCESSING
    material.error_message = ""
    material.save(update_fields=["status", "error_message"])
    document = None
    try:
        reader = PdfReader(material.file.path)
        UserMaterialChunk.objects.filter(material=material).delete()
        for page_number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if needs_ocr(text):
                if document is None:
                    document = fitz.open(material.file.path)
                text = ocr_page(document[page_number - 1])
            if not text:
                continue
            UserMaterialChunk.objects.create(
                material=material,
                page_number=page_number,
                content=text,
                embedding=generate_embedding(text),
            )
        material.page_count = len(reader.pages)
        material.status = UserMaterial.Status.READY
        material.indexed_at = timezone.now()
        material.save(update_fields=["page_count", "status", "indexed_at"])
    except Exception as error:
        material.status = UserMaterial.Status.FAILED
        material.error_message = str(error)[:255]
        material.save(update_fields=["status", "error_message"])
        raise
    finally:
        if document is not None:
            document.close()
