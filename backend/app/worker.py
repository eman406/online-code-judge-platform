import logging
import signal
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, or_

from app.db.session import SessionLocal
from app.models import Submission, SubmissionStatus
from app.services.queue_service import queue_client
from app.services.submission_processor import process_submission

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("codejudge.worker")

_running = True


def _handle_stop_signal(_signum, _frame) -> None:
    global _running
    logger.info("Shutdown signal received; finishing current job.")
    _running = False


def recover_stale_running_submissions(db, *, lease_minutes: int = 5) -> int:
    """Re-queue submissions whose worker lease/heartbeat has expired."""
    stale_cutoff = datetime.now(UTC) - timedelta(minutes=lease_minutes)
    recovered = (
        db.query(Submission)
        .filter(
            Submission.status == SubmissionStatus.RUNNING,
            or_(
                Submission.heartbeat_at < stale_cutoff,
                and_(
                    Submission.heartbeat_at.is_(None),
                    Submission.started_at < stale_cutoff,
                ),
                and_(
                    Submission.heartbeat_at.is_(None),
                    Submission.started_at.is_(None),
                    Submission.created_at < stale_cutoff,
                ),
            ),
        )
        .update(
            {
                "status": SubmissionStatus.QUEUED,
                "started_at": None,
                "heartbeat_at": None,
            },
            synchronize_session=False,
        )
    )
    db.commit()
    return recovered


def run_worker_once() -> int:
    """Process one queued submission from Redis or fall back to pending DB rows."""
    with SessionLocal() as db:
        recover_stale_running_submissions(db)

    submission_id = queue_client.dequeue_submission(timeout_seconds=3)
    processed = 0

    with SessionLocal() as db:
        if submission_id is not None:
            process_submission(db, submission_id, notify_user=True)
            return 1

        pending_ids = [
            row[0]
            for row in db.query(Submission.id)
            .filter(Submission.status == SubmissionStatus.QUEUED)
            .order_by(Submission.created_at.asc())
            .limit(5)
            .all()
        ]
        for sub_id in pending_ids:
            process_submission(db, sub_id, notify_user=True)
            processed += 1

    return processed


def main() -> None:
    signal.signal(signal.SIGINT, _handle_stop_signal)
    signal.signal(signal.SIGTERM, _handle_stop_signal)
    logger.info("Code Judge worker started.")

    while _running:
        try:
            count = run_worker_once()
            if count == 0:
                time.sleep(1.0)
        except Exception as exc:
            logger.exception("Worker loop error: %s", type(exc).__name__)
            time.sleep(2.0)

    logger.info("Code Judge worker stopped.")


if __name__ == "__main__":
    main()
