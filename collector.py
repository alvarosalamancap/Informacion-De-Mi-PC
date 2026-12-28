"""Recolección de métricas locales del equipo para la CLI y el panel web."""

from __future__ import annotations

import getpass
import os
import platform
import socket
import subprocess
import time
from datetime import datetime, timezone
from typing import Any

import psutil

_BOOT_TIME = psutil.boot_time()
_LAST_NET = psutil.net_io_counters()
_LAST_NET_AT = time.time()
_LAST_DISK_IO = psutil.disk_io_counters()
_LAST_DISK_AT = time.time()
psutil.cpu_percent(interval=None)
psutil.cpu_percent(interval=None, percpu=True)


def bytes_human(value: float | int | None) -> str:
    if value is None:
        return "N/D"
    size = float(value)
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    for unit in units:
        if abs(size) < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(size)} {unit}"
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} PB"


def seconds_human(seconds: float | int | None) -> str:
    if seconds is None:
        return "N/D"
    total = int(max(0, seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)


def _safe(fn, default=None):
    try:
        return fn()
    except (psutil.Error, OSError, PermissionError, AttributeError, NotImplementedError):
        return default


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _family_name(family) -> str:
    mapping = {
        int(socket.AF_INET): "IPv4",
        int(socket.AF_INET6): "IPv6",
    }
    packet = getattr(socket, "AF_PACKET", None)
    if packet is not None:
        mapping[int(packet)] = "MAC"
    link = getattr(psutil, "AF_LINK", None)
    if link is not None:
        mapping[int(link)] = "MAC"
    try:
        return mapping.get(int(family), str(family).replace("AddressFamily.", ""))
    except (TypeError, ValueError):
        return str(family).replace("AddressFamily.", "")


def _cpu_brand() -> str:
    brand = platform.processor() or ""
    if brand and brand.lower() not in {"x86_64", "amd64", "i386", "arm64", "aarch64"}:
        return brand
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="ignore") as handle:
            for line in handle:
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return brand or platform.machine() or "CPU"


def _gpu_info() -> list[dict[str, Any]]:
    try:
        output = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            timeout=2,
            stderr=subprocess.DEVNULL,
            text=True,
        )
    except (FileNotFoundError, subprocess.SubprocessError, OSError):
        return []

    gpus = []
    for line in output.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) < 5:
            continue
        try:
            used = float(parts[2])
            total = float(parts[3])
            gpus.append(
                {
                    "name": parts[0],
                    "utilization": float(parts[1]),
                    "memory_used_mb": used,
                    "memory_total_mb": total,
                    "memory_percent": round((used / total) * 100, 1) if total else 0,
                    "temperature": float(parts[4]),
                }
            )
        except ValueError:
            continue
    return gpus


def system_info() -> dict[str, Any]:
    uname = platform.uname()
    freq = _safe(psutil.cpu_freq)
    users = []
    for user in _safe(psutil.users, []) or []:
        users.append(
            {
                "name": user.name,
                "terminal": user.terminal or "—",
                "host": user.host or "local",
                "started": datetime.fromtimestamp(user.started).isoformat(timespec="seconds"),
            }
        )

    return {
        "hostname": socket.gethostname(),
        "fqdn": _safe(socket.getfqdn, socket.gethostname()),
        "user": _safe(getpass.getuser, os.environ.get("USER", "N/D")),
        "os": uname.system,
        "os_release": uname.release,
        "os_version": uname.version,
        "architecture": uname.machine,
        "processor": _cpu_brand(),
        "python": platform.python_version(),
        "boot_time": datetime.fromtimestamp(_BOOT_TIME).isoformat(timespec="seconds"),
        "uptime_seconds": int(time.time() - _BOOT_TIME),
        "uptime": seconds_human(time.time() - _BOOT_TIME),
        "cpu_physical": psutil.cpu_count(logical=False) or 0,
        "cpu_logical": psutil.cpu_count(logical=True) or 0,
        "cpu_freq_mhz": round(freq.current, 1) if freq else None,
        "cpu_freq_max_mhz": round(freq.max, 1) if freq and freq.max else None,
        "users": users,
        "collected_at": _now_iso(),
    }


