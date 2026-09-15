from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("learning", "0010_backfill_user_material_size_bytes"),
    ]

    operations = [
        migrations.AddField(
            model_name="learningsession",
            name="mode",
            field=models.CharField(
                choices=[("student", "AI 학생"), ("teacher", "AI 선생님")],
                default="student",
                max_length=10,
            ),
        ),
        migrations.AlterField(
            model_name="message",
            name="role",
            field=models.CharField(
                choices=[
                    ("user", "사용자"),
                    ("ai_student", "AI 학생"),
                    ("ai_teacher", "AI 선생님"),
                    ("system", "시스템"),
                ],
                max_length=20,
            ),
        ),
    ]
