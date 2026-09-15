from .models import LearningPersonaPreference, MBTI_CHOICES


def learning_preferences(request):
    if not request.user.is_authenticated:
        return {}
    preference, _ = LearningPersonaPreference.objects.get_or_create(user=request.user)
    return {
        "learning_persona_preference": preference,
        "mbti_choices": MBTI_CHOICES,
    }
