"""
에이전트가 사용하는 도구(tool) 모음.
- web_search    : 웹 검색 (DuckDuckGo, API 키 불필요)
- fetch_url     : 웹페이지/문서를 읽어 텍스트로 이해
- download_file : 웹에서 파일 다운로드
- read_file / write_file / edit_file / list_dir : 파일 직접 읽기·수정·생성
- run_shell     : 로컬 터미널 명령 실행 (안전 모드 토글)
- analyze_image : 이미지/영상 프레임 인식 (OpenAI Vision)
- extract_file  : 업로드된 모든 종류의 파일에서 텍스트/정보 추출
"""
import os
import re
import json
import base64
import shutil
import subprocess
import urllib.request
import urllib.parse
from html.parser import HTMLParser

WORKSPACE = os.path.join(os.path.expanduser("~"), "Documents", "AI보고서", "workspace")
os.makedirs(WORKSPACE, exist_ok=True)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def _safe_path(path):
    """워크스페이스 밖 경로도 허용하되 절대경로로 정규화."""
    if not os.path.isabs(path):
        path = os.path.join(WORKSPACE, path)
    return os.path.normpath(path)


# ---------------- 웹 검색 ----------------
class _DDGParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results = []
        self._in_a = False
        self._href = None
        self._text = []
        self._capture_snip = False
        self._snip = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class", "")
        if tag == "a" and "result__a" in cls:
            self._in_a = True
            self._href = a.get("href")
            self._text = []
        if tag == "a" and "result__snippet" in cls:
            self._capture_snip = True
            self._snip = []

    def handle_endtag(self, tag):
        if tag == "a" and self._in_a:
            self._in_a = False
            url = self._href or ""
            # DDG redirect 처리
            m = re.search(r"uddg=([^&]+)", url)
            if m:
                url = urllib.parse.unquote(m.group(1))
            self.results.append({"title": "".join(self._text).strip(), "url": url, "snippet": ""})
        if tag == "a" and self._capture_snip:
            self._capture_snip = False
            if self.results:
                self.results[-1]["snippet"] = "".join(self._snip).strip()

    def handle_data(self, data):
        if self._in_a:
            self._text.append(data)
        if self._capture_snip:
            self._snip.append(data)


def web_search(query, max_results=6):
    url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        html = r.read().decode("utf-8", "ignore")
    p = _DDGParser()
    p.feed(html)
    res = [x for x in p.results if x["url"].startswith("http")][:max_results]
    if not res:
        return "검색 결과가 없습니다."
    return "\n\n".join(f"[{i+1}] {x['title']}\n{x['url']}\n{x['snippet']}" for i, x in enumerate(res))


# ---------------- 웹페이지 이해 ----------------
class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            t = data.strip()
            if t:
                self.parts.append(t)


def fetch_url(url, max_chars=8000):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        ctype = r.headers.get("Content-Type", "")
        raw = r.read()
    if "html" in ctype or url.endswith((".html", ".htm")) or not ctype:
        ex = _TextExtractor()
        try:
            ex.feed(raw.decode("utf-8", "ignore"))
        except Exception:
            pass
        text = "\n".join(ex.parts)
    else:
        text = raw.decode("utf-8", "ignore")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text[:max_chars]


# ---------------- 파일 다운로드 ----------------
def download_file(url, filename=None):
    if not filename:
        filename = os.path.basename(urllib.parse.urlparse(url).path) or "download.bin"
    dest = _safe_path(filename)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)
    size = os.path.getsize(dest)
    return f"다운로드 완료: {dest} ({size:,} bytes)"


# ---------------- 파일 조작 ----------------
def read_file_tool(path, max_chars=12000):
    p = _safe_path(path)
    with open(p, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()[:max_chars]


def write_file_tool(path, content):
    p = _safe_path(path)
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)
    return f"저장 완료: {p} ({len(content)} chars)"


def edit_file_tool(path, find, replace):
    p = _safe_path(path)
    with open(p, "r", encoding="utf-8", errors="ignore") as f:
        data = f.read()
    if find not in data:
        return "오류: 찾는 텍스트가 파일에 없습니다."
    data = data.replace(find, replace, 1)
    with open(p, "w", encoding="utf-8") as f:
        f.write(data)
    return f"수정 완료: {p}"


def list_dir_tool(path="."):
    p = _safe_path(path)
    items = []
    for name in sorted(os.listdir(p)):
        full = os.path.join(p, name)
        size = os.path.getsize(full) if os.path.isfile(full) else 0
        items.append(f"{'[DIR] ' if os.path.isdir(full) else ''}{name} ({size:,}B)")
    return "\n".join(items) or "(빈 폴더)"


