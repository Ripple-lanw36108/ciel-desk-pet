#!/usr/bin/env python3
"""Copy overlay/ onto a checkout of xiaozhi-esp32.

    python apply_overlay.py upstream

`upstream` is a clone of https://github.com/78/xiaozhi-esp32 at the commit pinned
in .github/workflows/build.yml.  The overlay adds the 啵酱 character pack and two
small hooks; nothing else in the upstream tree is touched.
"""

from __future__ import annotations

import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OVERLAY = os.path.join(HERE, "overlay")


def apply(target: str) -> int:
    cmake = os.path.join(target, "main", "CMakeLists.txt")
    if not os.path.exists(cmake):
        print(f"[x] {target} 不是 xiaozhi-esp32 的源码根目录（找不到 main/CMakeLists.txt）")
        return 2

    count = 0
    for dirpath, _dirs, files in os.walk(OVERLAY):
        for name in files:
            src = os.path.join(dirpath, name)
            rel = os.path.relpath(src, OVERLAY)
            dst = os.path.join(target, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            count += 1
            print(f"    + {rel}")
    print(f"[ok] 已应用 {count} 个文件到 {target}")
    return 0


if __name__ == "__main__":
    sys.exit(apply(sys.argv[1] if len(sys.argv) > 1 else "upstream"))
