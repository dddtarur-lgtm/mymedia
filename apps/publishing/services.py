import base64
import hashlib
import time
from datetime import timedelta
from urllib.parse import urlencode
from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.utils import timezone

try:
    from cryptography.fernet import Fernet
except ImportError:
    Fernet = None

try:
    import requests
except ImportError:
    requests = None


STATE_SIGNER_SALT = "mymedia-instagram-oauth-state"


def _get_fernet():
    if Fernet is None:
        return None
    raw_key = getattr(settings, "TOKEN_ENCRYPTION_KEY", "") or settings.SECRET_KEY
    digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
    fernet_key = base64.urlsafe_b64encode(digest)
    return Fernet(fernet_key)


def encrypt_token(raw_token: str) -> str:
    fernet = _get_fernet()
    if fernet is not None:
        return fernet.encrypt(raw_token.encode("utf-8")).decode("utf-8")
    signer = TimestampSigner(salt="mymedia-token-fallback")
    return signer.sign(base64.urlsafe_b64encode(raw_token.encode("utf-8")).decode("utf-8"))


def decrypt_token(encrypted_token: str) -> str:
    fernet = _get_fernet()
    if fernet is not None:
        return fernet.decrypt(encrypted_token.encode("utf-8")).decode("utf-8")
    signer = TimestampSigner(salt="mymedia-token-fallback")
    b64 = signer.unsign(encrypted_token)
    return base64.urlsafe_b64decode(b64.encode("utf-8")).decode("utf-8")


class InstagramError(Exception):
    """Structured error mapped to Section 18 user-facing failure states."""

    def __init__(self, code: str, user_message: str):
        super().__init__(user_message)
        self.code = code
        self.user_message = user_message


