"""Sarashina / OpenRouter を同じ形で呼ぶための薄いクライアント。

- キーはプロジェクト直下の .env（SARASHINA_API_KEY / OPENROUTER_API_KEY）か環境変数から読む
- Sarashina の RPM 上限に合わせてモデルごとに呼び出し間隔を空ける
- 429 は Retry-After に従って待ち、5xx も含めて数回リトライする
- すべての呼び出しを results/calls.jsonl に記録し、あとで速度・トークン量を集計できるようにする
"""
from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

SARASHINA_BASE = "https://api.sarashina.ai/v1"
OPENROUTER_BASE = "https://openrouter.ai/api/v1"
CALL_LOG = ROOT / "results" / "calls.jsonl"

# docs.sarashina.ai/rate-limits（2026-12 時点）。少し余裕を持たせて 9 割で回す
SARASHINA_RPM = {
    "sarashina3.2-mini-thinking": 30,
    "sarashina3-mini": 30,
    "sarashina3-nano": 60,
    "sarashina3-guard": 6,
    "sarashina3-embedding": 60,
    "sarashina3-rerank": 60,
    "sarashina3.2-translate": 30,
}


class LlmError(RuntimeError):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


@dataclass
class ChatResult:
    content: str | None
    tool_calls: list[dict] | None
    message: dict
    finish_reason: str | None
    usage: dict
    latency_s: float
    model: str
    raw: dict = field(repr=False, default_factory=dict)


def _key(provider: str) -> str:
    name = {"sarashina": "SARASHINA_API_KEY", "openrouter": "OPENROUTER_API_KEY"}[provider]
    v = os.environ.get(name)
    if not v and os.name == "nt":
        # Git Bash から起動するとユーザー環境変数が引き継がれないことがあるのでレジストリも見る
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                v = winreg.QueryValueEx(k, name)[0]
        except OSError:
            v = None
    if not v:
        raise LlmError(f"{name} が未設定です（{ROOT / '.env'} に書くか環境変数で渡してください）")
    return v


_locks: dict[str, threading.Lock] = {}
_last_call: dict[str, float] = {}


def _throttle(model: str) -> None:
    rpm = SARASHINA_RPM.get(model)
    if not rpm:
        return
    interval = 60.0 / (rpm * 0.9)
    lock = _locks.setdefault(model, threading.Lock())
    with lock:
        wait = _last_call.get(model, 0) + interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_call[model] = time.monotonic()


def _log(entry: dict) -> None:
    CALL_LOG.parent.mkdir(parents=True, exist_ok=True)
    with CALL_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _post(provider: str, path: str, body: dict, *, tag: str, timeout: float = 180, retries: int = 4) -> tuple[dict, float]:
    base = SARASHINA_BASE if provider == "sarashina" else OPENROUTER_BASE
    model = body.get("model", path)
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        if provider == "sarashina":
            _throttle(model)
        t0 = time.monotonic()
        try:
            res = requests.post(
                f"{base}{path}",
                headers={"Authorization": f"Bearer {_key(provider)}", "Content-Type": "application/json"},
                json=body,
                timeout=timeout,
            )
        except requests.RequestException as e:
            last_err = LlmError(f"{provider} 接続失敗: {e}")
            time.sleep(5 * (attempt + 1))
            continue
        latency = time.monotonic() - t0
        if res.status_code == 200:
            data = res.json()
            _log({"ts": time.time(), "tag": tag, "provider": provider, "path": path, "model": model,
                  "latency_s": round(latency, 3), "usage": data.get("usage")})
            return data, latency
        detail = res.text[:500]
        if res.status_code == 429 or res.status_code >= 500:
            wait = float(res.headers.get("retry-after") or 0) or 10 * (attempt + 1)
            last_err = LlmError(f"{provider} HTTP {res.status_code}: {detail}", res.status_code)
            time.sleep(min(wait + 1, 90))
            continue
        raise LlmError(f"{provider} HTTP {res.status_code} ({model}): {detail}", res.status_code)
    raise last_err or LlmError("unknown error")


def chat(vendor: str, model: str, messages: list[dict], *, tag: str = "", **params: Any) -> ChatResult:
    """OpenAI 互換 chat.completions。params はそのまま body に入れる。

    Sarashina は max_tokens ではなく max_completion_tokens。未対応パラメータは黙って無視されるので、
    呼び出し側で名前を取り違えないよう、ここで max_tokens を読み替える。
    """
    body = {"model": model, "messages": messages, **params}  # params の provider（OpenRouter のルーティング指定）はそのまま body へ
    if vendor == "sarashina" and "max_tokens" in body:
        # 上限は非 thinking 8000 / thinking 32768（超えると 400）
        body["max_completion_tokens"] = min(body.pop("max_tokens"), 32768 if "thinking" in model else 8000)
    data, latency = _post(vendor, "/chat/completions", body, tag=tag)
    choice = (data.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    return ChatResult(
        content=msg.get("content"),
        tool_calls=msg.get("tool_calls"),
        message=msg,
        finish_reason=choice.get("finish_reason"),
        usage=data.get("usage") or {},
        latency_s=latency,
        model=data.get("model", model),
        raw=data,
    )


def sarashina_embed(text: str, task_type: str, *, tag: str = "") -> list[float]:
    """task_type: RETRIEVAL_DOCUMENT / RETRIEVAL_QUERY / QUESTION_ANSWERING / ...（必須）。1 回 1 文字列"""
    data, _ = _post("sarashina", "/embeddings", {"model": "sarashina3-embedding", "input": text, "task_type": task_type}, tag=tag)
    return data["data"][0]["embedding"]


def sarashina_rerank(query: str, documents: list[str], *, task_type: str = "GENERAL_RETRIEVAL", tag: str = "") -> list[tuple[int, float]]:
    """documents は最大 20 件。(元の index, score) をスコア降順で返す"""
    if not 1 <= len(documents) <= 20:
        raise ValueError("rerank の documents は 1〜20 件")
    data, _ = _post("sarashina", "/rerank", {"model": "sarashina3-rerank", "query": query, "documents": documents, "task_type": task_type}, tag=tag)
    return [(r["document_id"], r["score"]) for r in data["data"][0]["result"]]


def sarashina_guard(messages: list[dict], *, tag: str = "") -> tuple[bool, list[str]]:
    """(安全か, 該当カテゴリ T1〜T12)。出力はテキスト「安全」か「有害\\nT8, T9」"""
    r = chat("sarashina", "sarashina3-guard", messages, tag=tag)
    text = (r.content or "").strip()
    if text.startswith("安全"):
        return True, []
    cats = text.split("\n", 1)[1].replace(" ", "").split(",") if "\n" in text else []
    return False, [c for c in cats if c]


def openrouter_embed(model: str, texts: list[str], *, tag: str = "") -> list[list[float]]:
    data, _ = _post("openrouter", "/embeddings", {"model": model, "input": texts}, tag=tag)
    return [d["embedding"] for d in sorted(data["data"], key=lambda d: d["index"])]
