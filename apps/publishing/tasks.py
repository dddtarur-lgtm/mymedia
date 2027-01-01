from datetime import timedelta
from django.apps import apps
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from config.celery import app as celery_app
from .models import Publication, SocialAccount
from .services import InstagramError, InstagramService


@celery_app.task
def refresh_expiring_instagram_tokens():
    """Daily job to refresh long-lived Instagram tokens expiring within 7 days."""
    threshold = timezone.now() + timedelta(days=7)
    refreshed = 0
    for account in SocialAccount.objects.filter(expires_at__lte=threshold):
        try:
            InstagramService.refresh_token(account)
            refreshed += 1
        except InstagramError:
            pass
    return refreshed


@celery_app.task
@transaction.atomic
def publish_publication(publication_id: str):
    """Idempotent task to publish a scheduled or immediate publication."""
    pub = Publication.objects.select_for_update().filter(id=publication_id).first()
    if not pub:
        return "not_found"
    if pub.state in (Publication.STATE_PUBLISHED, Publication.STATE_PROCESSING):
        return f"skipped_{pub.state}"

    account = SocialAccount.objects.first()
    if not account:
        pub.state = Publication.STATE_FAILED
        pub.error = "Reconnect Instagram"
        pub.save(update_fields=["state", "error", "updated_at"])
        return "no_account"

    pub.state = Publication.STATE_PROCESSING
    pub.error = ""
    pub.save(update_fields=["state", "error", "updated_at"])

    try:
        result = InstagramService.publish_publication(pub, account)
        pub.state = Publication.STATE_PUBLISHED
        pub.media_id = result["media_id"]
        pub.url = result.get("url", "")
        pub.save(update_fields=["state", "media_id", "url", "updated_at"])
        return "published"
    except InstagramError as exc:
        pub.state = Publication.STATE_FAILED
        pub.error = exc.user_message
        pub.save(update_fields=["state", "error", "updated_at"])
        return f"failed:{exc.code}"


@celery_app.task
def check_scheduled_publications():
    """Periodic job to dispatch due scheduled publications."""
    now = timezone.now()
    due = Publication.objects.filter(
        state=Publication.STATE_SCHEDULED,
        scheduled_at__lte=now,
    )
    count = 0
    for pub in due:
        publish_publication.delay(str(pub.id))
        count += 1
    return count


@celery_app.task
def purge_expired_trash():
    """Daily job to permanently purge soft-deleted items older than 30 days."""
    retention_days = settings.VALIDATION_LIMITS.get("TRASH_RETENTION_DAYS", 30)
    cutoff = timezone.now() - timedelta(days=retention_days)
    purged = 0
    for app_label, model_name in [
        ("videos", "Video"),
        ("parts", "Part"),
        ("media", "File"),
        ("media", "Link"),
    ]:
        model = apps.get_model(app_label, model_name)
        deleted_count, _ = model.all_objects.filter(deleted_at__lte=cutoff).delete()
        purged += deleted_count
    return purged
