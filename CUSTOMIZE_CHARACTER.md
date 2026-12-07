# 换形象 / 换角色

整个桌宠的外观就是 `overlay/main/assets/character/emoji/` 里的 PNG。
**文件名 = 服务端下发的情绪名**，固件按名字找图，找不到就退回默认表情。

## 1. 现状

- 20 张手绘表情 + 17 个同义名（`happy`/`smile` 用「平常」那张、`joy`/`laugh` 用「大笑」、`sad` 用「哭」等），共 37 个文件
- 每张 360×360，PNG8 + tRNS（透明索引），单张约 40 KB，整套不到 1 MB
- 源文件是那张 5×4 的表情表：`overlay/main/assets/character/source_sheet.png`

## 2. 三种换法

### A. 只改某几个表情

准备一张**透明背景**的 PNG（建议 900px 以上、正方形），覆盖同名文件即可：

```bash
overlay/main/assets/character/emoji/angry.png   ← 换成你的图
```

然后提交，CI 会自动重编固件。

### B. 换一整张表情表（推荐，和现在这套一样）

1. 画一张 **5 列 × 4 行**、白底或透明底的表情表（角色居中、每格约 280×280）。
2. 覆盖 `overlay/main/assets/character/source_sheet.png`。
3. 重新切图：

```bash
python -m pip install pillow numpy scipy
python overlay/tools/slice_sheet.py overlay/main/assets/character/source_sheet.png overlay/main/assets/character/emoji
python overlay/tools/sheet_preview.py overlay/main/assets/character/emoji overlay/main/assets/character/preview.png
```

切图脚本会做三件事：按连通域把每个角色分到最近的格子里（不会把邻居的气泡/帽子带进来）、
统一缩放（所有角色一样大）、转成 PNG8 压缩（体积只有 RGBA 的 1/4）。

格子的顺序就是文件名顺序，改 `PANELS` 列表即可调整对应关系：

```
neutral   sleepy   embarrassed  surprised  confused
silly     thinking laughing     relaxed    shocked
cool      angry    funny        crying     confident
bored     pout     delicious    loving     sleeping
```

### C. 增加新的情绪名

服务端如果下发 `smug` 而目录里没有 `smug.png`，就会退回默认表情。
复制一张现有图改成同名即可（现在的 `happy.png`、`sad.png` 就是这么来的）。

## 3. 尺寸与体积规则

- 正方形，360×360 最合适（屏幕 480×480，留边刚好）
- 必须透明背景，不要用 JPG
- assets 分区只有 8 MB，还要放字体和唤醒词模型；整套表情控制在 2 MB 以内比较安全
- 单张超过 120 KB 就用 PNG8（脚本默认已经做了）

## 4. 更换后怎么生效

推送到 `main` → Actions 自动编译 → 新 Release。
朋友那边 `python tools/flash_ciel.py` 会拿最新固件，重烧一次即可。

## 5. 版权提醒

《黑执事》/ 夏尔·凡多姆海威 是枢梁与 Square Enix 的版权角色。
本仓库里的 Q 版形象为**自绘同人作品**，仅用于私人礼物与学习交流：
**不得商用、不得售卖、不得用于应用商店或需要付费的产品**。二次分发请保留本说明。
