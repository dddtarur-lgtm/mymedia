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
def publish_publication(publication_id: str):
    """Idempotent task to publish a scheduled or immediate publication."""
    with transaction.atomic():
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
        with transaction.atomic():
            Publication.objects.filter(id=pub.id).update(
                state=Publication.STATE_PUBLISHED,
                media_id=result["media_id"],
                url=result.get("url", ""),
                updated_at=timezone.now(),
            )
        return "published"
    except InstagramError as exc:
        with transaction.atomic():
            Publication.objects.filter(id=pub.id).update(
                state=Publication.STATE_FAILED,
                error=exc.user_message,
                updated_at=timezone.now(),
            )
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
        qs = model.all_objects.filter(deleted_at__lte=cutoff)
        if model_name == "File":
            for f_obj in qs:
                if f_obj.upload:
                    f_obj.upload.delete(save=False)
        deleted_count, _ = qs.delete()
        purged += deleted_count
    return purged
