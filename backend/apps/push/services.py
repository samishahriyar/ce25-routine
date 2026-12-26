import logging
import os
from pathlib import Path

from django.conf import settings

from .models import PushDevice

logger = logging.getLogger(__name__)

SECTION_TOPICS = {
    "A": "sec-a",
    "B": "sec-b",
    "C": "sec-c",
}


class PushSendError(Exception):
    def __init__(self, message: str, code: str = "push_failed", http_status: int = 502):
        super().__init__(message)
        self.code = code
        self.http_status = http_status


def topic_for_section(section_code: str) -> str:
    code = section_code.strip().upper()
    if code not in SECTION_TOPICS:
        raise ValueError(f"Unknown section code: {section_code}")
    return SECTION_TOPICS[code]


def build_topic_condition(section_codes: list[str]) -> str:
    """Build a single deduplicated FCM topic condition expression."""
    unique_topics = sorted({topic_for_section(c) for c in section_codes})
    if not unique_topics:
        raise ValueError("At least one target section is required.")
    return " || ".join(f"'{topic}' in topics" for topic in unique_topics)


def _validate_credentials_path(cred_path: str) -> Path:
    path = Path(cred_path).expanduser().resolve()
    if not path.is_file():
        raise PushSendError(
            "Firebase service account file not found. Set FIREBASE_CREDENTIALS_PATH in .env.",
            code="firebase_not_configured",
            http_status=503,
        )
    # Block if accidentally placed inside served folders
    for forbidden in (settings.STATIC_ROOT, settings.MEDIA_ROOT, settings.FRONTEND_DIST_DIR):
        try:
            forbidden_resolved = Path(forbidden).resolve()
        except (OSError, ValueError):
            continue
        if path == forbidden_resolved or forbidden_resolved in path.parents:
            raise PushSendError(
                "Firebase service account file must not be placed inside static, media, or frontend_dist folders.",
                code="insecure_credentials_path",
                http_status=503,
            )
    return path


def get_firebase_app():
    cred_path = settings.FIREBASE_CREDENTIALS_PATH
    if not cred_path:
        raise PushSendError(
            "Push notifications are not configured on the server yet (missing FIREBASE_CREDENTIALS_PATH).",
            code="firebase_not_configured",
            http_status=503,
        )
    resolved = _validate_credentials_path(cred_path)

    import firebase_admin
    from firebase_admin import credentials

    try:
        return firebase_admin.get_app("ce25_routine")
    except ValueError:
        cred = credentials.Certificate(str(resolved))
        options = {"httpTimeout": settings.FCM_REQUEST_TIMEOUT_SECONDS}
        if settings.FIREBASE_PROJECT_ID:
            options["projectId"] = settings.FIREBASE_PROJECT_ID
        return firebase_admin.initialize_app(cred, options=options, name="ce25_routine")


def _deactivate_if_invalid_error(token: str, error_code: str):
    code_upper = (error_code or "").upper()
    if any(marker in code_upper for marker in ("UNREGISTERED", "INVALID", "NOT_FOUND", "REGISTRATION_TOKEN")):
        PushDevice.objects.filter(token=token).update(active=False)


def sync_token_topics(token: str, new_section_code: str, previous_section_code: str | None = None) -> dict:
    """Subscribe token to new section topic and unsubscribe from previous/other section topics."""
    app = get_firebase_app()
    from firebase_admin import messaging

    target_topic = topic_for_section(new_section_code)
    unsubscribed = []
    other_topics = [t for code, t in SECTION_TOPICS.items() if t != target_topic]

    for old_topic in other_topics:
        if previous_section_code and topic_for_section(previous_section_code) != old_topic:
            continue
        try:
            messaging.unsubscribe_from_topic([token], old_topic, app=app)
            unsubscribed.append(old_topic)
        except Exception as exc:
            logger.warning("Failed to unsubscribe token from %s: %s", old_topic, exc)

    resp = messaging.subscribe_to_topic([token], target_topic, app=app)
    if resp.failure_count > 0 and resp.errors:
        err = resp.errors[0]
        _deactivate_if_invalid_error(token, getattr(err, "reason", ""))
        raise PushSendError(
            f"Firebase rejected device registration: {getattr(err, 'reason', 'unknown error')}",
            code="invalid_token",
            http_status=400,
        )
    return {"subscribed": target_topic, "unsubscribed": unsubscribed}


def unsubscribe_token_from_all(token: str):
    """Unsubscribe token from all section topics; never fails hard if Firebase is unconfigured."""
    try:
        app = get_firebase_app()
        from firebase_admin import messaging

        for topic in SECTION_TOPICS.values():
            try:
                messaging.unsubscribe_from_topic([token], topic, app=app)
            except Exception as exc:
                logger.warning("Topic unsubscribe warning (%s): %s", topic, exc)
    except PushSendError:
        pass


def build_notice_https_link(notice_id: int, site_url: str = "") -> str | None:
    """FCM HTTP v1 requires WebpushFCMOptions.link to be an absolute https:// URL."""
    base = (settings.SITE_URL or site_url or "").strip().rstrip("/")
    if base.startswith("https://"):
        return f"{base}/notices/{notice_id}"
    return None


def send_notice_push(notice, site_url: str = "") -> dict:
    """Send a single data-only FCM webpush message using a topic condition (no duplicates)."""
    sections = sorted(s.code for s in notice.target_sections.all())
    if not sections:
        raise PushSendError("Notice has no target sections.", code="no_target_sections", http_status=400)

    condition = build_topic_condition(sections)
    app = get_firebase_app()
    from firebase_admin import messaging

    body_preview = (notice.body or "").strip().replace("\r", " ")
    if len(body_preview) > 160:
        body_preview = body_preview[:157].rstrip() + "..."
    sec_label = ", ".join(sections)

    https_link = build_notice_https_link(notice.id, site_url=site_url)
    webpush_kwargs = {"headers": {"Urgency": "high", "TTL": "86400"}}
    if https_link:
        webpush_kwargs["fcm_options"] = messaging.WebpushFCMOptions(link=https_link)

    # Data payload only so our single SW handles display in background and avoids double notifications
    # in foreground tabs (foreground shows in-app banner + refreshes IndexedDB instead).
    message = messaging.Message(
        condition=condition,
        data={
            "notice_id": str(notice.id),
            "title": notice.title[:120],
            "body": body_preview or f"New notice for Section {sec_label}",
            "url": f"/notices/{notice.id}",
            "sections": sec_label,
            "tag": f"ce25-notice-{notice.id}",
        },
        webpush=messaging.WebpushConfig(**webpush_kwargs),
    )

    try:
        message_id = messaging.send(message, app=app)
    except Exception as exc:
        hint = ""
        if os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY"):
            hint = " Outbound proxy is active — run `python manage.py check_push` to verify allowlist access."
        raise PushSendError(
            f"Firebase send failed: {exc}{hint}",
            code="fcm_send_failed",
            http_status=502,
        )

    return {
        "message_id": message_id,
        "condition": condition,
        "sections": sections,
    }
