from unittest.mock import MagicMock, Mock, patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from .models import Project, UserMaterial
from .user_materials import index_user_material


class UserMaterialIndexingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="student@example.com", email="student@example.com", password="safe-password")
        self.project = Project.objects.create(owner=self.user, name="자료구조")

    @override_settings(MAX_USER_MATERIAL_PAGE_TEXT_CHARACTERS=10)
    @patch("learning.user_materials.generate_embedding", return_value=[])
    @patch("learning.user_materials.PdfReader")
    def test_indexes_text_that_exceeds_the_removed_legacy_page_limit(self, pdf_reader, _generate_embedding):
        material = UserMaterial.objects.create(owner=self.user, project=self.project, title="long-text", file="materials/long-text.pdf")
        page = Mock()
        page.extract_text.return_value = "0123456789" * 9
        pdf_reader.return_value.pages = [page]

        index_user_material(material)

        material.refresh_from_db()
        self.assertEqual(material.status, UserMaterial.Status.READY)
        self.assertEqual(material.chunks.get().content, "0123456789" * 9)

    @patch("learning.user_materials.generate_embedding", return_value=[])
    @patch("learning.user_materials.ocr_page", return_value="스캔 문서 OCR 결과", create=True)
    @patch("learning.user_materials.fitz", create=True)
    @patch("learning.user_materials.PdfReader")
    def test_uses_ocr_for_a_page_without_a_text_layer(self, pdf_reader, fitz, ocr_page, _generate_embedding):
        material = UserMaterial.objects.create(owner=self.user, project=self.project, title="scanned", file="materials/scanned.pdf")
        page = Mock()
        page.extract_text.return_value = ""
        pdf_reader.return_value.pages = [page]
        document = MagicMock()
        fitz.open.return_value = document

        index_user_material(material)

        material.refresh_from_db()
        self.assertEqual(material.status, UserMaterial.Status.READY)
        self.assertEqual(material.chunks.get().content, "스캔 문서 OCR 결과")
        ocr_page.assert_called_once_with(document[0])
