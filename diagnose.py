import json, os, sys, time, urllib.error, urllib.request
from pathlib import Path
from monitor import collect_health_report

DEFAULT_MODEL = "gemini-2.5-flash"

def load_dotenv(env_path: str = ".env") -> None:
    p = Path(env_path)
    if not p.exists():
        return
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = [x.strip() for x in line.split("=", 1)]
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ("\x27", "\x22"):
            v = v[1:-1]
        if k and os.environ.get(k) is None:
            os.environ[k] = v

def send_tg(text: str, token: str, chat_id: str) -> None:
    if not token or not chat_id or not text:
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    chunks = [text[i:i+3800] for i in range(0, len(text), 3800)]
    for idx, ch in enumerate(chunks, 1):
        msg = ch if len(chunks) == 1 else f"[{idx}/{len(chunks)}]\n{ch}"
        req = urllib.request.Request(url, data=json.dumps({"chat_id": chat_id, "text": msg}).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                resp.read()
        except Exception as e:
            print(f"TG 推送失败: {e}", file=sys.stderr)

def main() -> int:
    load_dotenv(".env")
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        print("缺少 GEMINI_API_KEY", file=sys.stderr)
        return 1
    model = os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    report = collect_health_report()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    prompt = "你是Linux运维工程师，请根据以下JSON给出状态评级、风险点与排查建议：\n" + json.dumps(report, ensure_ascii=False, indent=2)
    body = None
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(url, data=json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.3}}).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=90) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(2 * attempt)
                continue
            err_msg = e.read().decode(errors="replace")
            raise RuntimeError(f"Gemini API 请求失败 {e.code}: {err_msg}")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < 3:
                time.sleep(2 * attempt)
                continue
            raise RuntimeError(f"Gemini 网络请求失败: {e}")
    parts = (body.get("candidates") or [{}])[0].get("content", {}).get("parts") or []
    out = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict) and p.get("text")).strip()
    if not out:
        out = "未获取到有效诊断内容"
    print(out)
    send_tg(out, os.environ.get("TG_BOT_TOKEN", "").strip(), os.environ.get("TG_CHAT_ID", "").strip())
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
