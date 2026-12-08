import os
import subprocess
import time

import psutil
import pymysql
from flask import Flask, jsonify, redirect, render_template, request, url_for

HOST = "0.0.0.0"
PORT = 5001
SERVICES = {
    "mariadb": "mariadb",
    "tailscale": "tailscaled",
    "ufw": "ufw",
}

app = Flask(__name__)


def cpu_temp():
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            return round(int(f.read()) / 1000, 1)
    except (OSError, ValueError):
        return None


def service_active(name):
    try:
        out = subprocess.run(
            ["systemctl", "is-active", name],
            capture_output=True, text=True, timeout=2,
        )
        return out.stdout.strip() == "active"
    except (OSError, subprocess.TimeoutExpired):
        return False


def get_stats():
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    return dict(
        cpu=psutil.cpu_percent(interval=0.3),
        temp=cpu_temp(),
        ram=mem.percent,
        ram_used=round(mem.used / 1024**2),
        ram_total=round(mem.total / 1024**2),
        disk=disk.percent,
        disk_used=round(disk.used / 1024**3, 1),
        disk_total=round(disk.total / 1024**3, 1),
        load=[round(x, 2) for x in psutil.getloadavg()],
        uptime=int(time.time() - psutil.boot_time()),
        services={label: service_active(name) for label, name in SERVICES.items()},
    )


@app.route("/api/stats")
def stats():
    return jsonify(get_stats())


@app.route("/", methods=["GET", "POST"])
@app.route("/hjem", methods=["GET", "POST"])
def hjem():
    if request.method == "GET":
        return render_template("index.html")

    navn = request.form.get("navn", "").strip()
    epost = request.form.get("epost", "").strip()
    telefon = request.form.get("telefon", "").strip()
    melding = request.form.get("melding", "").strip()

    if not navn or not epost or not melding:
        return render_template("index.html", error="Fyll inn navn, e-post og melding."), 400

    if len(navn) > 100 or len(epost) > 254 or len(telefon) > 30 or len(melding) > 4000:
        return render_template("index.html", error="Ett eller flere felt er for lange."), 400

    password = os.getenv("CONTACT_DB_PASSWORD")
    if not password:
        app.logger.error("CONTACT_DB_PASSWORD is missing")
        return render_template("index.html", error="Meldingen kunne ikke lagres."), 503

    try:
        with pymysql.connect(
            host="localhost",
            user="portfolio_app",
            password=password,
            database="portfolio",
            charset="utf8mb4",
        ) as db:
            with db.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO contact_messages (navn, epost, telefon, melding) "
                    "VALUES (%s, %s, %s, %s)",
                    (navn, epost, telefon or None, melding),
                )
            db.commit()
    except pymysql.MySQLError:
        app.logger.exception("Could not save contact message")
        return render_template("index.html", error="Meldingen kunne ikke lagres."), 503

    return redirect(url_for("hjem", sent=1), code=303)


@app.route("/status")
def status():
    return render_template("status.html", **get_stats())


if __name__ == "__main__":
    app.run(host=HOST, port=PORT)
