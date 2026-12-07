"""离线模拟啵酱的关系数值（与固件 PetStateStore 同一套公式）。

用途：在没有开发板的情况下验证衰减节奏、上限下限、阶段切换是否合理。
所有时间按秒推进，和固件里的惰性结算一致。

    python tools/sim_pet_state.py            # 生成 art/relation_curves.png
    python tools/sim_pet_state.py --days 60  # 跑 60 天
"""

from __future__ import annotations

import argparse
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

for _f in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf",
           "/System/Library/Fonts/PingFang.ttc"):
    if os.path.exists(_f):
        font_manager.fontManager.addfont(_f)
        matplotlib.rcParams["font.family"] = font_manager.FontProperties(fname=_f).get_name()
        break
matplotlib.rcParams["axes.unicode_minus"] = False


class PetState:
    """Mirror of PetStateStore in the firmware (same constants)."""

    def __init__(self, affinity=30, mood=50, energy=85, trust=10, patience=70, hour=9):
        self.hour_of_day = hour
        self.clock = hour * 3600
        self.affinity = affinity
        self.mood = mood
        self.energy = energy
        self.trust = trust
        self.patience = patience
        self.touches_today = 0
        self.chats_today = 0
        self.carry = 0          # 好感衰减的秒数余量

    def advance(self, seconds: int) -> None:
        if seconds < 60:
            return
        hours = seconds / 3600.0
        self.clock = (self.clock + seconds) % 86400
        self.hour_of_day = int(self.clock // 3600)
        self.carry += seconds
        while self.carry >= 86400:
            self.affinity = max(20, self.affinity - 1)
            self.carry -= 86400
        self.mood += round((50 - self.mood) * min(1.0, hours / 6.0))
        hour = self.hour_of_day
        if hour >= 23 or hour < 7:
            self.energy = min(100, self.energy + int(seconds / 600))
        else:
            self.energy = max(20, self.energy - int(seconds / 1800))
        self.patience = min(100, self.patience + int(seconds / 3600))
        self.clamp()

    def touch_head(self) -> int:
        gain = 1 if self.touches_today < 5 else 0
        self.affinity = min(100, self.affinity + gain)
        self.mood = min(100, self.mood + 5)
        self.patience = min(100, self.patience + 10)
        self.energy = max(0, self.energy - 1)
        self.touches_today += 1
        self.clamp()
        return gain

    def note_chat(self) -> None:
        if self.chats_today >= 3:
            return
        self.chats_today += 1
        self.affinity = min(100, self.affinity + 1)
        self.mood = min(100, self.mood + 2)
        self.patience = min(100, self.patience + 5)
        self.clamp()

    def new_day(self) -> None:
        self.touches_today = 0
        self.chats_today = 0
        self.chats_today = 0

    def clamp(self) -> None:
        self.affinity = min(100, max(0, self.affinity))
        self.mood = min(100, max(0, self.mood))
        self.energy = min(100, max(0, self.energy))
        self.trust = min(100, max(0, self.trust))
        self.patience = min(100, max(0, self.patience))

    def stage(self) -> str:
        if self.affinity < 20:
            return "陌生"
        if self.affinity < 50:
            return "眼熟"
        if self.affinity < 75:
            return "熟络"
        return "自己人"


def simulate(days: int, per_day_taps: int, per_day_chats: int = 0) -> dict[str, list[float]]:
    ps = PetState()
    series = {"day": [], "affinity": [], "mood": [], "energy": [], "patience": []}
    for day in range(days):
        series["day"].append(day)
        series["affinity"].append(ps.affinity)
        series["mood"].append(ps.mood)
        series["energy"].append(ps.energy)
        series["patience"].append(ps.patience)
        # 一天：每 4 小时结算一次；摸头平均分到白天几个时间段
        for chunk in range(6):
            ps.advance(3600 * 4)
            n = per_day_taps // 6 + (1 if chunk < per_day_taps % 6 else 0)
            for _ in range(n):
                ps.touch_head()
            c = per_day_chats // 6 + (1 if chunk < per_day_chats % 6 else 0)
            for _ in range(c):
                ps.note_chat()
        ps.new_day()
    series["day"].append(days)
    series["affinity"].append(ps.affinity)
    series["mood"].append(ps.mood)
    series["energy"].append(ps.energy)
    series["patience"].append(ps.patience)
    return series


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--out", default=os.path.join("art", "relation_curves.png"))
    args = ap.parse_args()

    idle = simulate(args.days, 0, 0)
    daily = simulate(args.days, 5, 0)
    active = simulate(args.days, 5, 2)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), dpi=140)
    for ax, series, title in (
        (axes[0], idle, "完全不互动（每天衰减）"),
        (axes[1], active, "每天摸头 5 次 + 对话 2 轮"),
    ):
        ax.plot(series["day"], series["affinity"], label="好感", lw=2.2, color="#6b7fd7")
        ax.plot(series["day"], series["mood"], label="心情", lw=1.4, color="#d78a6b")
        ax.plot(series["day"], series["energy"], label="精力", lw=1.4, color="#6bc79a")
        ax.plot(series["day"], series["patience"], label="耐心", lw=1.4, color="#c76b9a")
        for y in (20, 50, 75):
            ax.axhline(y, ls=":", lw=0.8, color="#999")
        ax.set_title(title)
        ax.set_xlabel("天")
        ax.set_ylim(0, 105)
        ax.grid(alpha=0.25)
    axes[0].legend(loc="lower right", fontsize=8)
    fig.suptitle("啵酱的关系数值模拟（与固件同一套公式）", fontsize=12)
    fig.tight_layout()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    fig.savefig(args.out)
    print("wrote", args.out)

    print(f"\n{'天':>3} {'好感':>5} {'阶段':>5} {'心情':>5} {'精力':>5} {'耐心':>5}")
    for d in range(0, args.days + 1, max(1, args.days // 10)):
        i = min(d, len(idle["day"]) - 1)
        a = idle["affinity"][i]
        stage = "陌生" if a < 20 else "眼熟" if a < 50 else "熟络" if a < 75 else "自己人"
        print(f"{idle['day'][i]:>3} {a:>5} {stage:>5} {idle['mood'][i]:>5} "
              f"{idle['energy'][i]:>5} {idle['patience'][i]:>5}")


if __name__ == "__main__":
    main()
