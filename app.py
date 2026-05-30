"""
보고서 자동완성 + 자율 에이전트(ResearchGPT) 로컬 AI 앱.
Flask 로컬 서버 + 브라우저 UI. PyInstaller로 단일 exe 패키징 가능.

기능:
- 주제만 입력 -> 8섹션 과제연구 보고서 자동완성 (Word/PDF)
- ChatGPT Pro급 자율 에이전트 채팅 (웹검색/파일조작/터미널/이미지·영상 인식/파일 다운로드)
- 모든 종류 파일 업로드 (용량 제한 없음)
- OpenAI API 키 또는 로컬 Ollama 선택
"""
import os
import sys
import json
import time
import threading
import webbrowser

from flask import Flask, request, jsonify, send_file, Response, send_from_directory

from ai_client import AIClient, AIError
from report_generator import generate_report
from exporter import export_docx, export_pdf
from agent import run_agent
import tools as T


def resource_path(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def config_dir():
    base = os.path.join(os.path.expanduser("~"), ".report_ai_app")
    os.makedirs(base, exist_ok=True)
    return base


SETTINGS_PATH = os.path.join(config_dir(), "settings.json")
OUTPUT_DIR = os.path.join(os.path.expanduser("~"), "Documents", "AI보고서")
UPLOAD_DIR = os.path.join(T.WORKSPACE, "uploads")
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

DEFAULT_SETTINGS = {
    "provider": "ollama",
    "openai_key": "",
    "openai_model": "gpt-4o-mini",
    "ollama_url": "http://localhost:11434",
    "ollama_model": "llama3.1",
    "agent_mode": True,
    "allow_unsafe_shell": False,
}


def load_settings():
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                return {**DEFAULT_SETTINGS, **json.load(f)}
        except Exception:
            pass
    return dict(DEFAULT_SETTINGS)


def save_settings(s):
    merged = {**load_settings(), **s}
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)
    return merged


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = None  # 업로드 용량 제한 없음
LAST_REPORT = {"data": None}


@app.route("/")
def index():
    with open(resource_path(os.path.join("templates", "index.html")), "r", encoding="utf-8") as f:
        return Response(f.read(), mimetype="text/html")


@app.route("/api/settings", methods=["GET", "POST"])
def api_settings():
    if request.method == "POST":
        merged = save_settings(request.get_json(force=True))
        safe = dict(merged)
        if safe.get("openai_key"):
            safe["openai_key"] = "****" + safe["openai_key"][-4:]
        return jsonify({"ok": True, "settings": safe})
    s = load_settings()
    if s.get("openai_key"):
        s = dict(s); s["openai_key"] = "****" + s["openai_key"][-4:]
    return jsonify(s)


@app.route("/api/health")
def api_health():
    ok, info = AIClient(load_settings()).health()
    return jsonify({"ok": ok, "info": info})


@app.route("/api/chat", methods=["POST"])
def api_chat():
    body = request.get_json(force=True)
    messages = body.get("messages", [])
    settings = load_settings()
    use_agent = body.get("agent", settings.get("agent_mode", True))
    logs = []
    try:
        if use_agent:
            reply, steps = run_agent(messages, settings,
                                     allow_unsafe=settings.get("allow_unsafe_shell", False),
                                     progress=lambda m: logs.append(m))
            return jsonify({"ok": True, "reply": reply, "logs": logs, "steps": steps})
        else:
            reply = AIClient(settings).chat(messages, temperature=0.7)
            return jsonify({"ok": True, "reply": reply, "logs": []})
    except AIError as e:
        return jsonify({"ok": False, "error": str(e), "logs": logs})
    except Exception as e:
        return jsonify({"ok": False, "error": "오류: %s" % e, "logs": logs})


@app.route("/api/upload", methods=["POST"])
def api_upload():
    """모든 종류의 파일 업로드 (용량 제한 없음). 텍스트 미리보기 반환."""
    saved = []
    for f in request.files.getlist("files"):
        if not f.filename:
            continue
        dest = os.path.join(UPLOAD_DIR, os.path.basename(f.filename))
        f.save(dest)
        preview = T.extract_file(dest, max_chars=2000)
        saved.append({
            "name": os.path.basename(dest),
            "path": dest,
            "size": os.path.getsize(dest),
            "preview": preview,
        })
    return jsonify({"ok": True, "files": saved})


@app.route("/api/generate", methods=["POST"])
def api_generate():
    body = request.get_json(force=True)
    topic = (body.get("topic") or "").strip()
    extra = (body.get("extra") or "").strip()
    if not topic:
        return jsonify({"ok": False, "error": "주제를 입력하세요."})
    logs = []
    try:
        report = generate_report(topic, load_settings(), extra=extra,
                                 progress=lambda m: logs.append(m))
        LAST_REPORT["data"] = report
        return jsonify({"ok": True, "report": report, "logs": logs})
    except AIError as e:
        return jsonify({"ok": False, "error": str(e), "logs": logs})
    except Exception as e:
        return jsonify({"ok": False, "error": "오류: %s" % e, "logs": logs})


@app.route("/api/export", methods=["POST"])
def api_export():
    body = request.get_json(force=True)
    fmt = body.get("format", "docx")
    report = body.get("report") or LAST_REPORT["data"]
    if not report:
        return jsonify({"ok": False, "error": "내보낼 보고서가 없습니다."})
    title = (report.get("title") or "보고서").strip()
    safe = "".join(c for c in title if c not in '\\/:*?"<>|')[:40]
    ts = time.strftime("%Y%m%d_%H%M%S")
    try:
        if fmt == "pdf":
            path = os.path.join(OUTPUT_DIR, "%s_%s.pdf" % (safe, ts))
            export_pdf(report, path)
        else:
            path = os.path.join(OUTPUT_DIR, "%s_%s.docx" % (safe, ts))
            export_docx(report, path)
        return send_file(path, as_attachment=True, download_name=os.path.basename(path))
    except Exception as e:
        return jsonify({"ok": False, "error": "내보내기 오류: %s" % e})


@app.route("/api/workspace")
def api_workspace():
    """워크스페이스 파일 목록."""
    files = []
    for root, _, names in os.walk(T.WORKSPACE):
        for n in names:
            full = os.path.join(root, n)
            rel = os.path.relpath(full, T.WORKSPACE)
            files.append({"name": rel, "size": os.path.getsize(full)})
    return jsonify({"ok": True, "files": files, "dir": T.WORKSPACE})


@app.route("/api/download")
def api_download():
    rel = request.args.get("path", "")
    full = os.path.normpath(os.path.join(T.WORKSPACE, rel))
    if not full.startswith(os.path.normpath(T.WORKSPACE)) or not os.path.isfile(full):
        return jsonify({"ok": False, "error": "파일 없음"}), 404
    return send_file(full, as_attachment=True, download_name=os.path.basename(full))


def open_browser(port):
    time.sleep(1.2)
    webbrowser.open("http://127.0.0.1:%d" % port)


def main():
    port = int(os.environ.get("PORT", "8765"))
    if "--no-browser" not in sys.argv:
        threading.Thread(target=open_browser, args=(port,), daemon=True).start()
    print("\n  보고서 AI 앱 실행 중 -> http://127.0.0.1:%d\n" % port)
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
