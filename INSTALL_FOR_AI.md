# 啵酱桌宠 · 给 AI 的安装手册

> **给 AI agent 的说明**：这是一个完整可执行的安装流程。请按顺序执行，每步验证结果再继续。
> 不要跳过「人工确认」标记的步骤——那几步需要人类插线和扫码。
> 目标硬件：**Waveshare ESP32-S3-Touch-AMOLED-2.16**（2.16 英寸 AMOLED 圆角方屏，ESP32-S3，16MB Flash，带锂电池）。
> 换别的板子必须改固件，本仓库的固件只认这一块。

---

## 0. 一句话概览

烧一个预编译固件到板子 → 板子配 Wi-Fi → 在 xiaozhi.me 绑定设备 → 粘贴啵酱人格提示词。
固件里已经内置了**啵酱的表情图**（开心、生气、困、害羞……共 20 种），开机就是他的脸。

---

## 1. 准备（AI 可自动完成）

需要：Python 3.9+、一根**能传数据**的 USB-C 线、板子。

```bash
python -m pip install "esptool==4.8.1" pyserial
```

验证：

```bash
python -m esptool version    # 应输出 4.8.1
```

## 2. 拿到固件（AI 可自动完成）

两种方式，任选其一：

**A. 从 Release 下载（推荐，最省事）**

在仓库的 Releases 页面下载最新的 `merged-binary.bin`，放到仓库的 `firmware/` 目录。
也可以让脚本自己下：

```bash
python tools/flash_ciel.py --download
```

**B. 自己编译**（需要 ESP-IDF v6.1，约 20 分钟）

```bash
git clone https://github.com/78/xiaozhi-esp32.git upstream
python apply_overlay.py upstream
cd upstream
source $IDF_PATH/export.sh          # 需要 ESP-IDF v6.1
python scripts/build.py waveshare/esp32-s3-touch-amoled-2.16 --name esp32-s3-touch-amoled-2.16
# 产物：upstream/build/merged-binary.bin
```

## 3. 烧录（AI 可执行，需要人类插线）

> 第一次烧录前，脚本会自动把板子的整片 flash 备份成 `factory-backup.bin`（16 MB）。
> 想退回原厂状态：`python tools/flash_ciel.py --restore factory-backup.bin`。
> ESP32 的 ROM bootloader 是出厂固化的，固件写坏了也能按住 BOOT 重新进下载模式，烧不坏。

1. 用 USB-C 线把板子连到电脑。**人工确认**：屏幕是否亮起/电脑是否出现新串口。
2. 运行：

```bash
python tools/flash_ciel.py
```

脚本会自动找串口、检查 esptool、从 0x0 写入整个 `merged-binary.bin`。

失败时按顺序排查（脚本也会提示）：

- 串口被占用 → 关掉串口监视器、Arduino IDE、其他烧录窗口
- 线只能充电 → 换一根数据线
- 没进下载模式 → **按住 BOOT 键 → 按一下 RESET → 松开 BOOT**，再跑一次
- Windows 不认串口 → 装 CP210x / CH343 驱动（板子用的是原生 USB + CH343 两种版本，看丝印）

烧录成功后板子自动重启，屏幕出现啵酱的脸。

## 4. 联网 + 绑定（必须人类操作）

1. 板子首次开机会进入配网模式（屏幕提示热点名，形如 `Xiaozhi-xxxx`）。
   **人工确认**：用手机连这个热点，按屏幕提示选家里的 Wi-Fi 并输密码。
2. 联网后屏幕显示一个 **6 位验证码**。
3. 打开 <https://xiaozhi.me>，注册/登录 → 「添加设备」→ 输入验证码。
   **人工确认**：设备出现在账号下，屏幕状态变成「待命」。
4. 按一下板子上的 BOOT 键说话，松手发送；或直接喊唤醒词（默认「你好，小智」）。

> 免费额度够日常聊天；额度用完可在 xiaozhi.me 充值，或改用自建服务端（见文末）。

## 5. 让人格变成「啵酱」（必须人类操作，1 分钟）

打开 <https://xiaozhi.me> → 你的设备 → 「角色设定 / 人设」→ 把 **`PERSONA_CIEL.md`** 里
「一、身份」到「六、示例」之间的内容整段粘进去，保存；开场白用文末那句。
音色建议选**少年音 / 清冷少年**（不同账号可选的音色名不一样，挑最接近的）。

保存后按一下 BOOT 键试一句「你是谁」，应该回答「哼，我是夏尔·凡多姆海威……」这种语气。

## 6. 验收清单

- [ ] 屏幕显示啵酱的脸，不是默认机器人图标
- [ ] 说话时表情会变（开心 → 笑眼，生气 → 皱眉）
- [ ] 唤醒词能唤醒，回答语气是傲娇少爷
- [ ] 断网重连后仍正常（Wi-Fi 掉了会自动重连）

---

## 附：常见问题

| 现象 | 原因 / 处理 |
| --- | --- |
| 屏幕全黑但串口有日志 | 亮度被调低或屏幕排线松；按 BOOT 唤醒，或重新插排线 |
| 一直显示配网二维码/热点 | 没连上 Wi-Fi，重新走第 4 步 |
| 说话没反应 | 麦克风被静音（点屏幕右上角），或 xiaozhi.me 额度用完 |
| 表情不跟着变 | 服务端只发固定几种情绪；仓库里已覆盖 20 种常见名字，缺的会退回默认表情 |
| 想换成别的角色 | 见 `CUSTOMIZE_CHARACTER.md`，改图 + 重新编译 |

## 附：想完全自建后端

`xiaozhi-esp32` 支持 WebSocket / MQTT+UDP 协议，可对接
[xiaozhi-esp32-server](https://github.com/xinnan-tech/xiaozhi-esp32-server)，
用任意 OpenAI 兼容接口（DeepSeek、OpenAI、通义等）当大脑，人设写在服务端的 agent 配置里。
代价：需要一台 24 小时在线的机器，部署比官方服务麻烦。
