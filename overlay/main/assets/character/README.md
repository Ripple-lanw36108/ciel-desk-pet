# 角色资源（啵酱 / Ciel）

这个目录是桌宠的「脸」。

- `emoji/`：37 张 360×360 透明 PNG（20 张手绘 + 17 个同义名），文件名就是固件收到的情绪名
- `preview.png`：20 张表情的拼图预览
- `source_sheet.png`：5×4 的原始手绘表情表，改图后可用 `tools/slice_sheet.py` 重新切

固件在 `SetEmotion(name)` 时按名字查这张表；名字对不上就显示默认表情。
新增/替换图片后需要重新编译固件，图片会被打进 `assets` 分区。

完整说明见仓库根目录的 [`CUSTOMIZE_CHARACTER.md`](../../../CUSTOMIZE_CHARACTER.md)。
