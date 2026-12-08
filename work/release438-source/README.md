# Leica Camera 0.438

## Build 470 · 新版相册的徕卡水印

Build 309 的现代和旧版 LSPosed 声明都只推荐相机 `com.android.camera` 与小米相册编辑器 `com.miui.mediaeditor`。相册 5.4.3.12-1116-cn 仍调用编辑器 2.10.43.1.4。

进入“相册 → 编辑 → 水印 → 徕卡”，与当前照片兼容的六款相机模板按 111、88、89、90、92、91 排列在此分类前面。云端刷新时按分类内编号合并，优先使用可用的本地模板。17 Pro Max 已逐一切换预览，第六款已另存并回读确认。

[Build 470 构建入口](../../tools/build_438_editor_watermarks.py) 以已签名的 Build 468 为基包。[变焦实验构建入口](experiments/zoom/build_zoom_test.py) 支持 `--build 464` 与 `--build 465`，Build 464 的机型读取逻辑从其安装包还原。两版各 309 个 Smali 类已与原包比对。原安装包、Build 465 源码快照和构建基包保存在 [实验归档](experiments/packages)，使用 Git LFS。变焦实验保留为独立构建。

## Build 469 · 相册编辑水印

相册编辑器 2.10.43.1.4 从自身 APK 补齐徕卡模板 111、88、89、90、92、91，使用原厂预览及合成路径。离线菜单和云端合并都按模板编号去重。已完成素材、加载接口和菜单回放检查，照片预览及保存待实机验收。

Build 469 的构建入口见本地提交 `de670b6`。

## Build 468 · 小米 17 Max 调色盘测试

- 目标是小米 17 Max 国行 `2605EPN8EC`（`byron`），系统 `OS4.0.5.0.XAFCNXM`，原厂相机 `6.7.000500.0`。安装与启动都核对设备、固件、相机核心和正在使用的相机 APK。
- 原厂相机的 11 个 DEX 与 Build 467 的相机逐字节一致。测试入口只为该原厂 APK 启用拍照调色盘，仅安装适配器，无需 Device Faker。
- 17 Max 使用 S5KHP9 主摄与 IMX882 长焦。CHI 标签表从现有参考的 291 段变成 300 段，相机核心、元数据和算法库指纹均不同。徕卡一瞬和二瞬需要单独完成原生适配。
- [Build 468 构建入口](../../tools/build_438_byron_stock.py) 接收 `--stock-apk` 与 `--odm`，以已签名的 Build 467 ZIP 为基包。17 Max 实机拍摄待验收。

## Build 467 · M10R 二瞬校色

Build 467 基于 Build 466 调色盘预览版。它包含四机型预览限流、适配器的调色盘改动，以及 17 Pro Max HyperOS 4.0.8 的 M10R 二瞬导出校色。两组原图已完成离线颜色回放，修复后的二瞬导出仍待手机验收。

- `app-src/` 保存 0.438 的适配器 Java 改动。未列出的 Java 源码继承 [0.437 源码快照](../release437-source/README.md)。
- `module-source/` 保存 0.438 相对 0.437 基线有改动的文本脚本和配置。Build 468 的构建入口会从 Build 467 包中保留旧机型的载荷。
- [Build 467 构建入口](../../tools/build_438_m10r_color.py) 以已签名的 Build 466 ZIP 为输入，需要原工作区的 Android SDK、适配器编译依赖和签名材料。

固件、专有 APK、原生载荷、安装 ZIP 和签名材料保存在本地构建目录及工作区。
