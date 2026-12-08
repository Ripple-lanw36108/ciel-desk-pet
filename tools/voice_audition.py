"""批量合成 5 句台词，做音色盲听对比。

用法：
    # 1) 编辑候选（引擎/音色/参数）
    cat voice_candidates.json

    # 2) 批量合成（会生成 audition/ 目录 + 盲听页面）
    python tools/voice_audition.py --config voice_candidates.json --out audition

    # 3) 打开 audition/index.html，逐个听、打分；key.json 里是答案

支持的引擎：
    edge    微软 Edge TTS（免费、无需 GPU；pip install edge-tts）
    openai  OpenAI / 任何 OpenAI 兼容的 /v1/audio/speech
    http    自定义 HTTP 接口（CosyVoice、Fish Audio、GPT-SoVITS 网关等）
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import os
import random
import sys
import urllib.request

LINES = [
    "哼，总算想起我了？庶民。",
    "……只是有点累了。",
    "国际象棋，你会吗。……不会就学。",
    "不许这么叫。……随你。",
    "别死在外面。",
]

DEFAULT_CONFIG = {
    "candidates": [
        {"id": "edge-yunxi", "engine": "edge", "voice": "zh-CN-YunxiNeural", "rate": "-10%"},
        {"id": "edge-yunjian", "engine": "edge", "voice": "zh-CN-YunjianNeural", "rate": "-10%"},
        {"id": "edge-yunxia", "engine": "edge", "voice": "zh-CN-YunxiaNeural", "rate": "-10%"},
    ],
    "openai": {"base_url": "https://api.openai.com/v1", "api_key_env": "OPENAI_API_KEY",
               "model": "gpt-4o-mini-tts"},
    "http": {"timeout": 120},
}


def synth_edge(text: str, cand: dict, path: str) -> None:
    import edge_tts  # 延迟导入，没装也能跑别的引擎

    async def run():
        tts = edge_tts.Communicate(text, cand["voice"], rate=cand.get("rate", "+0%"))
        await tts.save(path)

    asyncio.run(run())


def synth_openai(text: str, cand: dict, cfg: dict, path: str) -> None:
    key = os.environ.get(cfg["openai"]["api_key_env"], "")
    if not key:
        raise RuntimeError(f"缺少环境变量 {cfg['openai']['api_key_env']}")
    payload = {
        "model": cand.get("model", cfg["openai"]["model"]),
        "voice": cand.get("voice", "onyx"),
        "input": text,
        "response_format": "mp3",
    }
    req = urllib.request.Request(
        cfg["openai"]["base_url"].rstrip("/") + "/audio/speech",
        data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {key}")
    with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
        f.write(r.read())


def synth_http(text: str, cand: dict, cfg: dict, path: str) -> None:
    """通用接口：POST JSON，返回音频字节（或 {"audio": base64}）。"""
    payload = {"text": text}
    payload.update(cand.get("payload", {}))
    req = urllib.request.Request(cand["url"], data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    for k, v in cand.get("headers", {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=cfg["http"]["timeout"]) as r:
        raw = r.read()
    if raw[:1] == b"{":
        data = json.loads(raw)
        raw = base64.b64decode(data.get("audio") or data.get("data") or "")
    with open(path, "wb") as f:
        f.write(raw)


def synth_one(text: str, cand: dict, cfg: dict, path: str) -> None:
    engine = cand.get("engine", "edge")
    if engine == "edge":
        synth_edge(text, cand, path)
    elif engine == "openai":
        synth_openai(text, cand, cfg, path)
    elif engine == "http":
        synth_http(text, cand, cfg, path)
    else:
        raise ValueError(f"未知引擎: {engine}")


HTML = """<!doctype html><meta charset="utf-8">
<title>音色盲听</title>
<style>
body{background:#14161c;color:#e8eaf2;font-family:system-ui,"Microsoft YaHei";max-width:860px;margin:32px auto;padding:0 16px}
h1{font-size:20px} .cand{margin:22px 0;padding:14px 16px;border:1px solid #2c3142;border-radius:10px}
.name{font-weight:600;margin-bottom:8px} .row{display:flex;align-items:center;gap:10px;margin:6px 0}
audio{height:32px} .line{flex:1;color:#9aa3bb;font-size:13px}
input[type=number]{width:56px;background:#1d2130;color:#e8eaf2;border:1px solid #333a4e;border-radius:6px;padding:3px 6px}
button{margin-top:14px;padding:8px 16px;border-radius:8px;border:0;background:#4a5bd4;color:#fff;cursor:pointer}
#result{margin-top:16px;white-space:pre-wrap;color:#9fe0b0}
</style>
<h1>音色盲听 · 5 句台词</h1>
<p style="color:#9aa3bb">先别看成 key.json。每个候选听 5 句，按 1–5 分打分（像不像同一个人）。</p>
<div id="app"></div>
<button onclick="calc()">计算总分</button>
<div id="result"></div>
<script>
const DATA = __DATA__;
const app = document.getElementById('app');
DATA.candidates.forEach(c => {
  const div = document.createElement('div'); div.className = 'cand';
  div.innerHTML = `<div class="name">候选 ${c.label}</div>`;
  c.files.forEach((f, i) => {
    const row = document.createElement('div'); row.className = 'row';
    row.innerHTML = `<audio controls src="${f}"></audio>
      <span class="line">${DATA.lines[i]}</span>
      <input type="number" min="1" max="5" data-c="${c.label}" data-i="${i}" value="3">`;
    div.appendChild(row);
  });
  app.appendChild(div);
});
function calc(){
  const sums = {};
  document.querySelectorAll('input[type=number]').forEach(inp => {
    const c = inp.dataset.c; sums[c] = (sums[c]||0) + (parseInt(inp.value)||0);
  });
  const rank = Object.entries(sums).sort((a,b)=>b[1]-a[1]);
  document.getElementById('result').textContent =
    '排名：\\n' + rank.map(([c,s],i)=>`${i+1}. 候选 ${c}  ${s}/25`).join('\\n');
}
</script>
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="voice_candidates.json")
    ap.add_argument("--out", default="audition")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cfg = DEFAULT_CONFIG
    if os.path.exists(args.config):
        cfg = json.load(open(args.config, encoding="utf-8"))
    else:
        json.dump(DEFAULT_CONFIG, open(args.config, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)
        print(f"已生成默认配置 {args.config}，改完再跑一次")

    cands = cfg["candidates"]
    if args.dry_run:
        for c in cands:
            print(f"  {c['id']:<16} engine={c.get('engine')} voice={c.get('voice', '-')}")
        print(f"  lines={len(LINES)} out={args.out}")
        return

    os.makedirs(args.out, exist_ok=True)
    labels = list("ABCDEFGH")
    random.Random(42).shuffle(labels)
    data = {"lines": LINES, "candidates": []}
    key = {}

    for idx, cand in enumerate(cands):
        label = labels[idx] if idx < len(labels) else f"C{idx}"
        cdir = os.path.join(args.out, label)
        os.makedirs(cdir, exist_ok=True)
        files = []
        for i, line in enumerate(LINES, 1):
            ext = "mp3" if cand.get("engine") in ("openai", "http") else "mp3"
            path = os.path.join(cdir, f"{i:02d}.{ext}")
            try:
                synth_one(line, cand, cfg, path)
                files.append(f"{label}/{i:02d}.{ext}")
                print(f"[{label}] {i}/5 {line}")
            except Exception as e:  # noqa: BLE001
                print(f"[{label}] {i}/5 失败: {type(e).__name__}: {e}")
        data["candidates"].append({"label": label, "files": files})
        key[label] = cand["id"]

    html = HTML.replace("__DATA__", json.dumps(data, ensure_ascii=False))
    open(os.path.join(args.out, "index.html"), "w", encoding="utf-8").write(html)
    json.dump(key, open(os.path.join(args.out, "key.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(f"\n完成：打开 {os.path.join(args.out, 'index.html')}；答案在 key.json")


if __name__ == "__main__":
    sys.exit(main())
