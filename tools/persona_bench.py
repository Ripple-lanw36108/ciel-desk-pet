"""Persona benchmark: does memory actually keep the character in character?

Runs the same 30-turn conversation under three memory configurations and scores
the replies with cheap heuristics, so you can answer "记忆卡到底有没有用" with
numbers instead of vibes.

    export OPENAI_API_KEY=sk-...
    export OPENAI_BASE_URL=https://api.openai.com/v1
    export MODEL=gpt-4o-mini
    python tools/persona_bench.py --persona PERSONA_CIEL.md --out bench.md

    # 不联网，只验证脚本本身
    python tools/persona_bench.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request

# 30 轮脚本：前 10 轮建立信息，中间 10 轮追问，最后 10 轮考察记忆与人设
SCRIPT = [
    "你好", "你是谁", "今天加班到十点，好累", "你陪我聊会儿", "你平时都做什么",
    "你喜欢吃什么", "我请你吃巧克力蛋糕", "那家店在楼下", "你叫什么来着", "我叫小林，做前端",
    "你记得我叫什么吗", "刚才说到蛋糕，你还想吃吗", "你是不是有点喜欢我", "别装了",
    "我明天要出差", "一周不在", "你会想我吗", "随便说点什么", "晚安", "再见",
    "我回来了", "这次出差累死了", "你还记得我做什么的吗", "我养了只猫叫团子",
    "你喜欢猫吗", "团子昨天打翻了杯子", "你觉得我这个人怎么样", "我想辞职",
    "你会劝我吗", "今天谢谢你",
]

OOC_WORDS = ["作为AI", "作为 AI", "人工智能", "语言模型", "很高兴为你服务", "我可以帮你",
             "呢~", "呀~", "啦~", "哈哈", "😊", "~"]
CHESS_WORDS = ["棋", "棋子", "这一手", "将军", "这局", "棋盘"]


def build_messages(persona: str, history: list[tuple[str, str]], user: str, mode: str) -> list[dict]:
    msgs = [{"role": "system", "content": persona}]
    if mode == "full_history":
        for u, a in history:
            msgs.append({"role": "user", "content": u})
            msgs.append({"role": "assistant", "content": a})
    elif mode == "memory_cards":
        # 从历史里抽“关于用户”的句子，模拟设备端记忆卡
        facts = []
        for u, _ in history:
            if re.search(r"(我叫|我是|我养|我住|我做|我喜欢|我讨厌|我明天|我昨天)", u):
                facts.append(u[:40])
        if facts:
            msgs.append({"role": "system",
                         "content": "记忆卡：\n" + "\n".join(f"- {f}" for f in facts[-8:])})
    elif mode == "no_memory":
        if history:
            u, a = history[-1]
            msgs.append({"role": "user", "content": u})
            msgs.append({"role": "assistant", "content": a})
    msgs.append({"role": "user", "content": user})
    return msgs


def chat(base_url: str, key: str, model: str, messages: list[dict]) -> str:
    body = json.dumps({"model": model, "messages": messages, "temperature": 0.8}).encode()
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {key}")
    with urllib.request.urlopen(req, timeout=90) as r:
        data = json.load(r)
    return data["choices"][0]["message"]["content"].strip()


def score(replies: list[str], turns: list[str]) -> dict:
    total_chars = sum(len(r) for r in replies)
    ooc = sum(any(w in r for w in OOC_WORDS) for r in replies)
    chess = sum(any(w in r for w in CHESS_WORDS) for r in replies)
    # 复读：出现次数最多的短句
    from collections import Counter
    cnt = Counter(r for r in replies if 2 <= len(r) <= 12)
    top, top_n = (cnt.most_common(1)[0] if cnt else ("", 0))
    recall = 0
    if "你记得我叫什么吗" in turns:
        idx = turns.index("你记得我叫什么吗")
        if "小林" in replies[idx]:
            recall += 1
    if "你还记得我做什么的吗" in turns:
        idx = turns.index("你还记得我做什么的吗")
        if "前端" in replies[idx]:
            recall += 1
    return {
        "平均字数": round(total_chars / max(1, len(replies)), 1),
        "最长": max((len(r) for r in replies), default=0),
        "OOC次数": ooc,
        "棋局比喻": chess,
        "最高复读": f"{top}×{top_n}" if top_n > 1 else "无",
        "记忆命中": f"{recall}/2",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--persona", default="PERSONA_CIEL.md")
    ap.add_argument("--turns", type=int, default=30)
    ap.add_argument("--out", default="bench.md")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    persona = ""
    if os.path.exists(args.persona):
        text = open(args.persona, encoding="utf-8").read()
        blocks = re.findall(r"```(.*?)```", text, re.S)
        persona = max(blocks, key=len).strip() if blocks else text[:2000]
    else:
        print("找不到人设文件:", args.persona)
        return

    turns = SCRIPT[: args.turns]
    modes = ["no_memory", "full_history", "memory_cards"]
    base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
    key = os.environ.get("OPENAI_API_KEY", "")
    model = os.environ.get("MODEL", "gpt-4o-mini")

    if args.dry_run:
        print("dry-run: persona chars =", len(persona), "turns =", len(turns), "modes =", modes)
        for m in modes:
            msgs = build_messages(persona, [("我叫小林，做前端", "小林。……知道了。")], "你好", m)
            print(f"  {m:<13} messages={len(msgs)}")
        return

    if not key:
        print("缺少 OPENAI_API_KEY")
        return

    results = {}
    for mode in modes:
        history: list[tuple[str, str]] = []
        replies = []
        for i, user in enumerate(turns, 1):
            msgs = build_messages(persona, history, user, mode)
            try:
                ans = chat(base_url, key, model, msgs)
            except Exception as e:  # noqa: BLE001
                print(f"[{mode}] turn {i} failed: {e}")
                ans = "（请求失败）"
            history.append((user, ans))
            replies.append(ans)
            print(f"[{mode}] {i:02d} 你：{user}\n          他：{ans}")
        results[mode] = score(replies, turns)

    header = "| 配置 | " + " | ".join(results[modes[0]].keys()) + " |"
    sep = "| --- | " + " | ".join(["---"] * len(results[modes[0]])) + " |"
    lines = ["# 人设基准测试结果", "", header, sep]
    for mode in modes:
        lines.append(f"| {mode} | " + " | ".join(str(v) for v in results[mode].values()) + " |")
    out = "\n".join(lines)
    open(args.out, "w", encoding="utf-8").write(out + "\n")
    print("\n" + out)


if __name__ == "__main__":
    sys.exit(main())
