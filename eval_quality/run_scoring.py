"""rs-vis 本番の AI 採点スクリプトを、コードを変えずに任意のモデルで 30 事業ベンチに流す。

    python eval_quality/run_scoring.py sarashina3.2-mini-thinking
    python eval_quality/run_scoring.py openai/gpt-6.2-astra

- モデル名が sarashina で始まれば接続先を api.sarashina.ai に切り替える
- Sarashina 向けにだけ、本番の OpenRouter 用パラメータを読み替える
    * extra_body.reasoning.effort  → reasoning_effort（thinking モデルのみ。非 thinking は 400 になるので送らない）
    * max_tokens                   → max_completion_tokens（max_tokens は黙って無視されるため）
- 終了後、ベンチ出力とモデル別キャッシュ（AI が実際に判定した分だけが入る）を results/quality/<slug>/ に写す
"""
import os
import re
import runpy
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lib.llm import _key  # noqa: E402  (.env とユーザー環境変数の両方から読む)

RS_VIS = ROOT / "refs" / "rs-vis"
SCRIPT = RS_VIS / "scripts" / "score-project-quality-ai.py"

model = sys.argv[1]
extra_args = sys.argv[2:]
is_sarashina = model.startswith("sarashina")

if is_sarashina:
    os.environ["OPENROUTER_API_KEY"] = _key("sarashina")  # 本番スクリプトはこの変数名でキーを読む
    base_url = "https://api.sarashina.ai/v1"
    concurrency = "3"  # 30 RPM。SDK の max_retries が 429 の Retry-After を守る
else:
    os.environ["OPENROUTER_API_KEY"] = _key("openrouter")
    base_url = "https://openrouter.ai/api/v1"
    concurrency = "6"

from openai.resources.chat import completions as _c  # noqa: E402

_orig_create = _c.Completions.create
PATCH_LOG = {"calls": 0, "finish_length": 0}


def _create(self, **kw):
    if "sarashina" in str(self._client.base_url):
        eb = dict(kw.pop("extra_body", None) or {})
        effort = (eb.pop("reasoning", None) or {}).get("effort")
        if "thinking" in kw["model"] and effort:
            eb["reasoning_effort"] = effort
        if "max_tokens" in kw:
            # 上限は非 thinking 8000 / thinking 32768。超えると 400（本番の 8192 は mini/nano で弾かれる）
            eb["max_completion_tokens"] = min(kw.pop("max_tokens"), 32768 if "thinking" in kw["model"] else 8000)
        if eb:
            kw["extra_body"] = eb
    resp = _orig_create(self, **kw)
    PATCH_LOG["calls"] += 1
    if resp.choices and resp.choices[0].finish_reason == "length":
        PATCH_LOG["finish_length"] += 1
        print(f"\n  [warn] finish_reason=length（出力上限で打ち切り）", flush=True)
    return resp


_c.Completions.create = _create

os.chdir(RS_VIS)
sys.argv = [str(SCRIPT), "--benchmark", "--model", model, "--base-url", base_url, "--concurrency", concurrency, *extra_args]
try:
    runpy.run_path(str(SCRIPT), run_name="__main__")
finally:
    slug = re.sub(r"[^A-Za-z0-9._-]", "-", model.split("/")[-1])
    out = ROOT / "results" / "quality" / slug
    out.mkdir(parents=True, exist_ok=True)
    for src in [RS_VIS / "tests" / "benchmark-results" / f"production-benchmark-{slug}.json",
                RS_VIS / "data" / "cache" / f"ai-quality-cache-{slug}.json"]:
        if src.exists():
            shutil.copy2(src, out / src.name)
    print(f"\n[run_scoring] API呼び出し {PATCH_LOG['calls']} 回 / 出力打ち切り {PATCH_LOG['finish_length']} 回 → {out}")
