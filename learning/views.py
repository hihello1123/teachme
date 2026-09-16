from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from .access import verified_user_required
from .forms import LoginForm, MessageForm, ProjectForm, SignUpForm, UserMaterialForm
from .models import COMPOSER_SHORTCUT_CHOICES, EmailVerification, EvaluationReport, LearningPersonaPreference, LearningSession, MBTI_CHOICES, Project, UserMaterial
from .services import add_user_message, complete_learning_session, generate_ai_reply, generate_evaluation_report, start_learning_session
from .tasks import enqueue_user_material_index


class EmailDeliveryError(RuntimeError):
    pass


VERIFICATION_LINK_LIFETIME = timedelta(hours=24)
VERIFICATION_RESEND_COOLDOWN = timedelta(minutes=1)
MAX_VERIFICATION_SENDS = 5


def send_verification_email(request, verification):
    url = request.build_absolute_uri(reverse("learning:verify_email", args=[verification.token]))
    delivered = send_mail(
        "[TeachMe] 이메일 인증",
        f"아래 링크를 열어 가입을 완료해 주세요.\n\n{url}\n\n링크는 24시간 유효합니다.",
        None,
        [verification.user.email],
    )
    if delivered != 1:
        raise EmailDeliveryError("Verification email was not accepted by the configured backend.")


@require_GET
def home(request): return render(request, "learning/home.html")

@require_GET
def signup(request): return render(request, "learning/signup.html", {"form": SignUpForm()})

@require_POST
def signup_submit(request):
    form = SignUpForm(request.POST)
    if not form.is_valid(): return render(request, "learning/signup.html", {"form": form})
    email = form.cleaned_data["email"]
    try:
        with transaction.atomic():
            user = User.objects.create_user(username=email, email=email, password=form.cleaned_data["password1"], is_active=False)
            verification = EmailVerification.objects.create(user=user, expires_at=timezone.now() + VERIFICATION_LINK_LIFETIME)
            send_verification_email(request, verification)
            verification.last_sent_at = timezone.now()
            verification.send_count = 1
            verification.save(update_fields=["last_sent_at", "send_count"])
    except (EmailDeliveryError, OSError):
        messages.error(request, "인증 메일을 보내지 못했습니다. 잠시 후 다시 시도해 주세요.")
        return render(request, "learning/signup.html", {"form": form})
    request.session["pending_verification_email"] = email
    return redirect("learning:verification_notice")

@require_GET
def verification_notice(request): return render(request, "learning/verification_notice.html", {"email": request.session.get("pending_verification_email")})


@require_POST
def resend_verification(request):
    email = request.session.get("pending_verification_email")
    if not email:
        messages.error(request, "인증을 다시 보내려면 로그인해 주세요.")
        return redirect("learning:login")

    try:
        with transaction.atomic():
            verification = EmailVerification.objects.select_for_update().select_related("user").get(user__email=email)
            if verification.is_verified or verification.user.is_active:
                messages.success(request, "이메일 인증이 이미 완료되었습니다. 로그인해 주세요.")
                return redirect("learning:login")
            now = timezone.now()
            if verification.send_count >= MAX_VERIFICATION_SENDS:
                messages.error(request, "인증 메일 재전송 횟수를 초과했습니다. 잠시 후 다시 시도해 주세요.")
                return redirect("learning:verification_notice")
            if verification.last_sent_at and now - verification.last_sent_at < VERIFICATION_RESEND_COOLDOWN:
                messages.error(request, "인증 메일은 1분에 한 번만 다시 보낼 수 있습니다.")
                return redirect("learning:verification_notice")
            verification.token = uuid4()
            verification.expires_at = now + VERIFICATION_LINK_LIFETIME
            send_verification_email(request, verification)
            verification.last_sent_at = now
            verification.send_count += 1
            verification.save(update_fields=["token", "expires_at", "last_sent_at", "send_count"])
    except (EmailVerification.DoesNotExist, EmailDeliveryError, OSError):
        messages.error(request, "인증 메일을 보내지 못했습니다. 잠시 후 다시 시도해 주세요.")
        return redirect("learning:verification_notice")

    messages.success(request, "인증 메일을 다시 보냈습니다. 받은편지함과 스팸함을 확인해 주세요.")
    return redirect("learning:verification_notice")


@require_GET
def verify_email(request, token):
    verification = get_object_or_404(EmailVerification.objects.select_related("user"), token=token)
    if not verification.is_valid:
        messages.error(request, "인증 링크가 만료되었거나 이미 사용되었습니다.")
        return redirect("learning:login")
    verification.verified_at = timezone.now(); verification.save(update_fields=["verified_at"])
    verification.user.is_active = True; verification.user.save(update_fields=["is_active"])
    messages.success(request, "이메일 인증이 완료되었습니다. 로그인해 주세요.")
    return redirect("learning:login")

@require_GET
def login_view(request): return render(request, "learning/login.html", {"form": LoginForm()})

