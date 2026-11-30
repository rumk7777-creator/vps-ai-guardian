import json
import os
import platform
import shutil
import socket
import subprocess
from datetime import datetime, timezone


def get_memory_info() -> dict:
    """获取内存信息（优先使用 psutil，若未安装则回退到系统命令/文件读取）"""
    try:
        import psutil  # type: ignore

        vm = psutil.virtual_memory()
        return {
            "total_mb": round(vm.total / (1024 * 1024), 1),
            "used_mb": round(vm.used / (1024 * 1024), 1),
            "percent": vm.percent,
        }
    except ImportError:
        system = platform.system().lower()
        if system == "linux" and os.path.exists("/proc/meminfo"):
            mem = {}
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.split(":")
                    if len(parts) == 2:
                        key = parts[0].strip()
                        val_kb = int(parts[1].strip().split()[0])
                        mem[key] = val_kb
            total_kb = mem.get("MemTotal", 0)
            avail_kb = mem.get("MemAvailable", mem.get("MemFree", 0))
            used_kb = max(total_kb - avail_kb, 0)
            percent = round((used_kb / total_kb) * 100, 1) if total_kb else 0.0
            return {
                "total_mb": round(total_kb / 1024, 1),
                "used_mb": round(used_kb / 1024, 1),
                "percent": percent,
            }
        return {"note": "未安装 psutil，建议运行 pip install psutil 获取更精确指标"}


def get_cpu_info() -> dict:
    """获取 CPU 核心数与占用率"""
    cpu_count = os.cpu_count() or 1
    try:
        import psutil  # type: ignore

        cpu_percent = psutil.cpu_percent(interval=0.5)
        return {"cores": cpu_count, "percent": cpu_percent}
    except ImportError:
        load_avg = None
        if hasattr(os, "getloadavg"):
            l1, l5, l15 = os.getloadavg()
            load_avg = {"1m": round(l1, 2), "5m": round(l5, 2), "15m": round(l15, 2)}
        return {
            "cores": cpu_count,
            "load_avg": load_avg,
            "note": "安装 psutil 后可采集实时百分比",
        }


def get_disk_info(path: str = "/") -> dict:
    """获取指定路径所在磁盘的容量信息"""
    if platform.system().lower() == "windows" and path == "/":
        path = "D:\\"
    usage = shutil.disk_usage(path)
    total_gb = round(usage.total / (1024**3), 2)
    used_gb = round(usage.used / (1024**3), 2)
    free_gb = round(usage.free / (1024**3), 2)
    percent = round((usage.used / usage.total) * 100, 1) if usage.total else 0.0
    return {
        "path": path,
        "total_gb": total_gb,
        "used_gb": used_gb,
        "free_gb": free_gb,
        "percent": percent,
    }


def check_docker_status() -> dict:
    """检查 Docker 服务是否可用"""
    try:
        result = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            return {"installed": True, "running": True, "version": result.stdout.strip()}
        return {"installed": True, "running": False, "detail": result.stderr.strip()}
    except FileNotFoundError:
        return {"installed": False, "running": False}
    except Exception as e:
        return {"installed": True, "running": False, "error": str(e)}


def collect_health_report() -> dict:
    """汇总服务器体检数据"""
    return {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "hostname": socket.gethostname(),
        "os": {
            "system": platform.system(),
            "release": platform.release(),
            "architecture": platform.machine(),
        },
        "cpu": get_cpu_info(),
        "memory": get_memory_info(),
        "disk": get_disk_info("/"),
        "docker": check_docker_status(),
    }


if __name__ == "__main__":
    report = collect_health_report()
    print(json.dumps(report, indent=2, ensure_ascii=False))