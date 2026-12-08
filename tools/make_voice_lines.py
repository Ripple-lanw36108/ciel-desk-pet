"""把预先合成好的台词（克隆音色）转成固件可用的 ogg，并放进 overlay。

    # 1) 准备音频：voice/lines/greet.wav, pet.wav, nudge.wav（wav/mp3 都行）
    # 2) 安装 ffmpeg（winget install Gyan.FFmpeg 或官网下载解压到 PATH）
    python tools/make_voice_lines.py --src voice/lines

脚本会：
  * 转成单声道、24 kHz 的 ogg/opus（固件只认 ogg）
  * 覆盖 overlay/main/assets/locales/zh-CN/ciel_{greet,pet,nudge}.ogg
  * 提示你重新推送并跑 CI

替换后：摸头播 pet、主动提醒播 nudge、开机播 greet。
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys

TARGETS = {
    "greet": "ciel_greet.ogg",
    "pet": "ciel_pet.ogg",
    "nudge": "ciel_nudge.ogg",
}
DEST = os.path.join("repo", "overlay", "main", "assets", "common")


def find_input(src: str, key: str) -> str | None:
    for ext in (".wav", ".mp3", ".m4a", ".flac", ".ogg"):
        p = os.path.join(src, key + ext)
        if os.path.exists(p):
            return p
    return None


def convert(ffmpeg: str, inp: str, out: str) -> None:
    cmd = [ffmpeg, "-y", "-i", inp, "-ac", "1", "-ar", "24000",
           "-c:a", "libopus", "-b:a", "32k", out]
    subprocess.run(cmd, check=True, capture_output=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join("voice", "lines"))
    ap.add_argument("--ffmpeg", default="ffmpeg")
    args = ap.parse_args()

    ffmpeg = shutil.which(args.ffmpeg)
    if not ffmpeg:
        print("找不到 ffmpeg。Windows 可以：winget install Gyan.FFmpeg")
        sys.exit(2)

    if not os.path.isdir(args.src):
        print(f"找不到目录 {args.src}，请先放入 greet/pet/nudge 的 wav 或 mp3")
        sys.exit(2)

    os.makedirs(DEST, exist_ok=True)
    done = 0
    for key, name in TARGETS.items():
        inp = find_input(args.src, key)
        if not inp:
            print(f"跳过 {key}：{args.src} 里没有 {key}.wav/.mp3")
            continue
        out = os.path.join(DEST, name)
        try:
            convert(ffmpeg, inp, out)
            size = os.path.getsize(out) // 1024
            print(f"[ok] {key}: {inp} -> {out} ({size} KB)")
            done += 1
        except subprocess.CalledProcessError as e:
            print(f"[x] {key} 转换失败: {e}")

    if done:
        print("\n下一步：")
        print("  python repo/tools/push_changed.py --token <token> --repo <owner>/ciel-desk-pet --root repo")
        print("  （或直接 git add/commit/push，CI 会自动重编固件）")
    else:
        print("没有可转换的文件")


if __name__ == "__main__":
    sys.exit(main())
