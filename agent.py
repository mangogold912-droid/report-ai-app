"""에이전트 루프 - 자율 리서치 인텔리전스. plan -> act -> observe 반복."""
import json
from ai_client import AIClient, AIError
from tools import get_tool_specs, dispatch_tool

AGENT_SYSTEM = (
    "You are 'ResearchGPT', an autonomous Korean research agent. "
    "Think and decide on your own, and aggressively use tools to fully solve the task.\n"
    "Principles: (1) Understand intent, then plan. "
    "(2) If info is missing, investigate with web_search/fetch_url. "
    "(3) Use analyze_image for images/video, extract_file for uploaded files. "
    "(4) Take multiple steps, gather evidence, then conclude. "
    "(5) Do not guess; verify with tools. "
    "(6) Answer in Korean, clearly and structured, with source URLs. "
    "When no more tools are needed, write the final answer."
)


def run_agent(messages, settings, allow_unsafe=False, max_steps=12, progress=None):
    """messages: 대화 이력. 도구를 자율 사용하며 최종 답을 반환.
    반환: (final_text, steps_log)"""
    def log(m):
        if progress:
            progress(m)

    client = AIClient(settings)
    tools = get_tool_specs()
    convo = [{"role": "system", "content": AGENT_SYSTEM}] + messages
    steps = []

    for step in range(max_steps):
        log("[%d단계] 생각 중..." % (step + 1))
        try:
            msg = client.chat_raw(convo, tools=tools)
        except AIError as e:
            return "오류: %s" % e, steps

        tool_calls = msg.get("tool_calls")
        if not tool_calls:
            final = msg.get("content") or "(빈 응답)"
            convo.append({"role": "assistant", "content": final})
            steps.append({"type": "final", "content": final})
            log("완료!")
            return final, steps

        convo.append({
            "role": "assistant",
            "content": msg.get("content") or "",
            "tool_calls": tool_calls,
        })

        for tc in tool_calls:
            fn = tc["function"]["name"]
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except Exception:
                args = {}
            log("  -> 도구: %s(%s)" % (fn, json.dumps(args, ensure_ascii=False)[:120]))
            result = dispatch_tool(fn, args, settings, allow_unsafe=allow_unsafe)
            steps.append({"type": "tool", "name": fn, "args": args, "result": str(result)[:1500]})
            convo.append({
                "role": "tool",
                "tool_call_id": tc.get("id", fn),
                "name": fn,
                "content": str(result)[:6000],
            })

    convo.append({"role": "user", "content": "지금까지 모은 정보로 최종 답변을 작성하세요."})
    try:
        final = client.chat(convo)
    except AIError as e:
        final = "오류: %s" % e
    steps.append({"type": "final", "content": final})
    return final, steps
