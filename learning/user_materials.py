from django.conf import settings
from django.utils import timezone
from pypdf import PdfReader

from .embeddings import generate_embedding
from .models import UserMaterial, UserMaterialChunk


class MaterialProcessingError(RuntimeError):
    pass


def index_user_material(material):
    material.status = UserMaterial.Status.PROCESSING
    material.error_message = ""
    material.save(update_fields=["status", "error_message"])
    try:
        reader = PdfReader(material.file.path)
        if len(reader.pages) > settings.MAX_USER_MATERIAL_PAGES:
            raise MaterialProcessingError(f"PDF는 최대 {settings.MAX_USER_MATERIAL_PAGES}쪽까지 처리할 수 있습니다.")
        UserMaterialChunk.objects.filter(material=material).delete()
        total_text_characters = 0
        for page_number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text:
                continue
            if len(text) > settings.MAX_USER_MATERIAL_PAGE_TEXT_CHARACTERS:
                raise MaterialProcessingError("페이지 텍스트가 처리 가능한 크기를 초과했습니다.")
            total_text_characters += len(text)
            if total_text_characters > settings.MAX_USER_MATERIAL_TOTAL_TEXT_CHARACTERS:
                raise MaterialProcessingError("PDF 전체 텍스트가 처리 가능한 크기를 초과했습니다.")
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