def cpu_info() -> dict[str, Any]:
    per_cpu = psutil.cpu_percent(interval=None, percpu=True)
    total = psutil.cpu_percent(interval=None)
    freq = _safe(psutil.cpu_freq)
    load = _safe(os.getloadavg)
    stats = _safe(psutil.cpu_stats)
    times = _safe(lambda: psutil.cpu_times_percent(interval=None))
    return {
        "percent": round(total, 1),
        "per_cpu": [round(value, 1) for value in per_cpu],
        "physical": psutil.cpu_count(logical=False) or 0,
        "logical": psutil.cpu_count(logical=True) or 0,
        "freq_mhz": round(freq.current, 1) if freq else None,
        "freq_min_mhz": round(freq.min, 1) if freq and freq.min else None,
        "freq_max_mhz": round(freq.max, 1) if freq and freq.max else None,
        "load_avg": [round(value, 2) for value in load] if load else None,
        "ctx_switches": getattr(stats, "ctx_switches", None),
        "interrupts": getattr(stats, "interrupts", None),
        "times": {
            "user": round(getattr(times, "user", 0), 1),
            "system": round(getattr(times, "system", 0), 1),
            "idle": round(getattr(times, "idle", 0), 1),
            "iowait": round(getattr(times, "iowait", 0), 1),
        }
        if times
        else None,
    }


def memory_info() -> dict[str, Any]:
    virtual = psutil.virtual_memory()
    swap = psutil.swap_memory()
    return {
        "total": virtual.total,
        "available": virtual.available,
        "used": virtual.used,
        "free": virtual.free,
        "percent": virtual.percent,
        "cached": getattr(virtual, "cached", 0),
        "buffers": getattr(virtual, "buffers", 0),
        "swap_total": swap.total,
        "swap_used": swap.used,
        "swap_free": swap.free,
        "swap_percent": swap.percent,
        "total_h": bytes_human(virtual.total),
        "used_h": bytes_human(virtual.used),
        "available_h": bytes_human(virtual.available),
        "swap_used_h": bytes_human(swap.used),
        "swap_total_h": bytes_human(swap.total),
    }


def disk_info() -> dict[str, Any]:
    global _LAST_DISK_IO, _LAST_DISK_AT

    partitions = []
    for part in psutil.disk_partitions(all=False):
        usage = _safe(lambda p=part: psutil.disk_usage(p.mountpoint))
        if not usage:
            continue
        partitions.append(
            {
                "device": part.device,
                "mountpoint": part.mountpoint,
                "fstype": part.fstype,
                "opts": part.opts,
                "total": usage.total,
                "used": usage.used,
                "free": usage.free,
                "percent": usage.percent,
                "total_h": bytes_human(usage.total),
                "used_h": bytes_human(usage.used),
                "free_h": bytes_human(usage.free),
            }
        )

    now = time.time()
    current = _safe(psutil.disk_io_counters)
    read_bps = write_bps = 0.0
    if current and _LAST_DISK_IO:
        elapsed = max(now - _LAST_DISK_AT, 0.001)
        read_bps = max(0.0, (current.read_bytes - _LAST_DISK_IO.read_bytes) / elapsed)
        write_bps = max(0.0, (current.write_bytes - _LAST_DISK_IO.write_bytes) / elapsed)
    _LAST_DISK_IO = current
    _LAST_DISK_AT = now

    root = next((item for item in partitions if item["mountpoint"] == "/"), partitions[0] if partitions else None)
    return {
        "partitions": partitions,
        "root_percent": root["percent"] if root else 0,
        "io": {
            "read_bytes": getattr(current, "read_bytes", 0) if current else 0,
            "write_bytes": getattr(current, "write_bytes", 0) if current else 0,
            "read_count": getattr(current, "read_count", 0) if current else 0,
            "write_count": getattr(current, "write_count", 0) if current else 0,
            "read_bps": round(read_bps, 1),
            "write_bps": round(write_bps, 1),
            "read_bps_h": f"{bytes_human(read_bps)}/s",
            "write_bps_h": f"{bytes_human(write_bps)}/s",
        },
    }


