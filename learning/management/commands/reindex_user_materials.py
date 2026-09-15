from django.core.management.base import BaseCommand, CommandError

from learning.models import Project, UserMaterial
from learning.user_materials import index_user_material


class Command(BaseCommand):
    help = "지정한 프로젝트의 준비 완료 PDF 자료를 현재 추출·임베딩 정책으로 재색인합니다."

    def add_arguments(self, parser):
        parser.add_argument("--project-id", type=int, required=True, help="재색인할 프로젝트 ID")

    def handle(self, *args, **options):
        project = Project.objects.filter(pk=options["project_id"]).first()
        if project is None:
            raise CommandError("프로젝트를 찾을 수 없습니다.")

        materials = list(project.materials.filter(status=UserMaterial.Status.READY).order_by("id"))
        for material in materials:
            self.stdout.write(f"재색인 중: {material.title}")
            index_user_material(material)
        self.stdout.write(self.style.SUCCESS(f"프로젝트 {project.id} 자료 {len(materials)}개 재색인 완료"))