@require_POST
def login_submit(request):
    form = LoginForm(request.POST)
    if not form.is_valid(): return render(request, "learning/login.html", {"form": form})
    user = authenticate(request, username=form.cleaned_data["email"].lower(), password=form.cleaned_data["password"])
    if user is None:
        messages.error(request, "이메일 인증을 완료했는지, 비밀번호가 올바른지 확인해 주세요.")
        return render(request, "learning/login.html", {"form": form})
    login(request, user); return redirect("learning:project_list")

@require_POST
def logout_view(request): logout(request); return redirect("learning:home")

def owned_project(request, project_id): return get_object_or_404(Project, pk=project_id, owner=request.user)


@verified_user_required
@require_POST
def persona_preferences(request):
    student_mbti = request.POST.get("student_mbti", "")
    teacher_mbti = request.POST.get("teacher_mbti", "")
    composer_shortcut = request.POST.get("composer_shortcut", "enter_newline")
    valid_mbti = dict(MBTI_CHOICES)
    valid_shortcuts = dict(COMPOSER_SHORTCUT_CHOICES)
    if student_mbti not in valid_mbti or teacher_mbti not in valid_mbti or composer_shortcut not in valid_shortcuts:
        messages.error(request, "지원하지 않는 대화 설정입니다.")
    else:
        preference, _ = LearningPersonaPreference.objects.get_or_create(user=request.user)
        preference.student_mbti = student_mbti
        preference.teacher_mbti = teacher_mbti
        preference.composer_shortcut = composer_shortcut
        preference.save(update_fields=["student_mbti", "teacher_mbti", "composer_shortcut"])
        messages.success(request, "AI 성향과 메시지 입력 방식을 저장했습니다.")
    next_url = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(next_url)
    return redirect("learning:project_list")


@verified_user_required
@require_GET
def project_list(request):
    projects = Project.objects.filter(owner=request.user).prefetch_related("materials", "sessions")
    return render(request, "learning/project_list.html", {"projects": projects, "form": ProjectForm()})


@verified_user_required
@require_GET
def project_create(request):
    return render(request, "learning/project_create.html", {"form": ProjectForm()})


@verified_user_required
@require_POST
def project_create_submit(request):
    form = ProjectForm(request.POST)
    if not form.is_valid():
        return render(request, "learning/project_create.html", {"form": form})
    project, created = Project.objects.get_or_create(owner=request.user, name=form.cleaned_data["name"], defaults={"description": form.cleaned_data["description"]})
    if not created:
        messages.error(request, "같은 이름의 프로젝트가 이미 있습니다.")
        return redirect("learning:project_list")
    return redirect("learning:project_detail", project_id=project.id)


@verified_user_required
@require_GET
def project_detail(request, project_id):
    project = owned_project(request, project_id)
    return render(
        request,
        "learning/project_detail.html",
        {
            "project": project,
            "materials": project.materials.all(),
            "sessions": project.sessions.select_related("subject", "topic").prefetch_related("reports"),
            "form": UserMaterialForm(),
            "mbti_choices": MBTI_CHOICES,
        },
    )


@verified_user_required
@require_POST
def project_start_session(request, project_id):
    project = owned_project(request, project_id)
    if not project.materials.filter(status=UserMaterial.Status.READY).exists():
        messages.error(request, "준비 완료된 PDF 자료를 하나 이상 올린 뒤 학습을 시작해 주세요.")
        return redirect("learning:project_detail", project_id=project.id)
    mode = request.POST.get("mode", LearningSession.Mode.STUDENT)
    persona_mbti = request.POST.get("persona_mbti")
    if not persona_mbti:
        preference, _ = LearningPersonaPreference.objects.get_or_create(user=request.user)
        persona_mbti = preference.student_mbti if mode == LearningSession.Mode.STUDENT else preference.teacher_mbti
    try:
        session = start_learning_session(project, owner=request.user, mode=mode, persona_mbti=persona_mbti)
    except ValueError as error:
        messages.error(request, str(error))
        return redirect("learning:project_detail", project_id=project.id)
    return redirect("learning:session_detail", session_id=session.id)

def owned_session(request, session_id): return get_object_or_404(LearningSession, pk=session_id, owner=request.user)

@verified_user_required
@require_GET
def session_detail(request, session_id):
    session = owned_session(request, session_id)
    if session.status == LearningSession.Status.COMPLETED:
        return redirect("learning:session_list")
    form = MessageForm()
    placeholder = "AI 선생님에게 궁금한 내용을 질문해 주세요." if session.mode == LearningSession.Mode.TEACHER else "AI 학생에게 개념을 설명해 주세요."
    preference, _ = LearningPersonaPreference.objects.get_or_create(user=request.user)
    shortcut_hint = dict(COMPOSER_SHORTCUT_CHOICES)[preference.composer_shortcut]
    form.fields["content"].widget.attrs["placeholder"] = f"{placeholder} · {shortcut_hint}"
    return render(
        request,
        "learning/chat.html",
        {
            "session": session,
            "chat_messages": session.messages.all(),
            "form": form,
            "reports": session.reports.order_by("-created_at", "-id"),
        },
    )

