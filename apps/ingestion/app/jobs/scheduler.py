from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import get_settings
from app.services.qbo_service import qbo_service

scheduler = BackgroundScheduler(timezone="UTC")


def configure_scheduler() -> None:
    settings = get_settings()
    if not settings.scheduler_enabled:
        return

    scheduler.add_job(
        qbo_service.run_pnl_snapshot,
        trigger=CronTrigger(hour=3, minute=15),
        id="daily_pnl_snapshot",
        replace_existing=True,
    )
    scheduler.add_job(
        qbo_service.run_recent_transactions,
        trigger=CronTrigger(hour=3, minute=45),
        kwargs={"lookback_days": settings.txn_lookback_days},
        id="daily_recent_transactions",
        replace_existing=True,
    )


def start_scheduler() -> None:
    if not scheduler.running:
        configure_scheduler()
        scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
