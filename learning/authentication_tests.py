from smtplib import SMTPException
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import EmailVerification


class SignupDeliveryTests(TestCase):
    @patch("learning.views.send_mail", return_value=0)
    def test_signup_does_not_persist_an_unverifiable_account_when_delivery_is_not_accepted(self, send_mail):
        response = self.client.post(
            reverse("learning:signup_submit"),
            {"email": "student@example.com", "password1": "safe-password", "password2": "safe-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "인증 메일을 보내지 못했습니다")
        self.assertFalse(User.objects.filter(email="student@example.com").exists())
        self.assertFalse(EmailVerification.objects.exists())
        send_mail.assert_called_once()

    @patch("learning.views.send_mail", side_effect=SMTPException("smtp unavailable"))
    def test_signup_rolls_back_when_the_mail_backend_raises(self, send_mail):
        response = self.client.post(
            reverse("learning:signup_submit"),
            {"email": "student@example.com", "password1": "safe-password", "password2": "safe-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "인증 메일을 보내지 못했습니다")
        self.assertFalse(User.objects.filter(email="student@example.com").exists())
        send_mail.assert_called_once()

    @patch("learning.views.send_mail", return_value=1)
    def test_resend_verification_rotates_the_token_and_extends_expiry_after_delivery_is_accepted(self, send_mail):
        user = User.objects.create_user(
            username="pending@example.com",
            email="pending@example.com",
            password="safe-password",
            is_active=False,
        )
        verification = EmailVerification.objects.create(
            user=user,
            expires_at=timezone.now() - timezone.timedelta(minutes=1),
        )
        old_token = verification.token
        session = self.client.session
        session["pending_verification_email"] = user.email
        session.save()

        response = self.client.post(reverse("learning:resend_verification"))

        self.assertRedirects(response, reverse("learning:verification_notice"))
        verification.refresh_from_db()
        self.assertNotEqual(verification.token, old_token)
        self.assertGreater(verification.expires_at, timezone.now())
        self.assertEqual(verification.send_count, 1)
        self.assertIsNotNone(verification.last_sent_at)
        send_mail.assert_called_once()
