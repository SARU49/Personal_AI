"""Daily digest registration reusable by an APScheduler worker."""
import logging
from pathlib import Path

from modes.digest_settings import DigestSettings

LOGGER = logging.getLogger(__name__)


def digest_job(config: dict, root: Path) -> None:
    """Contain a failed run so tomorrow's daily job remains registered."""
    from modes.digest import run_digest
    try:
        run_digest(config, root)
    except Exception:
        LOGGER.exception('Scheduled digest failed')


def register_digest(scheduler, config: dict, root: Path) -> None:
    """Install one daily job; coalesce missed runs and avoid overlapping runs."""
    settings = DigestSettings.load(config, root)
    if not settings.schedule_enabled:
        return
    hour, minute = map(int, settings.schedule_time.split(':'))
    scheduler.add_job(digest_job, 'cron', hour=hour, minute=minute,
                      timezone=settings.timezone, id='morning_digest',
                      args=[config, root], replace_existing=True, max_instances=1,
                      coalesce=True, misfire_grace_time=300)


def run_worker(config: dict, root: Path) -> None:
    """Run until interrupted. Rebuild the daily schedule from config at startup."""
    from apscheduler.schedulers.blocking import BlockingScheduler
    if not DigestSettings.load(config, root).schedule_enabled:
        raise ValueError('Enable digest.schedule_enabled before starting --worker')
    scheduler = BlockingScheduler()
    register_digest(scheduler, config, root)
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        pass
