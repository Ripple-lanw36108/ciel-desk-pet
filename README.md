# 啵酱桌宠 · Ciel Desk Pet

> 送给朋友的桌面小精灵：**微雪 Waveshare ESP32-S3-Touch-AMOLED-2.16** 上的「夏尔·凡多姆海威」同人 Q 版桌宠。
> 会说话、会换表情、会毒舌，屏幕上是他的脸。

| 你要做什么 | 看哪里 |
| --- | --- |
| 让 AI 帮你装好 | **[INSTALL_FOR_AI.md](INSTALL_FOR_AI.md)** ← 给 AI 读的执行手册 |
| 自己动手装 | 同上，第 2～5 步 |
| 第一次烧录、怕烧坏 | **[FIRST_FLASH.md](FIRST_FLASH.md)** ← 烧不坏的原因、备份回滚、急救 |
| 换角色 / 换画风 | [CUSTOMIZE_CHARACTER.md](CUSTOMIZE_CHARACTER.md) |
| 让他说话像夏尔 | [PERSONA_CIEL.md](PERSONA_CIEL.md) ｜ 音色：[VOICE.md](VOICE.md) ｜ 克隆音色（私用）：[VOICE_CLONE.md](VOICE_CLONE.md) ｜ 试听：[VOICE_AUDITION.md](VOICE_AUDITION.md) ｜ 语录：[QUOTES_CIEL.md](QUOTES_CIEL.md) ｜ 上线前先测：[PERSONA_TEST.md](PERSONA_TEST.md) |
| 自己编译 | 见下方「构建」 |

**只认这一块板**：Waveshare ESP32-S3-Touch-AMOLED-2.16
2.16" 480×480 AMOLED · ESP32-S3R8 · 16MB Flash · ES8311+ES7210 音频 · AXP2101 电源 · CST9217 触摸 · 板载电池接口。

![屏幕效果](overlay/main/assets/character/mock_screen.png)

![表情一览](overlay/main/assets/character/preview.png)

## 这是什么

