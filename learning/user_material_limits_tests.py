from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from .models import Project, UserMaterial
from .user_materials import MaterialProcessingError, index_user_material


class UserMaterialIndexingLimitTests(TestCase):
    @override_settings(MAX_USER_MATERIAL_PAGE_TEXT_CHARACTERS=10)
    @patch("learning.user_materials.PdfReader")
    def test_marks_material_failed_when_a_page_exceeds_the_text_limit(self, pdf_reader):
        user = User.objects.create_user(username="student@example.com", email="student@example.com", password="safe-password")
        project = Project.objects.create(owner=user, name="자료구조")
        material = UserMaterial.objects.create(owner=user, project=project, title="too-large", file="materials/too-large.pdf")
        page = Mock()
        page.extract_text.return_value = "01234567890"
        pdf_reader.return_value.pages = [page]

        with self.assertRaises(MaterialProcessingError):
            index_user_material(material)

        material.refresh_from_db()
        self.assertEqual(material.status, UserMaterial.Status.FAILED)
        self.assertIn("페이지 텍스트", material.error_message)
