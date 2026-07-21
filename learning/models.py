from django.db import models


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


class LearningSession(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "진행 중"
        COMPLETED = "completed", "완료"

    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="sessions")
    topic = models.ForeignKey(Topic, on_delete=models.PROTECT, related_name="sessions")
    title = models.CharField(max_length=200)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Message(models.Model):
    class Role(models.TextChoices):
        USER = "user", "사용자"
        AI_STUDENT = "ai_student", "AI 학생"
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

    session = models.OneToOneField(LearningSession, on_delete=models.CASCADE, related_name="report")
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

    @property
    def average_score(self):
        scores = [
            self.accuracy_score,
            self.clarity_score,
            self.logic_score,
            self.example_score,
            self.response_score,
        ]
        evaluated_scores = [score for score in scores if score is not None]
        return int(sum(evaluated_scores) / len(evaluated_scores) + 0.5)

    def __str__(self):
        return f"{self.session.title} 리포트"
