from unittest.mock import MagicMock, Mock, patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from .models import Project, UserMaterial
from .user_materials import clean_extracted_text, index_user_material, needs_ocr


class UserMaterialIndexingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="student@example.com", email="student@example.com", password="safe-password")
        self.project = Project.objects.create(owner=self.user, name="자료구조")

    def test_removes_common_ocr_university_header_variants(self):
        text = """€B KOREANATIONAL OPENUNVERSTY
유비쿼터스 컴퓨팅의 특징"""

        self.assertEqual(clean_extracted_text(text), "유비쿼터스 컴퓨팅의 특징")

    def test_marks_definition_slide_with_only_diagram_labels_for_ocr(self):
        extracted_text = """K O R E A   N A T I O N A L   O P E N   U N I V E R S I T Y
유비쿼터스 컴퓨팅의 정의
언제 (any time)
어디서나 (any where)
어떠한 통신 단말기 (any device)
어느 통신망 (any network)
원하는 서비스"""

        self.assertTrue(needs_ocr(extracted_text))

    @patch("learning.user_materials.generate_embedding", return_value=[])
    @patch("learning.user_materials.ocr_page", return_value="유비쿼터스 컴퓨팅은 언제 어디서나 다양한 단말기와 통신망을 통해 원하는 서비스를 이용하는 환경을 지향한다.")
    @patch("learning.user_materials.fitz")
    @patch("learning.user_materials.PdfReader")
    def test_uses_higher_quality_ocr_text_for_a_diagram_heavy_page(self, pdf_reader, fitz, ocr_page, _generate_embedding):
        material = UserMaterial.objects.create(owner=self.user, project=self.project, title="diagram", file="materials/diagram.pdf")
        page = Mock()
        page.extract_text.return_value = """K O R E A   N A T I O N A L   O P E N   U N I V E R S I T Y
유비쿼터스 컴퓨팅의 정의
언제 (any time)
어디서나 (any where)
어떠한 통신 단말기 (any device)
어느 통신망 (any network)
원하는 서비스"""
        pdf_reader.return_value.pages = [page]
        document = MagicMock()
        fitz.open.return_value = document

        index_user_material(material)

        self.assertEqual(material.chunks.get().content, "유비쿼터스 컴퓨팅은 언제 어디서나 다양한 단말기와 통신망을 통해 원하는 서비스를 이용하는 환경을 지향한다.")
        ocr_page.assert_called_once_with(document[0])

    @override_settings(MAX_USER_MATERIAL_PAGE_TEXT_CHARACTERS=10)
    @patch("learning.user_materials.generate_embedding", return_value=[])
    @patch("learning.user_materials.PdfReader")
    def test_indexes_text_that_exceeds_the_removed_legacy_page_limit(self, pdf_reader, _generate_embedding):
        material = UserMaterial.objects.create(owner=self.user, project=self.project, title="long-text", file="materials/long-text.pdf")
        page = Mock()
        page.extract_text.return_value = "충분한 길이의 학습 자료 설명 문장입니다. " * 12
        pdf_reader.return_value.pages = [page]

        index_user_material(material)

        material.refresh_from_db()
        self.assertEqual(material.status, UserMaterial.Status.READY)
        self.assertEqual(material.chunks.get().content, ("충분한 길이의 학습 자료 설명 문장입니다. " * 12).strip())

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
