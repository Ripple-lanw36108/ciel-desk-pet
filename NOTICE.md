# NOTICE

## 上游

本仓库的固件、语音链路、显示框架、MCP 协议等全部来自
[78/xiaozhi-esp32](https://github.com/78/xiaozhi-esp32)，遵循 MIT License
（见 `LICENSE`）。本项目只在此基础上：

1. 在 `main/CMakeLists.txt` 中加 4 行，把默认表情集合指向仓库内的角色资源；
2. 在 `scripts/build_default_assets.py` 中加 5 行，让构建脚本接受目录路径；
3. 新增 `main/assets/character/`（角色表情）、`tools/`（生成/烧录脚本）、
   文档与一个只编译目标板型的 GitHub Actions workflow。

上游更新后可以直接合并，冲突点就是上面两处。

## 角色

「夏尔·凡多姆海威 / Ciel Phantomhive」出自枢梁的漫画《黑执事》（Black Butler），
版权归枢梁与 Square Enix 所有。

`main/assets/character/` 里的 Q 版形象是本仓库**原创绘制**的同人作品，不是官方素材，
仅用于私人礼物与学习交流：**不得商用、不得售卖、不得用于应用商店或需要付费的产品**。
如果二次分发，请保留本说明。
