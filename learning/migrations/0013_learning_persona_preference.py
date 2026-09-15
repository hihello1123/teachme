from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("learning", "0012_learning_session_persona_mbti"),
    ]

    operations = [
        migrations.CreateModel(
            name="LearningPersonaPreference",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("student_mbti", models.CharField(choices=[
                    ("ISTJ", "ISTJ"), ("ISFJ", "ISFJ"), ("INFJ", "INFJ"), ("INTJ", "INTJ"),
                    ("ISTP", "ISTP"), ("ISFP", "ISFP"), ("INFP", "INFP"), ("INTP", "INTP"),
                    ("ESTP", "ESTP"), ("ESFP", "ESFP"), ("ENFP", "ENFP"), ("ENTP", "ENTP"),
                    ("ESTJ", "ESTJ"), ("ESFJ", "ESFJ"), ("ENFJ", "ENFJ"), ("ENTJ", "ENTJ"),
                ], default="INFP", max_length=4)),
                ("teacher_mbti", models.CharField(choices=[
                    ("ISTJ", "ISTJ"), ("ISFJ", "ISFJ"), ("INFJ", "INFJ"), ("INTJ", "INTJ"),
                    ("ISTP", "ISTP"), ("ISFP", "ISFP"), ("INFP", "INFP"), ("INTP", "INTP"),
                    ("ESTP", "ESTP"), ("ESFP", "ESFP"), ("ENFP", "ENFP"), ("ENTP", "ENTP"),
                    ("ESTJ", "ESTJ"), ("ESFJ", "ESFJ"), ("ENFJ", "ENFJ"), ("ENTJ", "ENTJ"),
                ], default="INTJ", max_length=4)),
                ("user", models.OneToOneField(on_delete=models.deletion.CASCADE, related_name="learning_persona_preference", to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
