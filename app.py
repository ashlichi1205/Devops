import ipaddress
import os
import socket
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse
from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://uptime:uptime@db:5432/uptimewatch"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)



class Monitor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    url = db.Column(db.String(500), nullable=False, unique=True)
    interval_seconds = db.Column(db.Integer, nullable=False, default=300)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    last_state = db.Column(db.String(16), nullable=False, default="Pending")
    last_code = db.Column(db.Integer)
    last_latency_ms = db.Column(db.Integer)
    last_checked_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class Check(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    monitor_id = db.Column(db.Integer, db.ForeignKey("monitor.id", ondelete="CASCADE"), nullable=False, index=True)
    state = db.Column(db.String(16), nullable=False)
    status_code = db.Column(db.Integer)
    latency_ms = db.Column(db.Integer)
    checked_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)


def safe_target(raw_url):
    parsed = urlparse(raw_url.strip())
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Enter a public HTTPS URL, such as https://example.com")
    if parsed.port not in (None, 443):
        raise ValueError("Only the standard HTTPS port (443) is allowed")
    host = parsed.hostname.rstrip(".").lower()
    if host in ("localhost",) or host.endswith((".localhost", ".local", ".internal", ".test")):
        raise ValueError("Private and local hostnames cannot be monitored")
    try:
        addresses = {entry[4][0] for entry in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except socket.gaierror as exc:
        raise ValueError("The hostname could not be resolved") from exc
    if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
        raise ValueError("The URL must resolve only to public IP addresses")
    return raw_url.strip()


def ensure_schema():
    with app.app_context():
        db.create_all()


@app.get("/")
def dashboard():
    now = datetime.now(timezone.utc)
    since = now - timedelta(hours=24)
    monitors = Monitor.query.order_by(Monitor.id.desc()).all()
    checks = Check.query.filter(Check.checked_at >= since).all()
    totals = {monitor.id: [0, 0] for monitor in monitors}
    for check in checks:
        if check.monitor_id in totals:
            totals[check.monitor_id][1] += 1
            totals[check.monitor_id][0] += check.state == "Up"
    uptime = {key: (round(ok / total * 100, 2) if total else None) for key, (ok, total) in totals.items()}
    return render_template("index.html", monitors=monitors, uptime=uptime,
                           up_count=sum(m.last_state == "Up" for m in monitors),
                           down_count=sum(m.last_state == "Down" for m in monitors), now=now)


@app.post("/monitors")
def add_monitor():
    name = request.form.get("name", "").strip()[:80]
    raw_url = request.form.get("url", "").strip()
    interval = request.form.get("interval", "300")
    try:
        interval = int(interval)
        if interval not in (60, 300, 600, 1800):
            raise ValueError("Choose a listed check interval")
        safe_target(raw_url)
        if not name:
            raise ValueError("Give this monitor a name")
        if Monitor.query.filter_by(url=raw_url).first():
            raise ValueError("That URL is already being monitored")
        if Monitor.query.count() >= 20:
            raise ValueError("This demo supports up to 20 monitors")
        db.session.add(Monitor(name=name, url=raw_url, interval_seconds=interval))
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return render_template("index.html", monitors=Monitor.query.all(), uptime={}, up_count=0,
                               down_count=0, error=str(exc), now=datetime.now(timezone.utc)), 400
    return redirect(url_for("dashboard"))


@app.post("/monitors/<int:monitor_id>/toggle")
def toggle_monitor(monitor_id):
    monitor = db.get_or_404(Monitor, monitor_id)
    monitor.enabled = not monitor.enabled
    db.session.commit()
    return redirect(url_for("dashboard"))


@app.post("/monitors/<int:monitor_id>/delete")
def delete_monitor(monitor_id):
    monitor = db.get_or_404(Monitor, monitor_id)
    Check.query.filter_by(monitor_id=monitor.id).delete()
    db.session.delete(monitor)
    db.session.commit()
    return redirect(url_for("dashboard"))


@app.get("/api/monitors")
def api_monitors():
    rows = Monitor.query.order_by(Monitor.id.asc()).all()
    return jsonify([{"id": m.id, "name": m.name, "url": m.url, "state": m.last_state,
                    "status_code": m.last_code, "latency_ms": m.last_latency_ms,
                    "last_checked_at": m.last_checked_at.isoformat() if m.last_checked_at else None,
                    "enabled": m.enabled} for m in rows])


@app.get("/health")
def health():
    try:
        db.session.execute(db.text("SELECT 1"))
        return jsonify(status="ok", database="ok"), 200
    except Exception:
        db.session.rollback()
        return jsonify(status="error", database="unavailable"), 503


with app.app_context():
    db.create_all()
