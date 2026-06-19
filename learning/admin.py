from django.contrib import admin

from .models import EvaluationReport, LectureChunk, LectureMaterial, LearningSession, Message, Subject, Topic


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at")
    search_fields = ("name",)


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ("name", "subject", "created_at")
    list_filter = ("subject",)


@admin.register(LectureMaterial)
class LectureMaterialAdmin(admin.ModelAdmin):
    list_display = ("title", "subject", "page_count", "indexed_at")
    list_filter = ("subject",)


@admin.register(LectureChunk)
class LectureChunkAdmin(admin.ModelAdmin):
    list_display = ("material", "topic", "page_number")
    list_filter = ("material__subject", "topic")
    search_fields = ("content",)


@admin.register(LearningSession)
class LearningSessionAdmin(admin.ModelAdmin):
    list_display = ("title", "subject", "topic", "status", "created_at", "ended_at")
    list_filter = ("status", "subject")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("session", "role", "content", "created_at")
    list_filter = ("role",)


@admin.register(EvaluationReport)
class EvaluationReportAdmin(admin.ModelAdmin):
    list_display = ("session", "average_score", "misconception_risk", "created_at")
    list_filter = ("misconception_risk",)
