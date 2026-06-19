from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .forms import MessageForm
from .models import EvaluationReport, LearningSession, Subject, Topic
from .services import (
    add_user_message,
    complete_learning_session,
    generate_ai_student_reply,
    start_learning_session,
)


@require_GET
def home(request):
    return render(request, "learning/home.html")


@require_GET
def subject_list(request):
    return render(request, "learning/subject_list.html", {"subjects": Subject.objects.all()})


@require_GET
def topic_list(request, subject_id):
    subject = get_object_or_404(Subject, pk=subject_id)
    return render(request, "learning/topic_list.html", {"subject": subject, "topics": subject.topics.all()})


@require_POST
def start_session(request, topic_id):
    get_object_or_404(Topic, pk=topic_id)
    session = start_learning_session(topic_id)
    return redirect("learning:session_detail", session_id=session.id)


@require_GET
def session_detail(request, session_id):
    session = get_object_or_404(LearningSession.objects.select_related("subject", "topic"), pk=session_id)
    if session.status == LearningSession.Status.COMPLETED:
        return redirect("learning:report_detail", report_id=session.report.id)
    return render(
        request,
        "learning/chat.html",
        {"session": session, "chat_messages": session.messages.all(), "form": MessageForm()},
    )


@require_POST
def add_message(request, session_id):
    session = get_object_or_404(LearningSession, pk=session_id)
    form = MessageForm(request.POST)
    if form.is_valid():
        try:
            add_user_message(session.id, form.cleaned_data["content"])
            generate_ai_student_reply(session)
        except (RuntimeError, ValueError) as error:
            messages.error(request, str(error), extra_tags="chat-error")
    else:
        messages.error(request, "설명을 입력해 주세요.", extra_tags="chat-error")
    return redirect("learning:session_detail", session_id=session.id)


@require_POST
def complete_session(request, session_id):
    session = get_object_or_404(LearningSession, pk=session_id)
    try:
        report = complete_learning_session(session.id)
    except RuntimeError as error:
        messages.error(request, str(error), extra_tags="chat-error")
        return redirect("learning:session_detail", session_id=session.id)
    return redirect("learning:report_detail", report_id=report.id)


@require_GET
def session_list(request):
    sessions = LearningSession.objects.select_related("subject", "topic", "report")
    return render(request, "learning/session_list.html", {"sessions": sessions})


@require_POST
def delete_session(request, session_id):
    session = get_object_or_404(LearningSession, pk=session_id)
    session.delete()
    messages.success(request, "학습 기록을 삭제했습니다.")
    return redirect("learning:session_list")


@require_GET
def report_detail(request, report_id):
    report = get_object_or_404(
        EvaluationReport.objects.select_related("session", "session__subject", "session__topic"),
        pk=report_id,
    )
    return render(request, "learning/report_detail.html", {"report": report})
