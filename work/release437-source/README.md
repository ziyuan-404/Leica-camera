# Leica camera 0.437 源码快照

本目录是已交付 0.437 的源码归档。`app-src/` 是冻结 App 文本源码与小型品牌资源，`module-source/` 包含完整模块文本、脚本和 16 个 profile 的文本配置与摘要；未复制 APK、SO、模型、原厂派生资源包、固件、策略 tar、签名证明或私钥。`build-recipes/generated/MomentLicenseKey.java` 仅是完整性验签公钥，不包含私钥或激活功能。

`build-recipes/` 保存本版及主要历史构建配方、签名/封包帮助代码、本版 AWB 策略条目生成器及其依赖和收据；`tests/` 包含长焦、资源恢复、安装诊断及专业录像倍率测试代码。配方和测试忠实保留原工作区绝对路径，依赖原工程的 0.436 冻结输入、Android SDK/JDK、Xposed API、原厂素材和本机签名环境；该源码快照不能单独编译刷机包。两份现有 protobuf 帮助文件在本仓库 `work/18pro-to-17pro-ksu/src/leica-moment-nezha28/`。

本版实验只调整小米 17 OS4.0.6 长焦策略和指定专业录像倍率表，色彩方向、实际调用和录像视角没有实机验收；stock-view 改动只增强诊断。完整边界见 `docs/RELEASE_0437_PUDDING_TELE_VIDEO_20261114.md`。0.436 的长焦增强实验、安装/资源恢复及其局限亦保留。

`SOURCE_MANIFEST.json` 记录每一迁移文件的来源、大小与 SHA-256；`EXCLUDED_ASSETS.json` 记录有意排除的素材、二进制和发布 ZIP。运行 `python3 verify_snapshot.py` 可核对快照文件及未意外包含二进制；不能代替 Android 实机测试。
