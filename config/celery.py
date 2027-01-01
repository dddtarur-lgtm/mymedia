import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

try:
    from celery import Celery
    from celery.schedules import crontab

    app = Celery("mymedia")
    app.config_from_object("django.conf:settings", namespace="CELERY")
    app.autodiscover_tasks()

    app.conf.beat_schedule = {
        "refresh-expiring-instagram-tokens-daily": {
            "task": "apps.publishing.tasks.refresh_expiring_instagram_tokens",
            "schedule": crontab(hour=3, minute=0),
        },
        "check-scheduled-publications-every-minute": {
            "task": "apps.publishing.tasks.check_scheduled_publications",
            "schedule": crontab(minute="*"),
        },
        "purge-expired-trash-daily": {
            "task": "apps.publishing.tasks.purge_expired_trash",
            "schedule": crontab(hour=4, minute=0),
        },
    }
except ImportError:
    class _DummyCeleryApp:
        """Fallback Celery stub when celery is not installed in the environment."""

        def task(self, *args, **kwargs):
            def decorator(func):
                func.delay = func
                func.apply_async = lambda a=None, kw=None, **opts: func(*(a or ()), **(kw or {}))
                return func

            if len(args) == 1 and callable(args[0]) and not kwargs:
                return decorator(args[0])
            return decorator

    app = _DummyCeleryApp()
