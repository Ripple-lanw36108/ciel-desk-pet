# 换形象 / 换角色

整个桌宠的外观就是 `overlay/main/assets/character/emoji/` 里的 35 张透明 PNG。
**文件名 = 服务端下发的情绪名**，固件按名字找图，找不到就退回默认表情。

## 1. 目录约定

```
overlay/main/assets/character/emoji/
├── neutral.png      # 待命
├── happy.png        # 开心（笑眼）
├── angry.png        # 生气
├── sad.png          # 难过
├── sleepy.png       # 困
├── shy.png          # 害羞（embarrassed 的别名）
└── ...              # 共 35 个名字，见文件列表
```

- 尺寸：**正方形**，建议 360×360（屏幕 480×480，留边刚好）
- 格式：PNG，**必须带透明通道**（背景透明，屏幕底色才会露出来）
- 单张控制在 120 KB 以内：assets 分区只有 8 MB，还要放字体和唤醒词模型
- 不要用 JPG：会丢掉透明背景，变成方块

## 2. 最省事的换法（画好的图直接替换）

1. 准备一张角色立绘/头像，抠成透明背景，裁成正方形，导出 360×360 PNG。
2. 覆盖 `overlay/main/assets/character/emoji/neutral.png`（想全部换就把同类表情都覆盖）。
3. 重新编译（见 `INSTALL_FOR_AI.md` 第 2 步 B），产物 `build/merged-binary.bin` 里就带新图。

> 只改图不用改任何代码：构建脚本 `scripts/build_default_assets.py` 会把
> `--emoji_collection` 指向这个目录（`main/CMakeLists.txt` 里加了 3 行判断）。

## 3. 用代码生成一套表情（本仓库默认的啵酱就是这么来的）

`tools/gen_character.py` 用 Pillow 程序化绘制整套表情，改参数即可换配色/发型/服装：

```bash
python -m pip install pillow
python overlay/tools/gen_character.py
# 同时生成主目录下的预览图 preview_emotions.png
```

可调的地方都集中在文件顶部：

- 调色板：`HAIR_MD`、`SKIN`、`EYE_IRIS`、`COAT` ……
- 表情表：`EMOTIONS`，每个表情由 `eye_r` / `brow` / `mouth` / `blush` / `extras` 组合
- 五官位置：`draw_eye` 的 `cx, cy`、`draw_mouth` 的坐标

## 4. 增加新的情绪名

服务端如果下发 `proud` 这样的名字，而目录里没有 `proud.png`，就会退回默认表情。
补一张同名 PNG 即可；也可以复制现有图做别名（仓库里 `anger.png`、`laugh.png` 就是这么来的）。

## 5. 想连版式一起改（进阶）

- 想全屏显示角色：改 `main/display/lcd_display.cc` 里 `emoji_image_` 的尺寸/对齐
- 想让它眨眼/摇摆：把 PNG 换成同名的 GIF（LVGL 的 GIF 解码已在固件里），注意体积
- 想做多套皮肤：把 `emoji/` 拆成 `emoji/ciel/`、`emoji/other/`，切换 `main/CMakeLists.txt` 里指向的目录

## 6. 版权提醒

《黑执事》/ 夏尔·凡多姆海威 是枢梁与 Square Enix 的版权角色。
本仓库里的形象是**原创绘制的同人 Q 版**，只用于私人礼物，不要商用、不要上传到应用商店或售卖。
如果你换成官方图或别人的同人图，风险由使用者承担。