def network_info() -> dict[str, Any]:
    global _LAST_NET, _LAST_NET_AT

    interfaces = []
    stats = _safe(psutil.net_if_stats, {}) or {}
    addrs = _safe(psutil.net_if_addrs, {}) or {}
    io_per_nic = _safe(lambda: psutil.net_io_counters(pernic=True), {}) or {}

    for name, addresses in addrs.items():
        nic_stats = stats.get(name)
        nic_io = io_per_nic.get(name)
        parsed = []
        for address in addresses:
            family = _family_name(address.family)
            parsed.append(
                {
                    "family": family,
                    "address": address.address,
                    "netmask": address.netmask,
                    "broadcast": address.broadcast,
                }
            )
        interfaces.append(
            {
                "name": name,
                "is_up": bool(getattr(nic_stats, "isup", False)),
                "speed_mbps": getattr(nic_stats, "speed", 0) or 0,
                "mtu": getattr(nic_stats, "mtu", 0) or 0,
                "addresses": parsed,
                "bytes_sent": getattr(nic_io, "bytes_sent", 0) if nic_io else 0,
                "bytes_recv": getattr(nic_io, "bytes_recv", 0) if nic_io else 0,
                "bytes_sent_h": bytes_human(getattr(nic_io, "bytes_sent", 0) if nic_io else 0),
                "bytes_recv_h": bytes_human(getattr(nic_io, "bytes_recv", 0) if nic_io else 0),
            }
        )

    now = time.time()
    current = _safe(psutil.net_io_counters)
    sent_bps = recv_bps = 0.0
    if current and _LAST_NET:
        elapsed = max(now - _LAST_NET_AT, 0.001)
        sent_bps = max(0.0, (current.bytes_sent - _LAST_NET.bytes_sent) / elapsed)
        recv_bps = max(0.0, (current.bytes_recv - _LAST_NET.bytes_recv) / elapsed)
    _LAST_NET = current
    _LAST_NET_AT = now

    return {
        "interfaces": interfaces,
        "io": {
            "bytes_sent": getattr(current, "bytes_sent", 0) if current else 0,
            "bytes_recv": getattr(current, "bytes_recv", 0) if current else 0,
            "packets_sent": getattr(current, "packets_sent", 0) if current else 0,
            "packets_recv": getattr(current, "packets_recv", 0) if current else 0,
            "errin": getattr(current, "errin", 0) if current else 0,
            "errout": getattr(current, "errout", 0) if current else 0,
            "dropin": getattr(current, "dropin", 0) if current else 0,
            "dropout": getattr(current, "dropout", 0) if current else 0,
            "sent_bps": round(sent_bps, 1),
            "recv_bps": round(recv_bps, 1),
            "sent_bps_h": f"{bytes_human(sent_bps)}/s",
            "recv_bps_h": f"{bytes_human(recv_bps)}/s",
            "bytes_sent_h": bytes_human(getattr(current, "bytes_sent", 0) if current else 0),
            "bytes_recv_h": bytes_human(getattr(current, "bytes_recv", 0) if current else 0),
        },
    }


def _process_name(pid: int | None) -> str:
    if not pid:
        return "—"
    try:
        return psutil.Process(pid).name()
    except (psutil.Error, OSError):
        return "—"


def connections_info(query: str = "", limit: int = 250) -> dict[str, Any]:
    query = (query or "").strip().lower()
    limit = max(1, min(int(limit or 250), 500))
    rows = []
    try:
        connections = psutil.net_connections(kind="inet")
    except (psutil.Error, PermissionError, OSError):
        connections = []

    counts: dict[str, int] = {}
    for conn in connections:
        status = conn.status or "NONE"
        counts[status] = counts.get(status, 0) + 1
        local = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else "—"
        remote = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else "—"
        proto = "TCP" if conn.type == socket.SOCK_STREAM else "UDP"
        process = _process_name(conn.pid)
        row = {
            "fd": conn.fd,
            "family": "IPv6" if conn.family == socket.AF_INET6 else "IPv4",
            "protocol": proto,
            "local": local,
            "remote": remote,
            "status": status,
            "pid": conn.pid,
            "process": process,
        }
        haystack = " ".join(str(value) for value in row.values()).lower()
        if query and query not in haystack:
            continue
        rows.append(row)

    rows.sort(key=lambda item: (item["status"] != "ESTABLISHED", item["protocol"], item["local"]))
    return {
        "total": len(connections),
        "shown": min(len(rows), limit),
        "counts": counts,
        "items": rows[:limit],
    }


def processes_info(query: str = "", sort: str = "cpu", limit: int = 80) -> dict[str, Any]:
    query = (query or "").strip().lower()
    sort = sort if sort in {"cpu", "memory", "pid", "name"} else "cpu"
    limit = max(1, min(int(limit or 80), 200))

    items = []
    for proc in psutil.process_iter(["pid", "name", "username", "status", "cpu_percent", "memory_percent", "memory_info", "create_time", "cmdline"]):
        try:
            info = proc.info
            name = info.get("name") or "—"
            cmdline = " ".join(info.get("cmdline") or [])[:180]
            row = {
                "pid": info.get("pid"),
                "name": name,
                "username": info.get("username") or "—",
                "status": info.get("status") or "—",
                "cpu": round(info.get("cpu_percent") or 0.0, 1),
                "memory": round(info.get("memory_percent") or 0.0, 1),
                "rss": getattr(info.get("memory_info"), "rss", 0) or 0,
                "rss_h": bytes_human(getattr(info.get("memory_info"), "rss", 0) or 0),
                "started": datetime.fromtimestamp(info["create_time"]).isoformat(timespec="seconds")
                if info.get("create_time")
                else "—",
                "cmdline": cmdline or name,
            }
        except (psutil.Error, OSError, TypeError, ValueError):
            continue
        haystack = f"{row['pid']} {row['name']} {row['username']} {row['cmdline']}".lower()
        if query and query not in haystack:
            continue
        items.append(row)

    reverse = sort in {"cpu", "memory"}
    key_map = {"cpu": "cpu", "memory": "memory", "pid": "pid", "name": "name"}
    items.sort(key=lambda item: item[key_map[sort]] or 0, reverse=reverse)
    return {
        "total": len(psutil.pids()),
        "shown": min(len(items), limit),
        "items": items[:limit],
    }


