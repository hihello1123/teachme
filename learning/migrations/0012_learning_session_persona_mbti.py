from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("learning", "0011_learning_session_mode_and_teacher_role"),
    ]

    operations = [
        migrations.AddField(
            model_name="learningsession",
            name="persona_mbti",
            field=models.CharField(blank=True, choices=[
                ("ISTJ", "ISTJ"), ("ISFJ", "ISFJ"), ("INFJ", "INFJ"), ("INTJ", "INTJ"),
                ("ISTP", "ISTP"), ("ISFP", "ISFP"), ("INFP", "INFP"), ("INTP", "INTP"),
                ("ESTP", "ESTP"), ("ESFP", "ESFP"), ("ENFP", "ENFP"), ("ENTP", "ENTP"),
                ("ESTJ", "ESTJ"), ("ESFJ", "ESFJ"), ("ENFJ", "ENFJ"), ("ENTJ", "ENTJ"),
            ], default="", max_length=4),
        ),
    ]
