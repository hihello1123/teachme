from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from .models import Project, UserMaterial


class ReindexUserMaterialsCommandTests(TestCase):
    @patch("learning.management.commands.reindex_user_materials.index_user_material")
    def test_reindexes_only_ready_materials_in_the_requested_project(self, index_user_material):
        owner = User.objects.create_user(username="owner@example.com", email="owner@example.com", password="safe-password")
        project = Project.objects.create(owner=owner, name="운영체제")
        other_project = Project.objects.create(owner=owner, name="네트워크")
        ready = UserMaterial.objects.create(owner=owner, project=project, title="ready", file="materials/ready.pdf", status="ready")
        UserMaterial.objects.create(owner=owner, project=project, title="processing", file="materials/processing.pdf", status="processing")
        UserMaterial.objects.create(owner=owner, project=other_project, title="other", file="materials/other.pdf", status="ready")

        output = StringIO()
        call_command("reindex_user_materials", "--project-id", project.id, stdout=output)

        index_user_material.assert_called_once_with(ready)
        self.assertIn("자료 1개 재색인 완료", output.getvalue())