class InstagramService:
    """Handles Instagram Login OAuth, token refresh, container creation, polling, and publishing."""

    @staticmethod
    def generate_oauth_state() -> str:
        signer = TimestampSigner(salt=STATE_SIGNER_SALT)
        return signer.sign("ig-connect")

    @staticmethod
    def verify_oauth_state(state: str) -> bool:
        signer = TimestampSigner(salt=STATE_SIGNER_SALT)
        try:
            return signer.unsign(state, max_age=600) == "ig-connect"
        except (BadSignature, SignatureExpired):
            return False

    @classmethod
    def build_connect_url(cls) -> tuple[str, str]:
        state = cls.generate_oauth_state()
        params = {
            "client_id": settings.INSTAGRAM_APP_ID,
            "redirect_uri": settings.INSTAGRAM_REDIRECT_URI,
            "response_type": "code",
            "scope": "instagram_business_basic,instagram_business_content_publish,instagram_business_manage_insights",
            "state": state,
        }
        url = f"https://www.instagram.com/oauth/authorize?{urlencode(params)}"
        return url, state

    @staticmethod
    def map_error(error_code: int | str | None, message: str = "", account_type: str = "", pub_type: str = "") -> InstagramError:
        msg_lower = (message or "").lower()
        if error_code == 190 or "expired" in msg_lower or "invalid oauth" in msg_lower:
            return InstagramError("token_expired", "Reconnect Instagram")
        if account_type == "PERSONAL" or "personal account" in msg_lower:
            return InstagramError(
                "personal_account",
                "Switch your Instagram account to a Professional (Creator or Business) account to publish.",
            )
        if pub_type == "story" and account_type and account_type != "BUSINESS":
            return InstagramError(
                "story_non_business",
                "Stories require a Business account. Offer Share to app instead.",
            )
        if error_code in (4, 17, 32, 613) or "limit" in msg_lower or "rate" in msg_lower:
            return InstagramError("limit_reached", "Publishing limit reached. Please try again later.")
        if "timeout" in msg_lower or "timed out" in msg_lower:
            return InstagramError("timeout", "Publishing timed out. Check status before any retry.")
        return InstagramError("media_rejected", f"Media rejected: {message or 'Check allowed format and try again.'}")

    @classmethod
    def exchange_code(cls, code: str) -> dict:
        if requests is None:
            raise InstagramError("config_error", "HTTP client unavailable.")
        resp = requests.post(
            "https://api.instagram.com/oauth/access_token",
            data={
                "client_id": settings.INSTAGRAM_APP_ID,
                "client_secret": settings.INSTAGRAM_APP_SECRET,
                "grant_type": "authorization_code",
                "redirect_uri": settings.INSTAGRAM_REDIRECT_URI,
                "code": code,
            },
            timeout=15,
        )
        data = resp.json()
        if resp.status_code >= 400 or "access_token" not in data:
            raise cls.map_error(data.get("code"), data.get("error_message", "OAuth exchange failed"))

        short_token = data["access_token"]
        ig_user_id = str(data.get("user_id", ""))

        # Exchange for long-lived token
        ll_resp = requests.get(
            f"{settings.INSTAGRAM_GRAPH_API_BASE}/access_token",
            params={
                "grant_type": "ig_exchange_token",
                "client_secret": settings.INSTAGRAM_APP_SECRET,
                "access_token": short_token,
            },
            timeout=15,
        )
        ll_data = ll_resp.json()
        if ll_resp.status_code >= 400 or "access_token" not in ll_data:
            raise cls.map_error(ll_data.get("error", {}).get("code"), str(ll_data))

        expires_in = int(ll_data.get("expires_in", 60 * 24 * 3600))
        return {
            "ig_user_id": ig_user_id,
            "username": data.get("username", f"ig_{ig_user_id}"),
            "access_token": ll_data["access_token"],
            "expires_at": timezone.now() + timedelta(seconds=expires_in),
        }

    @classmethod
    def refresh_token(cls, account) -> None:
        if requests is None:
            return
        raw_token = decrypt_token(account.encrypted_token)
        resp = requests.get(
            f"{settings.INSTAGRAM_GRAPH_API_BASE}/refresh_access_token",
            params={"grant_type": "ig_refresh_token", "access_token": raw_token},
            timeout=15,
        )
        data = resp.json()
        if resp.status_code >= 400 or "access_token" not in data:
            err = data.get("error", {})
            raise cls.map_error(err.get("code"), err.get("message", "Token refresh failed"))
        account.encrypted_token = encrypt_token(data["access_token"])
        account.expires_at = timezone.now() + timedelta(seconds=int(data.get("expires_in", 5184000)))
        account.save(update_fields=["encrypted_token", "expires_at", "updated_at"])

    @classmethod
    def publish_publication(cls, publication, account) -> dict:
        if account.expires_at <= timezone.now():
            raise cls.map_error(190, "Token expired")
        if account.account_type == "PERSONAL":
            raise cls.map_error(None, "Personal account", account_type=account.account_type)
        if publication.type == "story" and account.account_type != "BUSINESS":
            raise cls.map_error(None, "Story on non-business", account_type=account.account_type, pub_type="story")

        if requests is None:
            raise InstagramError("config_error", "HTTP client unavailable.")

        token = decrypt_token(account.encrypted_token)
        media_file = publication.files.filter(deleted_at__isnull=True).first()
        media_url = ""
        if media_file:
            if media_file.external_url:
                media_url = media_file.external_url
            elif media_file.upload:
                try:
                    candidate = media_file.upload.url
                    if isinstance(candidate, str) and candidate.startswith(("http://", "https://")):
                        media_url = candidate
                except Exception:
                    pass
        if not media_url:
            raise InstagramError(
                "missing_media_url",
                "Attached media has no reachable public URL for Instagram.",
            )

        # 1. Create media container
        container_payload = {
            "caption": publication.caption,
            "access_token": token,
        }
        if publication.type == "reel":
            container_payload["media_type"] = "REELS"
            container_payload["video_url"] = media_url
        elif publication.type == "story":
            container_payload["media_type"] = "STORIES"
            container_payload["video_url"] = media_url
        else:
            container_payload["image_url"] = media_url

        c_resp = requests.post(
            f"{settings.INSTAGRAM_GRAPH_API_BASE}/{account.ig_user_id}/media",
            data=container_payload,
            timeout=20,
        )
        c_data = c_resp.json()
        if c_resp.status_code >= 400 or "id" not in c_data:
            err = c_data.get("error", {})
            raise cls.map_error(err.get("code"), err.get("message", "Container creation failed"))

        creation_id = c_data["id"]

        # 2. Poll container status with backoff (max 5 minutes)
        deadline = time.monotonic() + 300
        delay = 2
        while time.monotonic() < deadline:
            s_resp = requests.get(
                f"{settings.INSTAGRAM_GRAPH_API_BASE}/{creation_id}",
                params={"fields": "status_code", "access_token": token},
                timeout=15,
            )
            s_data = s_resp.json()
            status_code = s_data.get("status_code")
            if status_code == "FINISHED":
                break
            if status_code == "ERROR":
                raise cls.map_error(None, "Media container processing failed.")
            time.sleep(min(delay, max(1, deadline - time.monotonic())))
            delay = min(delay * 2, 30)
        else:
            raise cls.map_error(None, "Publishing timed out")

        # 3. Publish container
        p_resp = requests.post(
            f"{settings.INSTAGRAM_GRAPH_API_BASE}/{account.ig_user_id}/media_publish",
            data={"creation_id": creation_id, "access_token": token},
            timeout=20,
        )
        p_data = p_resp.json()
        if p_resp.status_code >= 400 or "id" not in p_data:
            err = p_data.get("error", {})
            raise cls.map_error(err.get("code"), err.get("message", "Publish failed"))

        return {"media_id": p_data["id"], "url": f"https://www.instagram.com/p/{p_data['id']}/"}
