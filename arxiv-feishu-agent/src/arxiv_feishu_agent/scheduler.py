from __future__ import annotations

import time

import schedule

from arxiv_feishu_agent.agent import run_daily_push_sync as run_daily_push
from arxiv_feishu_agent.config import get_settings


def _print_scheduler_status() -> None:
    next_run = schedule.next_run()
    if next_run is None:
        print("Scheduler status: no pending jobs registered.")
        return
    print(f"Scheduler status: next run at {next_run}.")


def run_scheduler(run_immediately: bool = False) -> None:
    """Run a lightweight schedule loop for the daily arXiv Feishu push task."""
    settings = get_settings()
    schedule.clear()
    schedule.every().day.at(settings.daily_run_time).do(run_daily_push)
    print(f"Scheduler started. Daily task time: {settings.daily_run_time}.")
    _print_scheduler_status()

    if run_immediately:
        print("Running daily push immediately for startup test...")
        run_daily_push()
        print("Immediate startup run finished.")
        _print_scheduler_status()

    while True:
        pending_count = len(schedule.get_jobs())
        print(f"Scheduler heartbeat: {pending_count} job(s) registered.")
        schedule.run_pending()
        _print_scheduler_status()
        time.sleep(60)


if __name__ == "__main__":
    run_scheduler(run_immediately=True)
