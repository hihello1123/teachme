import json
import os
import plistlib
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase


BASE_DIR = Path(__file__).resolve().parent.parent
LAUNCHD_DIR = BASE_DIR / "ops" / "launchd"
VALID_PRODUCTION_SECRET_KEY = "teachme-production-test-secret-key-0123456789-abcdefghijklmnopqrstuvwxyz"
PRODUCTION_ENVIRONMENT = {
    "TEACHME_ENV": "production",
    "DJANGO_SECRET_KEY": VALID_PRODUCTION_SECRET_KEY,
    "DEBUG": "False",
    "ALLOWED_HOSTS": "teachme.example.com",
    "CSRF_TRUSTED_ORIGINS": "https://teachme.example.com",
}


class LaunchdSecurityTests(SimpleTestCase):
    def test_teachme_jobs_do_not_start_or_restart_automatically(self):
        plists = sorted(LAUNCHD_DIR.glob("com.george.teachme.*.plist"))

        self.assertTrue(plists)
        for plist_path in plists:
            with self.subTest(plist=plist_path.name), plist_path.open("rb") as plist_file:
                plist = plistlib.load(plist_file)

                self.assertNotIn("RunAtLoad", plist)
                self.assertNotIn("KeepAlive", plist)

    def test_ngrok_disabled_status_is_documented(self):
        documentation = (LAUNCHD_DIR / "README.md").read_text(encoding="utf-8")

        self.assertIn("intentionally disabled", documentation)
        self.assertIn("authentication", documentation)
        self.assertIn("ownership", documentation)
        self.assertIn("Ollama", documentation)
        self.assertIn("수동", documentation)


