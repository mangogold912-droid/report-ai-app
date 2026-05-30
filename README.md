# 보고서 AI · Agent — 자율 리서치 AI 데스크톱 앱

주제만 입력하면 **2026 융합과학교육원 과제연구 양식(8개 섹션)**으로 보고서를 자동 작성하고,
**ChatGPT Pro급 자율 에이전트**가 스스로 생각·검색·파일조작·터미널·이미지인식을 수행하는
로컬 Windows 앱입니다. 콘솔창 없이 실행되고, 결과물은 바로 다운로드됩니다.

---

## ✨ 기능 한눈에

### 1) 보고서 자동완성
- 주제 1줄 → 8개 섹션(개요·팀·동기·이론·방법·결과·결론·참고문헌) 완성
- **Word(.docx) + PDF** 다운로드 (한글 폰트 내장)

### 2) 자율 에이전트 채팅 (ResearchGPT)
스스로 계획하고 도구를 골라 쓰는 multi-step 에이전트입니다. 추론 과정도 보여줍니다.
| 도구 | 설명 |
|---|---|
| 🔎 web_search | 웹 검색 (API 키 불필요, DuckDuckGo) |
| 🌐 fetch_url | 웹페이지/문서를 읽고 **이해** |
| ⬇️ download_file | 웹에서 **파일 다운로드** |
| 📄 extract_file | **모든 종류 파일**(PDF·Word·Excel·PPT·코드·zip…)에서 정보 추출 |
| 🖼️ analyze_image | **이미지·영상 인식**(OpenAI Vision, 영상은 프레임 추출) |
| ✏️ read/write/edit_file | 파일을 **직접 읽고 수정·생성** |
| 💻 run_shell | **로컬 터미널** 명령 실행 (안전모드 토글) |

### 3) 파일 업로드
- **모든 형식 업로드 가능, 용량 제한 없음** (실제 한계는 디스크 용량뿐)
- 첨부하면 에이전트가 자동으로 내용을 파악합니다.

### 4) 그 외
- 🎨 전용 앱 아이콘 (assets/icon.ico)
- 🪟 콘솔창 숨김 실행 (build.spec: console=False)
- 📁 워크스페이스 탭에서 에이전트가 만든 파일 확인·다운로드
- ⚙️ OpenAI API 키 입력 또는 로컬 Ollama 선택

---

## 사용법 (빌드된 exe)
1. `보고서AI.exe` 실행 → 브라우저가 자동으로 열립니다 (콘솔창 없음).
2. **⚙️ 설정**에서 AI 엔진 선택
   - **OpenAI**: API 키 입력 (이미지/영상 인식·고품질 에이전트에 권장)
   - **로컬(Ollama)**: ollama.com 설치 후 `ollama pull llama3.1` (무료·오프라인, 단 비전/툴은 제한적)
3. **🤖 에이전트 채팅**: 무엇이든 질문, 📎로 파일 첨부, 웹검색·터미널 작업 지시
4. **📄 보고서 자동완성**: 주제 입력 → 생성 → Word/PDF 다운로드

> ⚠️ **터미널 무제한 모드**: 설정에서 켜면 시스템 변경 명령까지 실행됩니다. 신뢰할 때만 사용하세요. 기본은 안전모드(위험 명령 차단)입니다.

---

## 🪟 Windows EXE 만들기 (GitHub Actions — 개인 토큰 불필요)
1. GitHub에서 **New repository** 생성.
2. **uploading an existing file** → 이 폴더 전체를 드래그&드롭 → Commit
   (`.github/workflows/build.yml`, `assets/icon.ico` 포함 확인)
3. **Actions** 탭 → 자동 빌드(5~8분). 안 돌면 *Run workflow*.
4. 실행 페이지 하단 **Artifacts → `보고서AI-windows`** → 압축 풀면 `보고서AI.exe`.

## 직접 실행 (개발자용)
```bash
pip install -r requirements.txt
python app.py
```

## 폴더 구조
```
report-ai-app/
├─ app.py                 # 서버 + 라우트 (업로드/에이전트/보고서/워크스페이스)
├─ agent.py               # 자율 에이전트 루프 (plan→act→observe)
├─ tools.py               # 도구: 웹검색·다운로드·파일조작·터미널·비전·추출
├─ ai_client.py           # OpenAI/Ollama + 비전 + function-calling
├─ report_generator.py    # 주제 → 8섹션 보고서
├─ exporter.py            # Word/PDF
├─ templates/index.html   # 에이전트 UI
├─ assets/icon.ico        # 앱 아이콘
├─ requirements.txt
├─ build.spec             # PyInstaller (console=False, 아이콘 포함)
└─ .github/workflows/build.yml
```

## ⚠️ 보안
- GitHub 토큰을 채팅/코드에 절대 붙여넣지 마세요.
