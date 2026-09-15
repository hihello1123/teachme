from unittest.mock import patch

from django.test import SimpleTestCase

from .tasks import enqueue_user_material_index


class UserMaterialTaskTests(SimpleTestCase):
    @patch("learning.tasks.async_task")
    def test_enqueues_material_indexing_as_a_background_task(self, async_task):
        enqueue_user_material_index(42)

        async_task.assert_called_once_with("learning.tasks.index_user_material_task", 42)
