import os
from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from rest_framework.exceptions import ValidationError


SIGNER_SALT = "mymedia-signed-file-link"


def get_kind_limits(kind: str):
    limits = settings.VALIDATION_LIMITS
    mapping = {
        "image": (limits["IMAGE_EXTENSIONS"], limits["IMAGE_MAX_BYTES"]),
        "video": (limits["VIDEO_EXTENSIONS"], limits["VIDEO_MAX_BYTES"]),
        "audio": (limits["AUDIO_EXTENSIONS"], limits["AUDIO_MAX_BYTES"]),
    }
    return mapping.get(kind)


def detect_magic_mime(header: bytes) -> str | None:
    if len(header) >= 3 and header[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(header) >= 8 and header[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "image/webp"
    if len(header) >= 12 and header[4:8] == b"ftyp":
        return "video/mp4"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return "audio/wav"
    if len(header) >= 3 and (header[:3] == b"ID3" or header[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")):
        return "audio/mpeg"
    return None


def validate_file_metadata(kind: str, filename: str, size: int, header: bytes | None = None):
    spec = get_kind_limits(kind)
    if not spec:
        raise ValidationError({"kind": f"Unsupported file kind '{kind}'."})

    allowed_exts, max_bytes = spec
    ext = os.path.splitext(filename)[1].lstrip(".").lower()
    if ext not in allowed_exts:
        raise ValidationError(
            {"original_name": f"File extension '.{ext}' is not allowed for {kind}. Allowed: {', '.join(allowed_exts)}."}
        )

    if size <= 0:
        raise ValidationError({"size": "File size must be greater than 0."})
    if size > max_bytes:
        raise ValidationError({"size": f"File size exceeds max allowed {max_bytes} bytes for {kind}."})

    if header is not None:
        if len(header) < 4:
            raise ValidationError({"file": "File is too small or invalid."})
        detected = detect_magic_mime(header)
        if detected is None:
            raise ValidationError({"file": f"File content does not match a valid {kind} signature."})
        if kind == "image" and not detected.startswith("image/"):
            raise ValidationError({"file": "File content is not a valid image."})
        if kind == "video" and not detected.startswith("video/"):
            raise ValidationError({"file": "File content is not a valid video."})
        if kind == "audio" and not (detected.startswith("audio/") or detected == "video/mp4"):
            raise ValidationError({"file": "File content is not a valid audio file."})
        return detected
    return None


def generate_signed_file_token(file_id: str) -> str:
    signer = TimestampSigner(salt=SIGNER_SALT)
    return signer.sign(str(file_id))


def verify_signed_file_token(token: str, file_id: str) -> bool:
    signer = TimestampSigner(salt=SIGNER_SALT)
    max_age = settings.VALIDATION_LIMITS.get("SIGNED_LINK_EXPIRY_SECONDS", 3600)
    try:
        unsigned = signer.unsign(token, max_age=max_age)
        return unsigned == str(file_id)
    except (BadSignature, SignatureExpired):
        return False