# ---------------- 터미널 ----------------
DANGEROUS = ["rm -rf /", "mkfs", "format c:", ":(){", "del /f /s /q c:\\", "shutdown", "reboot"]


def run_shell(command, allow_unsafe=False, timeout=60):
    low = command.lower()
    if not allow_unsafe:
        for d in DANGEROUS:
            if d in low:
                return f"차단됨(안전 모드): 위험한 명령으로 판단되어 실행하지 않았습니다 -> {command}\n설정에서 '터미널 무제한 모드'를 켜면 실행할 수 있습니다."
    try:
        proc = subprocess.run(command, shell=True, capture_output=True, text=True,
                              timeout=timeout, cwd=WORKSPACE)
        out = (proc.stdout or "") + (("\n[stderr]\n" + proc.stderr) if proc.stderr else "")
        return out.strip()[:8000] or f"(종료코드 {proc.returncode}, 출력 없음)"
    except subprocess.TimeoutExpired:
        return "오류: 명령 실행 시간 초과"
    except Exception as e:
        return f"오류: {e}"


# ---------------- 이미지/영상 인식 ----------------
def analyze_image(path, question, settings):
    """OpenAI Vision으로 이미지 인식. 영상은 첫 프레임을 추출해 분석."""
    from ai_client import AIClient
    p = _safe_path(path)
    ext = os.path.splitext(p)[1].lower()
    img_path = p
    frames = []
    if ext in (".mp4", ".mov", ".avi", ".mkv", ".webm"):
        frames = _extract_video_frames(p, n=3)
        if not frames:
            return "오류: 영상에서 프레임을 추출하지 못했습니다 (opencv 필요)."
    else:
        frames = [img_path]

    content = [{"type": "text", "text": question}]
    for fp in frames:
        with open(fp, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        mime = "image/jpeg" if fp.lower().endswith((".jpg", ".jpeg")) else "image/png"
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})

    client = AIClient(settings)
    if client.provider != "openai":
        return "이미지/영상 인식은 OpenAI 비전 모델이 필요합니다. 설정에서 OpenAI를 선택하고 키를 입력하세요."
    return client.chat_vision(content)


def _extract_video_frames(path, n=3):
    try:
        import cv2
    except Exception:
        return []
    cap = cv2.VideoCapture(path)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    out = []
    for i in range(n):
        pos = int(total * (i + 1) / (n + 1))
        cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
        ok, frame = cap.read()
        if ok:
            fp = _safe_path(f".frame_{i}.jpg")
            cv2.imwrite(fp, frame)
            out.append(fp)
    cap.release()
    return out


# ---------------- 모든 종류 파일에서 정보 추출 ----------------
def extract_file(path, max_chars=15000):
    """업로드된 거의 모든 파일에서 텍스트/메타데이터를 추출."""
    p = _safe_path(path)
    if not os.path.exists(p):
        return f"오류: 파일이 없습니다: {p}"
    ext = os.path.splitext(p)[1].lower()
    try:
        if ext == ".pdf":
            return _extract_pdf(p, max_chars)
        if ext == ".docx":
            return _extract_docx(p, max_chars)
        if ext in (".xlsx", ".xls"):
            return _extract_xlsx(p, max_chars)
        if ext in (".pptx",):
            return _extract_pptx(p, max_chars)
        if ext in (".csv", ".tsv", ".txt", ".md", ".json", ".py", ".js", ".html",
                   ".css", ".java", ".c", ".cpp", ".xml", ".yml", ".yaml", ".ini",
                   ".log", ".sql", ".sh", ".bat", ".rb", ".go", ".rs", ".ts"):
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()[:max_chars]
        if ext in (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp",
                   ".mp4", ".mov", ".avi", ".mkv", ".webm"):
            return f"[미디어 파일: {os.path.basename(p)}] analyze_image 도구로 내용을 인식할 수 있습니다."
        if ext == ".zip":
            import zipfile
            with zipfile.ZipFile(p) as z:
                names = z.namelist()
            return "ZIP 내용:\n" + "\n".join(names[:200])
        # 알 수 없는 형식 -> 바이너리로 일부 텍스트 추출
        with open(p, "rb") as f:
            raw = f.read(max_chars)
        text = "".join(chr(b) if 32 <= b < 127 or b in (9, 10, 13) else "" for b in raw)
        return f"[바이너리 파일, 추출된 텍스트 일부]\n{text[:max_chars]}"
    except Exception as e:
        return f"추출 오류: {e}"


def _extract_pdf(p, max_chars):
    try:
        import pypdf
        r = pypdf.PdfReader(p)
        out = []
        for pg in r.pages:
            out.append(pg.extract_text() or "")
        return "\n".join(out)[:max_chars]
    except Exception as e:
        return f"PDF 추출 실패: {e}"