def sensors_info() -> dict[str, Any]:
    temps = []
    raw_temps = _safe(psutil.sensors_temperatures, {}) or {}
    for chip, entries in raw_temps.items():
        for entry in entries:
            temps.append(
                {
                    "chip": chip,
                    "label": entry.label or chip,
                    "current": entry.current,
                    "high": entry.high,
                    "critical": entry.critical,
                }
            )

    fans = []
    raw_fans = _safe(psutil.sensors_fans, {}) or {}
    for chip, entries in raw_fans.items():
        for entry in entries:
            fans.append({"chip": chip, "label": entry.label or chip, "rpm": entry.current})

    battery = None
    raw_battery = _safe(psutil.sensors_battery)
    if raw_battery:
        battery = {
            "percent": round(raw_battery.percent, 1),
            "plugged": bool(raw_battery.power_plugged),
            "secs_left": raw_battery.secsleft if raw_battery.secsleft not in {psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN} else None,
            "secs_left_h": seconds_human(raw_battery.secsleft)
            if raw_battery.secsleft not in {psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN, None}
            else ("Ilimitado" if raw_battery.power_plugged else "N/D"),
        }

    return {
        "temperatures": temps,
        "fans": fans,
        "battery": battery,
        "gpus": _gpu_info(),
    }


def health_score(cpu: dict[str, Any], memory: dict[str, Any], disks: dict[str, Any], sensors: dict[str, Any]) -> dict[str, Any]:
    score = 100
    alerts = []

    if cpu["percent"] >= 90:
        score -= 25
        alerts.append({"level": "critical", "text": f"CPU al {cpu['percent']}%"})
    elif cpu["percent"] >= 75:
        score -= 12
        alerts.append({"level": "warning", "text": f"CPU elevada: {cpu['percent']}%"})

    if memory["percent"] >= 90:
        score -= 25
        alerts.append({"level": "critical", "text": f"Memoria al {memory['percent']}%"})
    elif memory["percent"] >= 80:
        score -= 12
        alerts.append({"level": "warning", "text": f"Memoria elevada: {memory['percent']}%"})

    if memory.get("swap_percent", 0) >= 50:
        score -= 10
        alerts.append({"level": "warning", "text": f"Swap en uso: {memory['swap_percent']}%"})

    for part in disks.get("partitions", []):
        if part["percent"] >= 95:
            score -= 20
            alerts.append({"level": "critical", "text": f"Disco {part['mountpoint']} al {part['percent']}%"})
        elif part["percent"] >= 85:
            score -= 8
            alerts.append({"level": "warning", "text": f"Disco {part['mountpoint']} al {part['percent']}%"})

    for temp in sensors.get("temperatures", []):
        current = temp.get("current") or 0
        critical = temp.get("critical") or 95
        if current >= critical:
            score -= 20
            alerts.append({"level": "critical", "text": f"{temp['label']} a {current:.0f}°C"})
        elif current >= (temp.get("high") or 80):
            score -= 8
            alerts.append({"level": "warning", "text": f"{temp['label']} a {current:.0f}°C"})

    battery = sensors.get("battery")
    if battery and not battery["plugged"] and battery["percent"] <= 15:
        score -= 15
        alerts.append({"level": "critical", "text": f"Batería al {battery['percent']}%"})

    score = max(0, min(100, score))
    if score >= 85:
        status = "Óptimo"
    elif score >= 65:
        status = "Estable"
    elif score >= 40:
        status = "Atención"
    else:
        status = "Crítico"
    return {"score": score, "status": status, "alerts": alerts}


def live_metrics() -> dict[str, Any]:
    cpu = cpu_info()
    memory = memory_info()
    disks = disk_info()
    network = network_info()
    sensors = sensors_info()
    health = health_score(cpu, memory, disks, sensors)
    return {
        "collected_at": _now_iso(),
        "cpu": cpu,
        "memory": memory,
        "disks": disks,
        "network": network,
        "sensors": sensors,
        "health": health,
        "uptime_seconds": int(time.time() - _BOOT_TIME),
        "uptime": seconds_human(time.time() - _BOOT_TIME),
    }


def full_snapshot() -> dict[str, Any]:
    live = live_metrics()
    return {
        "system": system_info(),
        "live": live,
        "connections": connections_info(limit=120),
        "processes": processes_info(limit=40),
    }


def export_report() -> dict[str, Any]:
    snapshot = full_snapshot()
    snapshot["exported_at"] = _now_iso()
    snapshot["product"] = "NEXUS PC Monitor"
    return snapshot
