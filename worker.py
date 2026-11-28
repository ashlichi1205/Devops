import ipaddress
import socket
import time
from datetime import datetime, timedelta, timezone
import requests
from app import app, db, Monitor, Check, safe_target


def check_monitor(monitor):
    start = time.monotonic()
    status_code = None
    try:
        url = safe_target(monitor.url)
        response = requests.get(url, timeout=(3, 5), allow_redirects=False,
                                headers={"User-Agent": "UptimeWatch/1.0 reliability-check"}, stream=True)
        status_code = response.status_code
        response.close()
        latency = round((time.monotonic() - start) * 1000)
        state = "Up" if 200 <= status_code < 400 else "Down"
    except (requests.RequestException, ValueError, socket.gaierror):
        latency = round((time.monotonic() - start) * 1000)
        state = "Down"
    now = datetime.now(timezone.utc)
    monitor.last_state = state
    monitor.last_code = status_code
    monitor.last_latency_ms = latency
    monitor.last_checked_at = now
    db.session.add(Check(monitor_id=monitor.id, state=state, status_code=status_code,
                         latency_ms=latency, checked_at=now))
    db.session.commit()
    print(f"checked monitor={monitor.id} state={state} code={status_code} latency_ms={latency}", flush=True)


def run():
    with app.app_context():
        while True:
            now = datetime.now(timezone.utc)
            try:
                due = Monitor.query.filter_by(enabled=True).all()
                for monitor in due:
                    if monitor.last_checked_at is None or monitor.last_checked_at <= now - timedelta(seconds=monitor.interval_seconds):
                        check_monitor(monitor)
                # Keep the demo database bounded: discard individual checks older than 30 days.
                Check.query.filter(Check.checked_at < now - timedelta(days=30)).delete()
                db.session.commit()
            except Exception as exc:
                db.session.rollback()
                print(f"worker cycle error: {exc}", flush=True)
            time.sleep(10)


if __name__ == "__main__":
    run()
