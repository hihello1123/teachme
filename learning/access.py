from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect


def verified_user_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("learning:login")
        verification = getattr(request.user, "email_verification", None)
        if not verification or not verification.is_verified:
            messages.error(request, "이메일 인증을 완료한 뒤 이용할 수 있습니다.")
            return redirect("learning:verification_notice")
        return view(request, *args, **kwargs)

    return wrapped
