"""Read-only system tools with explicit unavailable sensor values."""
from datetime import datetime
import psutil


def time_date() -> dict:
    """Return local time, date, and UTC offset."""
    return {"local_datetime": datetime.now().astimezone().isoformat()}


def system_status() -> dict:
    """Read CPU, RAM, and battery without a blocking sampling interval."""
    battery = psutil.sensors_battery()
    ram = psutil.virtual_memory()
    return {"cpu_percent": psutil.cpu_percent(), "ram_percent": ram.percent,
            "battery": None if battery is None else {
                "percent": battery.percent, "plugged_in": battery.power_plugged}}
