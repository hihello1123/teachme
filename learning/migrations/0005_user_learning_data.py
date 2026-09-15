import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("learning", "0004_lecturechunk_embedding"),
    ]

    operations = [
        migrations.AddField(
            model_name="learningsession",
            name="owner",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="learning_sessions", to=settings.AUTH_USER_MODEL),
        ),
        migrations.CreateModel(
            name="EmailVerification",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("token", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("expires_at", models.DateTimeField()),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="email_verification", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="UserMaterial",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=255)),
                ("file", models.FileField(upload_to="materials/%Y/%m/%d")),
                ("page_count", models.PositiveIntegerField(default=0)),
                ("status", models.CharField(choices=[("processing", "처리 중"), ("ready", "준비 완료"), ("failed", "처리 실패")], default="processing", max_length=20)),
                ("error_message", models.CharField(blank=True, max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("indexed_at", models.DateTimeField(blank=True, null=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="materials", to=settings.AUTH_USER_MODEL)),
                ("subject", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="user_materials", to="learning.subject")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="UserMaterialChunk",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("page_number", models.PositiveIntegerField()),
                ("content", models.TextField()),
                ("embedding", models.JSONField(blank=True, default=list)),
                ("material", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="chunks", to="learning.usermaterial")),
            ],
            options={"ordering": ["material", "page_number"]},
        ),
        migrations.AddConstraint(
            model_name="usermaterialchunk",
            constraint=models.UniqueConstraint(fields=("material", "page_number"), name="unique_user_material_page"),
        ),
    ]
