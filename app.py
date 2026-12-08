import subprocess
import time

import psutil
from flask import Flask, jsonify, render_template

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


@app.route("/")
@app.route("/hjem")
def hjem():
    return render_template("index.html")


@app.route("/status")
def status():
    return render_template("status.html", **get_stats())


if __name__ == "__main__":
    app.run(host=HOST, port=PORT)