def _extract_docx(p, max_chars):
    from docx import Document
    d = Document(p)
    return "\n".join(par.text for par in d.paragraphs)[:max_chars]


def _extract_xlsx(p, max_chars):
    try:
        from openpyxl import load_workbook
        wb = load_workbook(p, read_only=True, data_only=True)
        out = []
        for ws in wb.worksheets:
            out.append(f"[시트: {ws.title}]")
            for row in ws.iter_rows(values_only=True):
                out.append("\t".join("" if c is None else str(c) for c in row))
        return "\n".join(out)[:max_chars]
    except Exception as e:
        return f"엑셀 추출 실패: {e}"


def _extract_pptx(p, max_chars):
    try:
        from pptx import Presentation
        prs = Presentation(p)
        out = []
        for i, slide in enumerate(prs.slides, 1):
            out.append(f"[슬라이드 {i}]")
            for shape in slide.shapes:
                if shape.has_text_frame:
                    out.append(shape.text_frame.text)
        return "\n".join(out)[:max_chars]
    except Exception as e:
        return f"PPTX 추출 실패: {e}"


# ---------------- 도구 레지스트리 (에이전트가 호출) ----------------
def get_tool_specs():
    """OpenAI function-calling 형식의 도구 명세."""
    return [
        {"type": "function", "function": {
            "name": "web_search", "description": "웹을 검색해 최신 정보를 찾는다.",
            "parameters": {"type": "object", "properties": {
                "query": {"type": "string"}}, "required": ["query"]}}},
        {"type": "function", "function": {
            "name": "fetch_url", "description": "웹페이지나 문서 URL의 내용을 읽어 이해한다.",
            "parameters": {"type": "object", "properties": {
                "url": {"type": "string"}}, "required": ["url"]}}},
        {"type": "function", "function": {
            "name": "download_file", "description": "웹에서 파일을 워크스페이스로 다운로드한다.",
            "parameters": {"type": "object", "properties": {
                "url": {"type": "string"}, "filename": {"type": "string"}}, "required": ["url"]}}},
        {"type": "function", "function": {
            "name": "read_file", "description": "파일 내용을 읽는다.",
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string"}}, "required": ["path"]}}},
        {"type": "function", "function": {
            "name": "write_file", "description": "파일을 생성/덮어쓴다.",
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string"}, "content": {"type": "string"}},
                "required": ["path", "content"]}}},
        {"type": "function", "function": {
            "name": "edit_file", "description": "파일에서 특정 텍스트를 찾아 교체한다.",
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string"}, "find": {"type": "string"}, "replace": {"type": "string"}},
                "required": ["path", "find", "replace"]}}},
        {"type": "function", "function": {
            "name": "list_dir", "description": "폴더 내용을 나열한다.",
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string"}}}}},
        {"type": "function", "function": {
            "name": "run_shell", "description": "로컬 터미널 명령을 실행한다.",
            "parameters": {"type": "object", "properties": {
                "command": {"type": "string"}}, "required": ["command"]}}},
        {"type": "function", "function": {
            "name": "extract_file", "description": "업로드된 파일(PDF/Word/Excel/PPT/코드/zip 등)에서 텍스트·정보를 추출한다.",
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string"}}, "required": ["path"]}}},
        {"type": "function", "function": {
            "name": "analyze_image", "description": "이미지나 영상의 내용을 인식·설명한다.",
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string"}, "question": {"type": "string"}},
                "required": ["path", "question"]}}},
    ]


def dispatch_tool(name, args, settings, allow_unsafe=False):
    """도구 이름과 인자를 받아 실행."""
    try:
        if name == "web_search":
            return web_search(args["query"])
        if name == "fetch_url":
            return fetch_url(args["url"])
        if name == "download_file":
            return download_file(args["url"], args.get("filename"))
        if name == "read_file":
            return read_file_tool(args["path"])
        if name == "write_file":
            return write_file_tool(args["path"], args["content"])
        if name == "edit_file":
            return edit_file_tool(args["path"], args["find"], args["replace"])
        if name == "list_dir":
            return list_dir_tool(args.get("path", "."))
        if name == "run_shell":
            return run_shell(args["command"], allow_unsafe=allow_unsafe)
        if name == "extract_file":
            return extract_file(args["path"])
        if name == "analyze_image":
            return analyze_image(args["path"], args["question"], settings)
        return f"알 수 없는 도구: {name}"
    except KeyError as e:
        return f"인자 누락: {e}"
    except Exception as e:
        return f"도구 실행 오류: {e}"