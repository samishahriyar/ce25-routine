import os
from pathlib import Path

import requests
from django.conf import settings
from django.core.management.base import BaseCommand

from apps.push.services import PushSendError, get_firebase_app

GOOGLE_ENDPOINTS = [
    ("OAuth2 Token", "https://oauth2.googleapis.com/token"),
    ("FCM HTTP v1", "https://fcm.googleapis.com/"),
    ("Topic Management (IID)", "https://iid.googleapis.com/iid/v1:batchAdd"),
]


class Command(BaseCommand):
    help = "Test server connectivity to Google FCM endpoints (respects HTTP_PROXY / HTTPS_PROXY)."

    def handle(self, *args, **options):
        self.stdout.write("=== CE'25 Routine Push Connectivity Check ===")
        http_proxy = os.getenv("HTTP_PROXY") or os.getenv("http_proxy")
        https_proxy = os.getenv("HTTPS_PROXY") or os.getenv("https_proxy")
        if http_proxy or https_proxy:
            self.stdout.write(f"Proxy detected: HTTP_PROXY={http_proxy or 'unset'} | HTTPS_PROXY={https_proxy or 'unset'}")
        else:
            self.stdout.write("Proxy: none (direct outbound connection)")

        cred_path = settings.FIREBASE_CREDENTIALS_PATH
        if cred_path:
            resolved = Path(cred_path).expanduser().resolve()
            self.stdout.write(f"FIREBASE_CREDENTIALS_PATH: {resolved} (exists={resolved.is_file()})")
        else:
            self.stdout.write(self.style.WARNING("FIREBASE_CREDENTIALS_PATH is not set in .env."))

        all_ok = True
        timeout = settings.FCM_REQUEST_TIMEOUT_SECONDS
        for label, url in GOOGLE_ENDPOINTS:
            try:
                # We only check TCP/TLS/proxy reachability — any HTTP response (even 400/404/405) means host is reachable.
                resp = requests.get(url, timeout=timeout)
                self.stdout.write(self.style.SUCCESS(f"OK      {label} ({url}) -> HTTP {resp.status_code}"))
            except requests.exceptions.ProxyError as exc:
                all_ok = False
                self.stdout.write(
                    self.style.ERROR(
                        f"BLOCKED {label} ({url}) -> ProxyError: {exc}\n"
                        "        On free PythonAnywhere, this host may not be on the outbound allowlist."
                    )
                )
            except requests.exceptions.RequestException as exc:
                all_ok = False
                self.stdout.write(self.style.ERROR(f"FAIL    {label} ({url}) -> {exc}"))

        if cred_path:
            try:
                app = get_firebase_app()
                token_info = app.credential.get_access_token()
                if token_info and token_info.access_token:
                    self.stdout.write(self.style.SUCCESS("OK      OAuth2 access token fetched via service account."))
            except PushSendError as exc:
                all_ok = False
                self.stdout.write(self.style.ERROR(f"FAIL    Firebase config: {exc}"))
            except Exception as exc:
                all_ok = False
                self.stdout.write(self.style.ERROR(f"FAIL    OAuth2 token exchange failed: {exc}"))

        if all_ok:
            self.stdout.write(self.style.SUCCESS("\nPush connectivity check passed."))
        else:
            self.stdout.write(
                self.style.WARNING(
                    "\nOne or more checks failed. Free PythonAnywhere restricts outbound hosts to its allowlist; "
                    "if blocked, push notifications will work fully once hosted on the Azure Ubuntu VM (or paid tier)."
                )
            )