@verified_user_required
@require_POST
def add_message(request, session_id):
    session = owned_session(request, session_id); form = MessageForm(request.POST)
    if form.is_valid():
        try: add_user_message(session.id, form.cleaned_data["content"]); generate_ai_reply(session)
        except (RuntimeError, ValueError) as error: messages.error(request, str(error), extra_tags="chat-error")
    else: messages.error(request, "설명을 입력해 주세요.", extra_tags="chat-error")
    return redirect("learning:session_detail", session_id=session.id)

@verified_user_required
@require_GET
def session_reports(request, session_id):
    session = owned_session(request, session_id)
    return render(request, "learning/report_list.html", {"session": session, "reports": session.reports.all()})


@verified_user_required
@require_POST
def create_report(request, session_id):
    session = owned_session(request, session_id)
    if session.mode != LearningSession.Mode.STUDENT:
        messages.error(request, "AI 학생 모드에서만 학습 리포트를 만들 수 있습니다.", extra_tags="chat-error")
        return redirect("learning:session_detail", session_id=session.id)
    if session.status != LearningSession.Status.ACTIVE:
        messages.error(request, "종료된 학습 세션에서는 리포트를 만들 수 없습니다.", extra_tags="chat-error")
        return redirect("learning:session_list")
    try:
        report = generate_evaluation_report(session)
    except RuntimeError as error:
        messages.error(request, str(error), extra_tags="chat-error")
        return redirect("learning:session_detail", session_id=session.id)
    return redirect("learning:report_detail", report_id=report.id)


@verified_user_required
@require_POST
def complete_session(request, session_id):
    session = owned_session(request, session_id)
    complete_learning_session(session.id)
    return redirect("learning:session_list")

@verified_user_required
@require_GET
def session_list(request): return render(request, "learning/session_list.html", {"sessions": LearningSession.objects.filter(owner=request.user).select_related("project", "subject", "topic").prefetch_related("reports")})

@verified_user_required
@require_POST
def delete_session(request, session_id): owned_session(request, session_id).delete(); return redirect("learning:session_list")

@verified_user_required
@require_GET
def report_detail(request, report_id):
    report = get_object_or_404(EvaluationReport.objects.select_related("session", "session__project", "session__subject", "session__topic"), pk=report_id, session__owner=request.user)
    return render(request, "learning/report_detail.html", {"report": report})

@verified_user_required
@require_GET
def material_list(request): return redirect("learning:project_list")

@verified_user_required
@require_POST
def material_upload(request):
    messages.error(request, "자료는 프로젝트 안에서 업로드해 주세요.")
    return redirect("learning:project_list")


@verified_user_required
@require_POST
def project_material_upload(request, project_id):
    project = owned_project(request, project_id)
    form = UserMaterialForm(request.POST, request.FILES)
    if not form.is_valid():
        return render(request, "learning/project_detail.html", {"project": project, "materials": project.materials.all(), "sessions": project.sessions.select_related("subject", "topic").prefetch_related("reports"), "form": form})
    requested_size = sum(upload.size for upload in form.cleaned_data["files"])
    used_size = UserMaterial.objects.filter(owner=request.user).aggregate(total=Sum("size_bytes"))["total"] or 0
    if used_size + requested_size > settings.MAX_USER_MATERIAL_TOTAL_STORAGE:
        form.add_error("files", "자료 저장 공간 한도를 초과했습니다.")
        return render(request, "learning/project_detail.html", {"project": project, "materials": project.materials.all(), "sessions": project.sessions.select_related("subject", "topic").prefetch_related("reports"), "form": form})
    queued_count = 0
    for upload in form.cleaned_data["files"]:
        material = UserMaterial.objects.create(owner=request.user, project=project, title=upload.name.rsplit(".", 1)[0], file=upload, size_bytes=upload.size)
        transaction.on_commit(lambda material_id=material.id: enqueue_user_material_index(material_id))
        queued_count += 1
    messages.success(request, f"{queued_count}개 자료를 백그라운드 색인 대기열에 추가했습니다.")
    return redirect("learning:project_detail", project_id=project.id)

@verified_user_required
@require_POST
def material_delete(request, material_id):
    material = get_object_or_404(UserMaterial, pk=material_id, owner=request.user)
    material.file.delete(save=False); material.delete(); return redirect("learning:material_list")


@verified_user_required
@require_POST
def project_material_delete(request, project_id, material_id):
    project = owned_project(request, project_id)
    material = get_object_or_404(UserMaterial, pk=material_id, owner=request.user, project=project)
    material.file.delete(save=False)
    material.delete()
    return redirect("learning:project_detail", project_id=project.id)
