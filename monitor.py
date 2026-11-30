import json
import os
import platform
import shutil
import socket
import subprocess
from typing import Any

try:
    import psutil
except ImportError:
    psutil = None


def get_system_info() -> dict[str, Any]:
    return {
        "hostname": socket.gethostname(),
        "os": platform.system(),
        "os_release": platform.release(),
        "architecture": platform.machine(),
    }


def get_cpu_info() -> dict[str, Any]:
    logical_cores = os.cpu_count()
    info: dict[str, Any] = {
        "logical_cores": logical_cores,
        "usage_percent": None,
        "load_avg": None,
    }
    if psutil is not None:
        info["usage_percent"] = psutil.cpu_percent(interval=0.5)
    if hasattr(os, "getloadavg"):
        try:
            info["load_avg"] = [round(x, 2) for x in os.getloadavg()]
        except OSError:
            info["load_avg"] = None
    if info["usage_percent"] is None and info["load_avg"] is None:
        info["note"] = "未安装 psutil 且当前系统不支持 loadavg，无法获取实时 CPU 占用率"
    return info


def get_memory_info() -> dict[str, Any]:
    if psutil is not None:
        vm = psutil.virtual_memory()
        gb = 1024**3
        return {
            "total_gb": round(vm.total / gb, 2),
            "used_gb": round(vm.used / gb, 2),
            "available_gb": round(vm.available / gb, 2),
            "percent": vm.percent,
        }
    return {
        "total_gb": None,
        "used_gb": None,
        "available_gb": None,
        "percent": None,
        "note": "未安装 psutil，建议运行 pip install psutil 获取内存指标",
    }


def get_disks_info() -> list[dict[str, Any]]:
    gb = 1024**3
    disks: list[dict[str, Any]] = []

    if psutil is not None:
        seen_mounts: set[str] = set()
        for part in psutil.disk_partitions(all=False):
            mount = part.mountpoint
            if mount in seen_mounts:
                continue
            seen_mounts.add(mount)
            try:
                usage = shutil.disk_usage(mount)
            except (PermissionError, OSError):
                continue
            total = usage.total
            used = usage.used
            percent = round((used / total) * 100, 1) if total > 0 else 0.0
            disks.append(
                {
                    "device": part.device,
                    "mountpoint": mount,
                    "fstype": part.fstype,
                    "total_gb": round(total / gb, 2),
                    "used_gb": round(used / gb, 2),
                    "free_gb": round(usage.free / gb, 2),
                    "percent": percent,
                }
            )
        if disks:
            return disks

    target = "C:\\" if platform.system() == "Windows" else "/"
    usage = shutil.disk_usage(target)
    total = usage.total
    used = usage.used
    percent = round((used / total) * 100, 1) if total > 0 else 0.0
    return [
        {
            "device": target,
            "mountpoint": target,
            "fstype": "unknown",
            "total_gb": round(total / gb, 2),
            "used_gb": round(used / gb, 2),
            "free_gb": round(usage.free / gb, 2),
            "percent": percent,
        }
    ]


def check_docker_status() -> dict[str, Any]:
    docker_bin = shutil.which("docker")
    if not docker_bin:
        return {"installed": False, "running": False}
    try:
        res = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return {"installed": True, "running": res.returncode == 0}
    except (subprocess.SubprocessError, OSError):
        return {"installed": True, "running": False}


def collect_health_report() -> dict[str, Any]:
    return {
        "system": get_system_info(),
        "cpu": get_cpu_info(),
        "memory": get_memory_info(),
        "disks": get_disks_info(),
        "docker": check_docker_status(),
    }


if __name__ == "__main__":
    report = collect_health_report()
    print(json.dumps(report, indent=2, ensure_ascii=False))