import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


MBTI_CHOICES = tuple((mbti, mbti) for mbti in (
    "ISTJ", "ISFJ", "INFJ", "INTJ",
    "ISTP", "ISFP", "INFP", "INTP",
    "ESTP", "ESFP", "ENFP", "ENTP",
    "ESTJ", "ESFJ", "ENFJ", "ENTJ",
))

COMPOSER_SHORTCUT_CHOICES = (
    ("enter_send", "Enter: 보내기 · Shift/Ctrl/⌘+Enter: 줄바꿈"),
    ("enter_newline", "Enter: 줄바꿈 · Shift/Ctrl/⌘+Enter: 보내기"),
)


class Subject(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Topic(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="topics")
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["subject", "name"], name="unique_topic_per_subject")]

    def __str__(self):
        return f"{self.subject.name} - {self.name}"


class LectureMaterial(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="lecture_materials")
    source_path = models.CharField(max_length=500, unique=True)
    title = models.CharField(max_length=255)
    page_count = models.PositiveIntegerField(default=0)
    indexed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["subject", "source_path"]

    def __str__(self):
        return self.title


class LectureChunk(models.Model):
    material = models.ForeignKey(LectureMaterial, on_delete=models.CASCADE, related_name="chunks")
    topic = models.ForeignKey(Topic, null=True, blank=True, on_delete=models.SET_NULL, related_name="lecture_chunks")
    page_number = models.PositiveIntegerField()
    content = models.TextField()
    embedding = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["material", "page_number"]
        constraints = [models.UniqueConstraint(fields=["material", "page_number"], name="unique_material_page")]

    def __str__(self):
        return f"{self.material.title} {self.page_number}쪽"


class Project(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="projects")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["owner", "name"], name="unique_project_per_owner")]

    def __str__(self):
        return self.name


class LearningSession(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "진행 중"
        COMPLETED = "completed", "완료"

    class Mode(models.TextChoices):
        STUDENT = "student", "AI 학생"
        TEACHER = "teacher", "AI 선생님"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="learning_sessions")
    project = models.ForeignKey(Project, null=True, blank=True, on_delete=models.SET_NULL, related_name="sessions")
    subject = models.ForeignKey(Subject, null=True, blank=True, on_delete=models.PROTECT, related_name="sessions")
    topic = models.ForeignKey(Topic, null=True, blank=True, on_delete=models.PROTECT, related_name="sessions")
    title = models.CharField(max_length=200)
    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.STUDENT)
    persona_mbti = models.CharField(max_length=4, choices=MBTI_CHOICES, blank=True, default="")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class LearningPersonaPreference(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="learning_persona_preference")
    student_mbti = models.CharField(max_length=4, choices=MBTI_CHOICES, default="INFP")
    teacher_mbti = models.CharField(max_length=4, choices=MBTI_CHOICES, default="INTJ")
    composer_shortcut = models.CharField(max_length=20, choices=COMPOSER_SHORTCUT_CHOICES, default="enter_newline")


class EmailVerification(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="email_verification")
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    expires_at = models.DateTimeField()
    verified_at = models.DateTimeField(null=True, blank=True)
    last_sent_at = models.DateTimeField(null=True, blank=True)
    send_count = models.PositiveSmallIntegerField(default=0)

    @property
    def is_valid(self):
        return self.verified_at is None and self.expires_at >= timezone.now()

    @property
    def is_verified(self):
        return self.verified_at is not None


class UserMaterial(models.Model):
    class Status(models.TextChoices):
        PROCESSING = "processing", "처리 중"
        READY = "ready", "준비 완료"
        FAILED = "failed", "처리 실패"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="materials")
    project = models.ForeignKey(Project, null=True, blank=True, on_delete=models.CASCADE, related_name="materials")
    subject = models.ForeignKey(Subject, null=True, blank=True, on_delete=models.SET_NULL, related_name="user_materials")
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to="materials/%Y/%m/%d")
    size_bytes = models.PositiveIntegerField(default=0)
    page_count = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PROCESSING)
    error_message = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    indexed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class UserMaterialChunk(models.Model):
    material = models.ForeignKey(UserMaterial, on_delete=models.CASCADE, related_name="chunks")
    page_number = models.PositiveIntegerField()
    content = models.TextField()
    embedding = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["material", "page_number"]
        constraints = [models.UniqueConstraint(fields=["material", "page_number"], name="unique_user_material_page")]


class Message(models.Model):
    class Role(models.TextChoices):
        USER = "user", "사용자"
        AI_STUDENT = "ai_student", "AI 학생"
        AI_TEACHER = "ai_teacher", "AI 선생님"
        SYSTEM = "system", "시스템"

    session = models.ForeignKey(LearningSession, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=20, choices=Role.choices)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.get_role_display()}: {self.content[:30]}"


class EvaluationReport(models.Model):
    class MisconceptionRisk(models.TextChoices):
        LOW = "low", "낮음"
        MEDIUM = "medium", "보통"
        HIGH = "high", "높음"

    session = models.ForeignKey(LearningSession, on_delete=models.CASCADE, related_name="reports")
    summary = models.TextField()
    accuracy_score = models.PositiveSmallIntegerField()
    clarity_score = models.PositiveSmallIntegerField()
    logic_score = models.PositiveSmallIntegerField()
    example_score = models.PositiveSmallIntegerField()
    response_score = models.PositiveSmallIntegerField(null=True, blank=True)
    misconception_risk = models.CharField(max_length=10, choices=MisconceptionRisk.choices)
    strong_points = models.TextField()
    weak_points = models.TextField()
    missing_core_concepts = models.TextField(blank=True, default="")
    misconceptions = models.TextField(blank=True, default="")
    review_recommendations = models.TextField()
    next_questions = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    @property
    def average_score(self):
        scores = [
            self.accuracy_score,
            self.clarity_score,
            self.logic_score,
            self.example_score,
        ]
        return int(sum(scores) / len(scores) + 0.5)

    def __str__(self):
        return f"{self.session.title} 리포트"