固件本体是 [78/xiaozhi-esp32](https://github.com/78/xiaozhi-esp32)（MIT，ESP32-S3 语音助手固件，支持这块板）。
本仓库不复制上游代码，只放**叠加层**（`overlay/`）：35 张角色表情 + 两处小改动，CI 会把它们叠到上游指定 commit 上再编译。

```
overlay/
├── main/assets/character/        # 37 张 360×360 透明 PNG（文件名 = 情绪名）+ 预览图 + 源表情表
├── main/CMakeLists.txt           # +4 行：默认表情集合指向上面的目录
├── scripts/build_default_assets.py  # +5 行：让打包脚本接受目录路径
└── tools/                        # 表情表切图 / 预览 / 校验脚本
apply_overlay.py                  # 把 overlay 覆盖到上游源码树
```

上游版本固定为 `64fce182127080bcb7854c13206dc37a60ccd217`（2026-12-03）。

## 看得见的关系

- **长按 BOOT 3 秒**：屏幕弹出关系面板 ——`好感 62 · 熟络 · 认识 9 天 / 心情 一般 · 记忆 7 张`
- **待机表情由数值决定**：精力低→困、心情差→难过、好感低→冷淡、好感高→亲近、三天没理他→无聊
- 说话/聆听期间不会覆盖云端下发的表情，只在他安静待机时每分钟刷新一次

## 固件里的 MCP 工具

| 工具 | 作用 |
| --- | --- |
| `self.pet.get_relation` | 返回四要素锚点（称呼/句长/主动性/语气）+ 五维数值 |
| `self.pet.touch_head` | 摸头（好感+1，每天最多 5 次） |
| `self.pet.recall_memory` | 翻记忆卡（最多 20 条，关键词检索） |
| `self.pet.remember_memory` | 顺手写入记忆卡（不问、不宣布，60 字以内） |
| `self.pet.forget_memory` | 忘掉指定记忆 |
| `self.pet.list_memory` | 列出全部记忆卡 |
| `self.pet.consolidate_memory` | 记忆合并：旧碎片压成一条摘要 |
| `self.pet.export_memory` | 导出记忆（Base64，串口日志带 MEM_EXPORT: 前缀） |
| `self.pet.import_memory` | 导入记忆（覆盖前自动快照） |
| `self.pet.restore_memory_backup` | 还原导入前的快照 |

## 语音（唤醒 / 打断 / 音量 / 音色）

| 能力 | 默认 | 怎么改 |
| --- | --- | --- |
| **唤醒词** | 「你好，小智」 | Actions 手动触发时选 `hiesp` 或 `disabled` |
| **打断（回声消除）** | 关 | 手动触发时 `aec_mode: device`，开启后可以在他说话时直接打断；代价是可能影响音质 |
| **音量** | 70 | 直接说「大声点 / 小声点」，模型会调 `self.audio_speaker.set_volume` |
| **监听表情** | 有 | 开始听你说话时，屏幕会切成"在听"的表情 |
| **音色** | 平台默认 | 在 xiaozhi.me 里选**少年音 / 清冷少年**，语速调慢一档 |

> 想要真正接近坂本真绫的音色，得自建 TTS（Fish Audio / GPT-SoVITS 声音克隆）——
> 官方平台只能从它提供的音色里挑。

手动构建：仓库 Actions → Build Ciel Firmware → Run workflow，勾选参数即可。

## 主动开口（条件式）

他不会没话找话，只在三种时候主动弹提示 + 出声（每天最多一次）：

| 条件 | 他说 | 表情 |
| --- | --- | --- |
| 三天以上没互动 | 还知道回来。 | 无聊 |
| 23:00–02:00 还醒着 | 这么晚了，还不睡。 | 困 |
| 白天六小时没理 | 水凉了。 | 冷淡/无聊 |

提醒会记录在 `get_relation` 的 `nudge` 字段里，下次对话时他会**顺着这句话开口**，而不是重新打招呼。

## 桌面原型（不用板子）

desktop/ciel_desktop.html 是一个单文件网页：480×480 的屏幕、20 张表情、五维数值、记忆卡、关系面板，
逻辑与固件同构。双击用浏览器打开即可。

- 点屏幕 = 摸头；长按 = 关系面板
- 输入框可以「聊天」：接 LLM（DeepSeek 等 OpenAI 兼容接口，经 llm_proxy.py 转发）时用同一份人设与工具；不接则用本地规则
- 「快进 1 小时 / 1 天」推进世界时间，衰减与阶段随之变化
- 「发生一件事」触发**世界线事件**：8 条因果链（开膛手、红夫人、印度王子、白蔷薇、猫、红茶、棋局、布丁），
  每链 3 步；隔 8 小时才可能自然发生，优先推进旧链；**你提到相关话题时会推进到下一步**，最近的 5 条会进 system，更早的可用 
ecall_events 检索

## 人设基准测试

同一段 30 轮对话，分别用「无记忆 / 全历史 / 只有记忆卡」三种配置跑一遍，
输出平均字数、OOC 次数、棋局比喻次数、复读、记忆命中：

```bash
export OPENAI_API_KEY=sk-...
export MODEL=gpt-4o-mini
python tools/persona_bench.py --out bench.md
python tools/persona_bench.py --dry-run   # 不联网，只验证脚本
```

## 设计参考

我们的关系数值、记忆分层、人设防漂移都参考了这几个开源项目的做法：
[REFERENCES.md](REFERENCES.md)（eros-engine 的六轴模型、MemMe 的本地记忆、baseline 的一致性测试、memvid 的单文件记忆、ProactiveAgent 的主动性）。

## 关系数值（离线可验证）

固件把"好感 / 心情 / 精力 / 信任 / 耐心"存在 NVS，按时间惰性衰减。
没有板子时用模拟器验证节奏：

```bash
python -m pip install matplotlib
python tools/sim_pet_state.py --days 30
# 生成 art/relation_curves.png，并打印每 3 天的数值
```

## 构建

推送到 `main` 会自动触发 [Actions](.github/workflows/build.yml)：
拉上游 → 叠加角色资源 → 用 `espressif/idf:release-v6.1` 编译 → 发布 Release（`merged-binary.bin`）。

本地编译需要 ESP-IDF v6.1：

```bash
git clone https://github.com/78/xiaozhi-esp32.git upstream
python apply_overlay.py upstream
cd upstream && source $IDF_PATH/export.sh
python scripts/build.py waveshare/esp32-s3-touch-amoled-2.16 --name esp32-s3-touch-amoled-2.16
```

## 版权

- 固件与框架：MIT，版权归 [78/xiaozhi-esp32](https://github.com/78/xiaozhi-esp32) 及其贡献者，见 [NOTICE.md](NOTICE.md)。
- 夏尔·凡多姆海威 / 黑执事：版权归枢梁与 Square Enix。本仓库的 Q 版形象为原创同人绘制，**仅限私人礼物与学习交流，禁止商用**。
