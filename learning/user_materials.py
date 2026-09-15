import re
import subprocess

import fitz
from django.utils import timezone
from pypdf import PdfReader

from .embeddings import generate_embedding
from .models import UserMaterial, UserMaterialChunk


class MaterialProcessingError(RuntimeError):
    pass


def clean_extracted_text(text: str) -> str:
    cleaned_lines = []
    for raw_line in str(text or "").splitlines():
        line = raw_line.strip()
        letters_only = re.sub(r"[^A-Za-z]", "", line).upper()
        if letters_only == "KOREANATIONALOPENUNIVERSITY" or (
            "KOREANATIONAL" in letters_only and ("UNIVERS" in letters_only or "UNVERST" in letters_only)
        ):
            continue
        if line:
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def _text_quality_score(text: str) -> int:
    cleaned = clean_extracted_text(text)
    compact = re.sub(r"[\s\W_]", "", cleaned)
    tokens = re.findall(r"[가-힣A-Za-z0-9_]{2,}", cleaned.lower())
    informative_lines = sum(
        len(re.findall(r"[가-힣A-Za-z0-9_]{2,}", line)) >= 4
        for line in cleaned.splitlines()
    )
    sentence_like = any(
        re.search(r"[.!?]$", line.strip()) and len(re.findall(r"[가-힣A-Za-z0-9_]{2,}", line)) >= 6
        for line in cleaned.splitlines()
    )
    return len(compact) + (len(tokens) * 6) + (len(set(tokens)) * 2) + (informative_lines * 25) + (100 if sentence_like else 0)


def needs_ocr(text: str) -> bool:
    cleaned = clean_extracted_text(text)
    compact = re.sub(r"[\s\W_]", "", cleaned)
    tokens = re.findall(r"[가-힣A-Za-z0-9_]{2,}", cleaned.lower())
    informative_lines = sum(
        len(re.findall(r"[가-힣A-Za-z0-9_]{2,}", line)) >= 4
        for line in cleaned.splitlines()
    )
    return (
        len(compact) < 80
        or len(tokens) < 20
        or informative_lines == 0
        or str(text).count("\uf0fc") > 10
    )


def best_extracted_text(text: str, ocr_text: str) -> str:
    cleaned_text = clean_extracted_text(text)
    cleaned_ocr = clean_extracted_text(ocr_text)
    return cleaned_ocr if _text_quality_score(cleaned_ocr) > _text_quality_score(cleaned_text) else cleaned_text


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
            extracted_text = (page.extract_text() or "").strip()
            text = clean_extracted_text(extracted_text)
            if needs_ocr(extracted_text):
                if document is None:
                    document = fitz.open(material.file.path)
                text = best_extracted_text(extracted_text, ocr_page(document[page_number - 1]))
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
