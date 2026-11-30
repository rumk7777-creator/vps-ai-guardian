import json
import os
import sys
import time
import urllib.error
import urllib.request

from monitor import collect_health_report

DEFAULT_MODEL = "gemini-3.8-flash"


def build_prompt(report: dict) -> str:
    """构建结构化诊断提示词"""
    report_json = json.dumps(report, indent=2, ensure_ascii=False)
    return (
        "你是一名经验丰富的 Linux 与容器运维工程师。"
        "请根据以下服务器体检 JSON 数据，输出一份清晰、客观、可执行的健康诊断报告：\n"
        "1. 整体状态评级（正常 / 关注 / 告警）及核心结论\n"
        "2. 潜在瓶颈或风险点（结合 CPU、内存、磁盘、Docker 状态分析；若部分指标因缺少 psutil 或非 Linux 环境未采集，请明确说明）\n"
        "3. 下一步排查或优化建议（给出具体命令或动作）\n\n"
        f"体检数据：\n```json\n{report_json}\n```"
    )


def diagnose_with_gemini(
    report: dict,
    api_key: str,
    model: str = DEFAULT_MODEL,
    max_retries: int = 3,
) -> str:
    """调用 Google AI Studio (Gemini API) 生成诊断报告（带超时/限流/过载自动重试）"""
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": build_prompt(report)},
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.3,
        },
    }
    data = json.dumps(payload).encode("utf-8")

    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            err_detail = e.read().decode("utf-8", errors="replace")
            if e.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                wait_sec = 2 * attempt
                print(
                    f"接口临时繁忙 (HTTP {e.code})，{wait_sec} 秒后进行第 {attempt + 1}/{max_retries} 次重试...",
                    file=sys.stderr,
                )
                time.sleep(wait_sec)
                continue
            raise RuntimeError(f"Gemini API 请求失败 (HTTP {e.code}): {err_detail}") from e
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < max_retries:
                wait_sec = 2 * attempt
                print(
                    f"网络超时或波动，{wait_sec} 秒后进行第 {attempt + 1}/{max_retries} 次重试...",
                    file=sys.stderr,
                )
                time.sleep(wait_sec)
                continue
            raise RuntimeError(f"网络连接失败或超时，请检查网络或代理设置: {e}") from e

    candidates = body.get("candidates") or []
    if not candidates:
        raise RuntimeError(f"模型未返回有效结果: {json.dumps(body, ensure_ascii=False)}")

    parts = candidates[0].get("content", {}).get("parts") or []
    texts = [p.get("text", "") for p in parts if isinstance(p, dict) and p.get("text")]
    result = "\n".join(texts).strip()
    if not result:
        raise RuntimeError("返回内容为空")
    return result


def main() -> int:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print(
            "错误：未检测到环境变量 GEMINI_API_KEY。\n"
            '请先在 PowerShell 中执行：$env:GEMINI_API_KEY="你的API_KEY"',
            file=sys.stderr,
        )
        return 1

    model = os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    report = collect_health_report()
    diagnosis = diagnose_with_gemini(report, api_key=api_key, model=model)
    print(diagnosis)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())