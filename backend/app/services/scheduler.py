import logging
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from ..config import get_settings
from .publisher import process_due_posts, recover_stuck_posts

log = logging.getLogger("scheduler")


def _tick():
    try:
        recover_stuck_posts()
        process_due_posts()
    except Exception:
        log.exception("scheduler tick failed")


def start_scheduler() -> BackgroundScheduler:
    """Polls the database (not an in-memory job list), so schedules survive restarts and crashes."""
    s = get_settings()
    sched = BackgroundScheduler(timezone="UTC")
    sched.add_job(_tick, "interval", seconds=s.scheduler_poll_seconds, id="publish_due_posts",
                  max_instances=1, coalesce=True,
                  next_run_time=datetime.now())  # first run immediately: catches up on posts that became due while down
    sched.start()
    log.info("scheduler started (poll every %ss)", s.scheduler_poll_seconds)
    return sched
