"""
주제를 입력하면 첨부된 '과제연구 발표자료' 양식(8개 섹션)에 맞춰
보고서를 자동 생성한다.

양식 구조:
01 과제연구 개요 (연구 목적 / 연구 방법 / 결론·의의 요약)
02 팀 구성 및 역할
03 연구 동기 및 목적
04 선행 연구 및 이론적 배경
05 연구 방법 및 과정
06 연구 결과
07 결론 및 고찰
08 참고문헌
"""
import json
import re
from ai_client import AIClient, AIError

# 양식 스키마 (JSON 키 -> 한글 섹션명)
REPORT_SCHEMA = {
    "title": "보고서 제목",
    "overview": {
        "purpose": "연구 목적",
        "method": "연구 방법",
        "conclusion": "결론 및 의의",
    },
    "team": [
        {"name": "이름", "role": "역할"}
    ],
    "motivation": "연구 동기 및 목적 (자유 형식, 여러 문단)",
    "background": [
        {"title": "항목명", "content": "조사 내용"}
    ],
    "method": [
        {"title": "단계/항목명", "content": "내용"}
    ],
    "results": [
        {"indicator": "성과 지표명", "value": "수치(%) 또는 결과", "desc": "설명"}
    ],
    "discussion": {
        "summary": "주요 결과 요약 및 해석",
        "improvements": ["개선사항1", "개선사항2", "개선사항3"],
        "significance": "연구의 의의 및 향후 방향",
    },
    "references": ["참고문헌 1", "참고문헌 2"],
}

SYSTEM_PROMPT = """당신은 한국의 영재교육원(융합과학교육원) 과제연구 보고서를 작성하는 전문 연구 보조 AI입니다.
주어진 주제로 학생 수준에 맞으면서도 학술적으로 충실한 '과제연구 발표 보고서'를 작성합니다.
반드시 한국어로, 구체적이고 사실에 근거하여 작성하되 과장하지 않습니다.
출력은 반드시 지정된 JSON 스키마만 사용하고, 그 외 텍스트는 출력하지 않습니다."""

USER_PROMPT_TEMPLATE = """다음 주제로 과제연구 보고서를 작성하세요.

[주제]
{topic}

[추가 지시사항]
{extra}

아래 JSON 스키마를 정확히 따르세요. 모든 항목을 충실히 채우세요.
- overview: 연구 목적/방법/결론을 각 2~4문장으로 요약
- team: 3~4명, 각자 구체적 역할(리더·기획·조사·발표 등)
- motivation: 연구 동기와 목적을 2~3문단으로
- background: 핵심 이론·선행연구 4개 항목, 각 항목 3~5문장
- method: 연구 단계/방법 5개, 각 단계 구체적 내용
- results: 성과 지표 5개, value는 그럴듯한 수치(%)와 함께
- discussion: summary, improvements(3개), significance
- references: 신뢰할 수 있는 형식의 참고문헌 4~6개 (저자, 연도, 제목, 출처)

JSON 스키마:
{schema}

JSON만 출력하세요."""


def _extract_json(text):
    """모델 출력에서 JSON 객체만 안전하게 추출."""
    text = text.strip()
    # 코드펜스 제거
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    # 첫 { 부터 마지막 } 까지
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        text = text[start:end + 1]
    return json.loads(text)


def generate_report(topic, settings, extra="", progress=None):
    """주제 -> 보고서 dict 반환."""
    def log(msg):
        if progress:
            progress(msg)

    client = AIClient(settings)
    log("AI 엔진에 연결 중...")
    ok, info = client.health()
    if not ok:
        raise AIError(f"AI 연결 실패: {info}")
    log(f"연결됨: {info}")

    schema_str = json.dumps(REPORT_SCHEMA, ensure_ascii=False, indent=2)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_PROMPT_TEMPLATE.format(
            topic=topic, extra=extra or "(없음)", schema=schema_str)},
    ]

    log("보고서 생성 중... (수십 초 걸릴 수 있어요)")
    raw = client.chat(messages, temperature=0.7, json_mode=True)

    try:
        data = _extract_json(raw)
    except Exception:
        # JSON 모드 실패 시 한 번 더 시도 (정제 요청)
        log("응답 정제 중...")
        fix = client.chat(messages + [
            {"role": "assistant", "content": raw},
            {"role": "user", "content": "위 내용을 유효한 JSON 객체 하나로만 다시 출력하세요. 다른 텍스트 금지."},
        ], temperature=0, json_mode=True)
        data = _extract_json(fix)

    data.setdefault("title", topic)
    log("보고서 생성 완료!")
    return data
