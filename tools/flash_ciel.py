#!/usr/bin/env python3
"""One-command flasher for the 啵酱 (Ciel) desk pet.

Board: Waveshare ESP32-S3-Touch-AMOLED-2.16 (ESP32-S3, 16 MB flash, 480x480 AMOLED)

Usage (Windows / macOS / Linux):
    python tools/flash_ciel.py                  # auto-detect port, use firmware/merged-binary.bin
    python tools/flash_ciel.py --port COM5
    python tools/flash_ciel.py --bin path/to/merged-binary.bin
    python tools/flash_ciel.py --download       # pull the newest release asset first
    python tools/flash_ciel.py --erase          # full chip erase before writing

Exit codes: 0 ok, 2 usage/inputs, 3 no serial port, 4 flash failed.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

CHIP = "esp32s3"
BAUD = "460800"
FLASH_ADDR = "0x0"
DEFAULT_BIN = os.path.join("firmware", "merged-binary.bin")


def die(msg: str, code: int = 2) -> None:
    print(f"[x] {msg}")
    raise SystemExit(code)


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    print("    $ " + " ".join(cmd))
    return subprocess.run(cmd, text=True, check=check)


def esptool_cmd() -> list[str]:
    """Return the prefix used to invoke esptool, or exit with instructions."""
    for prefix in ([sys.executable, "-m", "esptool"], ["esptool.py"], ["esptool"]):
        try:
            probe = subprocess.run(prefix + ["version"], capture_output=True, text=True)
        except FileNotFoundError:
            continue
        if probe.returncode == 0:
            version = (probe.stdout + probe.stderr).strip().splitlines()[0]
            print(f"[i] esptool: {version}")
            if version.startswith("esptool v5") or version.startswith("5."):
                die(
                    "检测到 esptool 5.x，本脚本按 4.x 的命令格式编写。\n"
                    "    请先执行: python -m pip install 'esptool==4.8.1'",
                    2,
                )
            return prefix
    die(
        "没有找到 esptool。请先安装：\n"
        "    python -m pip install 'esptool==4.8.1'",
        2,
    )
    raise AssertionError  # unreachable


def find_port() -> str:
    try:
        from serial.tools import list_ports
    except ImportError:
        die("缺少 pyserial（esptool 通常会一起装好）。执行: python -m pip install pyserial", 2)
        raise AssertionError
    ports = list(list_ports.comports())
    # Prefer the ESP32-S3 native USB / CP210x / CH343 bridges.
    for p in ports:
        blob = f"{p.device} {p.description} {p.hwid}".lower()
        if any(k in blob for k in ("303a", "espressif", "cp210", "ch340", "ch343", "usb jtag", "usb serial")):
            print(f"[i] 自动选择串口: {p.device} ({p.description})")
            return p.device
    if len(ports) == 1:
        print(f"[i] 只有一个串口，使用: {ports[0].device}")
        return ports[0].device
    listing = "\n".join(f"    {p.device}\t{p.description}" for p in ports) or "    (没有发现任何串口)"
    die(f"无法自动判断串口，请用 --port 指定。当前串口：\n{listing}", 3)
    raise AssertionError


def download_latest(dest: str) -> str:
    import json
    import urllib.request

    repo = os.environ.get("CIEL_REPO") or read_repo_slug()
    api = f"https://api.github.com/repos/{repo}/releases/latest"
    print(f"[i] 查询最新 release: {api}")
    req = urllib.request.Request(api, headers={"User-Agent": "ciel-flasher"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    assets = [a for a in data.get("assets", []) if a["name"].endswith(".bin")]
    if not assets:
        die(f"release {data.get('tag_name')} 里没有 .bin 固件", 2)
    asset = assets[0]
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    print(f"[i] 下载 {asset['name']} ({asset['size'] // 1024} KB)")
    req = urllib.request.Request(asset["browser_download_url"], headers={"User-Agent": "ciel-flasher"})
    with urllib.request.urlopen(req, timeout=300) as r, open(dest, "wb") as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
    print(f"[i] 已保存到 {dest}")
    return dest


def read_repo_slug() -> str:
    """Read owner/repo from .git/config so forks work without editing this file."""
    cfg = os.path.join(".git", "config")
    if os.path.exists(cfg):
        text = open(cfg, encoding="utf-8", errors="ignore").read()
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("url = ") and "github.com" in line:
                url = line.split("=", 1)[1].strip().removesuffix(".git")
                parts = url.rstrip("/").split("/")
                return f"{parts[-2]}/{parts[-1]}"
    die("无法确定 GitHub 仓库地址，请先设置环境变量 CIEL_REPO=owner/repo", 2)
    raise AssertionError


def backup_flash(port: str, tool: list[str], path: str) -> None:
    print("[i] 先备份板子当前的整片 flash（16 MB，约 1-3 分钟）。")
    print("    以后想退回原厂状态，就用 --restore 把它写回去。")
    result = run(tool + ["--chip", CHIP, "-p", port, "-b", "460800",
                         "read_flash", "0x0", "0x1000000", path], check=False)
    if result.returncode != 0:
        die(
            "备份失败，先不烧录更稳妥。可能是没进下载模式：\n"
            "    按住 BOOT → 点一下 RESET → 松开 BOOT，再重试；\n"
            "    或者加 --no-backup 跳过备份（不推荐）。",
            4,
        )
    print(f"[ok] 备份已保存: {path} ({os.path.getsize(path) // 1024} KB)")


def main() -> None:
    ap = argparse.ArgumentParser(description="Flash the Ciel desk-pet firmware")
    ap.add_argument("--bin", default=DEFAULT_BIN, help=f"firmware file (default: {DEFAULT_BIN})")
    ap.add_argument("--port", help="serial port, e.g. COM5 or /dev/ttyACM0")
    ap.add_argument("--baud", default=BAUD, help=f"baud rate (default: {BAUD})")
    ap.add_argument("--download", action="store_true", help="download the newest release firmware first")
    ap.add_argument("--erase", action="store_true", help="erase the whole flash before writing")
    ap.add_argument("--no-backup", action="store_true",
                    help="skip the one-time factory firmware backup")
    ap.add_argument("--restore", metavar="FILE",
                    help="write a previously saved full-flash backup back to the board")
    args = ap.parse_args()

    # restore does not need a firmware file at all
    if args.restore:
        if not os.path.exists(args.restore):
            die(f"找不到备份文件: {args.restore}", 2)
        port = args.port or find_port()
        tool = esptool_cmd()
        print(f"[i] 正在把 {args.restore} 写回板子 ...")
        run(tool + ["--chip", CHIP, "-p", port, "-b", "460800",
                    "write_flash", "-z", "0x0", args.restore])
        print("[ok] 已恢复原厂固件，设备会自动重启。")
        return

    binary = args.bin
    if args.download or not os.path.exists(binary):
        binary = download_latest(binary)
    if not os.path.exists(binary):
        die(f"找不到固件文件: {binary}", 2)
    size = os.path.getsize(binary)
    print(f"[i] 固件: {binary} ({size // 1024} KB)")
    if size < 500 * 1024:
        die("固件文件太小，可能不是 merged-binary.bin", 2)

    port = args.port or find_port()
    tool = esptool_cmd()

    backup_path = "factory-backup.bin"
    if not args.no_backup and not os.path.exists(backup_path):
        backup_flash(port, tool, backup_path)
    elif os.path.exists(backup_path):
        print(f"[i] 已有备份 {backup_path}，跳过备份（想重做请先删掉它）")

    if args.erase:
        print("[i] 正在擦除整片 flash ...")
        run(tool + ["--chip", CHIP, "-p", port, "erase_flash"])

    print("[i] 开始烧录（设备需用 USB 连接，若失败请按住 BOOT 再点 RESET 进入下载模式）...")
    result = run(
        tool
        + [
            "--chip", CHIP,
            "-p", port,
            "-b", str(args.baud),
            "--before", "default_reset",
            "--after", "hard_reset",
            "write_flash",
            "-z",
            FLASH_ADDR,
            binary,
        ],
        check=False,
    )
    if result.returncode != 0:
        die(
            "烧录失败。常见原因：\n"
            "  1) 串口被别的软件占用（关闭串口监视器/其他烧录工具）\n"
            "  2) 线材只能充电不能传数据\n"
            "  3) 未进入下载模式：按住 BOOT 键 → 点一下 RESET → 松开 BOOT，再重试",
            4,
        )
    print("\n[ok] 烧录完成，设备会自动重启。")
    print("     首次开机会出现配网热点，按屏幕提示连 Wi-Fi，然后在 xiaozhi.me 输入屏幕验证码绑定。")


if __name__ == "__main__":
    main()
