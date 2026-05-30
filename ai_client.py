"""
AI 백엔드 추상화 계층.
OpenAI API 또는 로컬 Ollama 중 선택해 사용할 수 있다.
인터넷/키가 필요 없는 Ollama와, 고품질의 OpenAI를 모두 지원.
"""
import json
import urllib.request
import urllib.error


class AIError(Exception):
    pass


def _http_post(url, payload, headers, timeout=180):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")
        raise AIError(f"HTTP {e.code}: {body}")
    except urllib.error.URLError as e:
        raise AIError(f"연결 실패: {e.reason}")
    except Exception as e:
        raise AIError(str(e))


class AIClient:
    def __init__(self, settings: dict):
        self.provider = (settings.get("provider") or "ollama").lower()
        self.openai_key = settings.get("openai_key", "").strip()
        self.openai_model = settings.get("openai_model") or "gpt-4o-mini"
        self.ollama_url = (settings.get("ollama_url") or "http://localhost:11434").rstrip("/")
        self.ollama_model = settings.get("ollama_model") or "llama3.1"

    def chat(self, messages, temperature=0.7, json_mode=False):
        """messages: [{'role':'system'|'user'|'assistant','content':str}, ...]"""
        if self.provider == "openai":
            return self._openai_chat(messages, temperature, json_mode)
        return self._ollama_chat(messages, temperature, json_mode)

    def chat_vision(self, content, temperature=0.4):
        """이미지 포함 멀티모달 메시지 (OpenAI 전용)."""
        if not self.openai_key:
            raise AIError("이미지 인식에는 OpenAI 키가 필요합니다.")
        payload = {
            "model": self.openai_model,
            "messages": [{"role": "user", "content": content}],
            "temperature": temperature,
        }
        headers = {"Authorization": f"Bearer {self.openai_key}", "Content-Type": "application/json"}
        out = _http_post("https://api.openai.com/v1/chat/completions", payload, headers)
        return out["choices"][0]["message"]["content"]

    def chat_raw(self, messages, tools=None, temperature=0.5):
        """function-calling 지원 원시 호출. OpenAI는 tools, Ollama도 tools 지원 모델 가능.
        반환: OpenAI message 객체(dict)."""
        if self.provider == "openai":
            payload = {"model": self.openai_model, "messages": messages, "temperature": temperature}
            if tools:
                payload["tools"] = tools
                payload["tool_choice"] = "auto"
            headers = {"Authorization": f"Bearer {self.openai_key}", "Content-Type": "application/json"}
            out = _http_post("https://api.openai.com/v1/chat/completions", payload, headers)
            return out["choices"][0]["message"]
        else:
            payload = {"model": self.ollama_model, "messages": messages, "stream": False,
                       "options": {"temperature": temperature}}
            if tools:
                payload["tools"] = tools
            out = _http_post(f"{self.ollama_url}/api/chat", payload, {"Content-Type": "application/json"})
            return out.get("message", {})

    # ---------- OpenAI ----------
    def _openai_chat(self, messages, temperature, json_mode):
        if not self.openai_key:
            raise AIError("OpenAI API 키가 설정되지 않았습니다. 설정에서 키를 입력하세요.")
        payload = {
            "model": self.openai_model,
            "messages": messages,
            "temperature": temperature,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        headers = {
            "Authorization": f"Bearer {self.openai_key}",
            "Content-Type": "application/json",
        }
        out = _http_post("https://api.openai.com/v1/chat/completions", payload, headers)
        try:
            return out["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            raise AIError(f"예상치 못한 응답: {out}")

    # ---------- Ollama ----------
    def _ollama_chat(self, messages, temperature, json_mode):
        payload = {
            "model": self.ollama_model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature},
        }
        if json_mode:
            payload["format"] = "json"
        headers = {"Content-Type": "application/json"}
        out = _http_post(f"{self.ollama_url}/api/chat", payload, headers)
        try:
            return out["message"]["content"]
        except KeyError:
            raise AIError(f"예상치 못한 응답: {out}")

    def health(self):
        """연결 상태 점검."""
        try:
            if self.provider == "openai":
                if not self.openai_key:
                    return False, "OpenAI 키 미설정"
                self.chat([{"role": "user", "content": "ping"}], temperature=0)
                return True, f"OpenAI 연결됨 ({self.openai_model})"
            else:
                req = urllib.request.Request(f"{self.ollama_url}/api/tags")
                with urllib.request.urlopen(req, timeout=10) as resp:
                    tags = json.loads(resp.read().decode("utf-8"))
                models = [m.get("name") for m in tags.get("models", [])]
                if self.ollama_model not in models and models:
                    return True, f"Ollama 연결됨. 설치된 모델: {', '.join(models)} (현재 선택: {self.ollama_model})"
                return True, f"Ollama 연결됨 ({self.ollama_model})"
        except AIError as e:
            return False, str(e)
        except Exception as e:
            return False, f"연결 실패: {e}"
