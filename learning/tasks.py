from django_q.tasks import async_task

from .models import UserMaterial
from .user_materials import index_user_material


def enqueue_user_material_index(material_id: int) -> None:
    async_task("learning.tasks.index_user_material_task", material_id)


def index_user_material_task(material_id: int) -> None:
    material = UserMaterial.objects.filter(pk=material_id).first()
    if material is not None:
        index_user_material(material)