class SettingsSecurityTests(SimpleTestCase):
    def import_settings(self, environment, unset=()):
        command_environment = os.environ.copy()
        for name in unset:
            command_environment.pop(name, None)
        command_environment.update(environment)
        command = [
            sys.executable,
            "-c",
            (
                "import json; import dotenv; "
                "dotenv.load_dotenv = lambda *args, **kwargs: False; "
                "import config.settings as settings; "
                "print(json.dumps({'environment': settings.TEACHME_ENV, "
                "'debug': settings.DEBUG, 'allowed_hosts': settings.ALLOWED_HOSTS, "
                "'llm_provider': settings.LLM_PROVIDER, "
                "'ssl_redirect': getattr(settings, 'SECURE_SSL_REDIRECT', False), "
                "'proxy_ssl_header': getattr(settings, 'SECURE_PROXY_SSL_HEADER', None), "
                "'session_cookie_secure': getattr(settings, 'SESSION_COOKIE_SECURE', False), "
                "'csrf_cookie_secure': getattr(settings, 'CSRF_COOKIE_SECURE', False), "
                "'hsts_seconds': getattr(settings, 'SECURE_HSTS_SECONDS', 0), "
                "'hsts_include_subdomains': getattr(settings, 'SECURE_HSTS_INCLUDE_SUBDOMAINS', False), "
                "'hsts_preload': getattr(settings, 'SECURE_HSTS_PRELOAD', False)}))"
            ),
        ]
        return subprocess.run(
            command,
            cwd=BASE_DIR,
            env=command_environment,
            text=True,
            capture_output=True,
            check=False,
        )

    def run_manage_check(self, environment, *arguments):
        command_environment = os.environ.copy()
        command_environment.update(environment)
        return subprocess.run(
            [sys.executable, "manage.py", "check", *arguments],
            cwd=BASE_DIR,
            env=command_environment,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_development_defaults_preserve_local_mock_workflow(self):
        result = self.import_settings(
            {},
            unset=(
                "TEACHME_ENV",
                "DJANGO_SECRET_KEY",
                "DEBUG",
                "ALLOWED_HOSTS",
                "CSRF_TRUSTED_ORIGINS",
                "LLM_PROVIDER",
            ),
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        settings = json.loads(result.stdout)
        self.assertEqual(settings["environment"], "development")
        self.assertTrue(settings["debug"])
        self.assertEqual(settings["allowed_hosts"], ["127.0.0.1", "localhost"])
        self.assertEqual(settings["llm_provider"], "mock")
        self.assertFalse(settings["ssl_redirect"])
        self.assertIsNone(settings["proxy_ssl_header"])

    def test_production_rejects_missing_required_configuration(self):
        result = self.import_settings(
            {
                "TEACHME_ENV": "production",
                "DJANGO_SECRET_KEY": "",
                "DEBUG": "False",
                "ALLOWED_HOSTS": "",
                "CSRF_TRUSTED_ORIGINS": "",
            }
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", result.stderr)

    def test_production_rejects_debug_enabled(self):
        result = self.import_settings(
            {
                "TEACHME_ENV": "production",
                "DJANGO_SECRET_KEY": VALID_PRODUCTION_SECRET_KEY,
                "DEBUG": "True",
                "ALLOWED_HOSTS": "teachme.example.com",
                "CSRF_TRUSTED_ORIGINS": "https://teachme.example.com",
            }
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("TEACHME_ENV=production requires DEBUG=False", result.stderr)

    def test_production_rejects_non_false_debug_value(self):
        result = self.import_settings(
            {
                "TEACHME_ENV": "production",
                "DJANGO_SECRET_KEY": VALID_PRODUCTION_SECRET_KEY,
                "DEBUG": "yes",
                "ALLOWED_HOSTS": "teachme.example.com",
                "CSRF_TRUSTED_ORIGINS": "https://teachme.example.com",
            }
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("TEACHME_ENV=production requires DEBUG=False", result.stderr)

    def test_production_rejects_insecure_default_secret_key(self):
        result = self.import_settings(
            {
                "TEACHME_ENV": "production",
                "DJANGO_SECRET_KEY": "django-insecure-teachme-dev-key",
                "DEBUG": "False",
                "ALLOWED_HOSTS": "teachme.example.com",
                "CSRF_TRUSTED_ORIGINS": "https://teachme.example.com",
            }
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("non-default, non-insecure DJANGO_SECRET_KEY", result.stderr)

    def test_production_rejects_short_or_repetitive_secret_keys(self):
        weak_secrets = {
            "short": "short-production-key",
            "repetitive": "a" * 50,
        }

        for name, secret_key in weak_secrets.items():
            with self.subTest(secret_key=name):
                result = self.import_settings(
                    PRODUCTION_ENVIRONMENT | {"DJANGO_SECRET_KEY": secret_key}
                )

                self.assertNotEqual(result.returncode, 0)
                self.assertIn("at least 50 characters and 8 unique characters", result.stderr)

    def test_production_requires_hosts_and_csrf_origins(self):
        missing_values = (
            ("ALLOWED_HOSTS", "TEACHME_ENV=production requires a nonempty ALLOWED_HOSTS."),
            ("CSRF_TRUSTED_ORIGINS", "TEACHME_ENV=production requires a nonempty CSRF_TRUSTED_ORIGINS."),
        )

        for missing_name, expected_error in missing_values:
            with self.subTest(missing_name=missing_name):
                environment = PRODUCTION_ENVIRONMENT | {missing_name: ""}

                result = self.import_settings(environment)

                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected_error, result.stderr)

    def test_production_rejects_wildcard_allowed_hosts(self):
        result = self.import_settings(PRODUCTION_ENVIRONMENT | {"ALLOWED_HOSTS": "*"})

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("django.core.exceptions.ImproperlyConfigured", result.stderr)
        self.assertIn("TEACHME_ENV=production does not permit ALLOWED_HOSTS='*'.", result.stderr)

    def test_valid_production_configuration_enables_tls_security_settings(self):
        result = self.import_settings(PRODUCTION_ENVIRONMENT)

        self.assertEqual(result.returncode, 0, result.stderr)
        settings = json.loads(result.stdout)
        self.assertEqual(settings["environment"], "production")
        self.assertFalse(settings["debug"])
        self.assertEqual(settings["allowed_hosts"], ["teachme.example.com"])
        self.assertTrue(settings["ssl_redirect"])
        self.assertEqual(settings["proxy_ssl_header"], ["HTTP_X_FORWARDED_PROTO", "https"])
        self.assertTrue(settings["session_cookie_secure"])
        self.assertTrue(settings["csrf_cookie_secure"])
        self.assertEqual(settings["hsts_seconds"], 31_536_000)
        self.assertTrue(settings["hsts_include_subdomains"])
        self.assertTrue(settings["hsts_preload"])

    def test_valid_production_deploy_check_emits_no_warnings(self):
        result = self.run_manage_check(PRODUCTION_ENVIRONMENT, "--deploy")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("System check identified no issues (0 silenced).", result.stdout)
