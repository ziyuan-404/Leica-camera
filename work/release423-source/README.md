# Leica camera 0.423 源码快照

本目录保存 0.423 冻结 App 源码、品牌资源、模块文本与 13 套 Camera ABI 配置。0.423 在增强页为新拍 M10R 显示原厂 LEICA M10R 图标，包含 0.421 的拍后性能与 OTA 适配，以及 0.422 的 M10R 主摄增强偏黄校正。

[0.423 实机验收](docs/RELEASE_0423_M10R_EDITOR_LABEL_20261111.md)记录 17 Pro 上的图标、M9 对照及 V1 成片。[0.421](docs/RELEASE_0421_CAMERA_ABI_20261111.md)和[0.422](docs/RELEASE_0422_M10R_WARM_20261111.md)分别记录性能和固件兼容边界、色彩验证。冷机首张仍可能掉帧。

- `app-src/` 与 `module-source/` 保存 0.423 发布输入中的源码、脚本和文本配置。
- `build-recipes/` 保留实际配方。配方和 `tests/` 保留原工程的路径及固定输入假设，须结合 18pm_camera 的冻结 0.422 App、模块和 ZIP、旧构建助手、Android SDK/JDK、外部资源及签名环境使用。
- `SOURCE_MANIFEST.json` 列出迁移文件、发布摘要与来源。 `EXCLUDED_ASSETS.json` 列出需在原工程提供的 APK、原生库、模型、载荷、签名产物与原厂衍生资源包及对应 SHA-256。

本快照用于源码维护和追溯。独立重建依赖原工程输入，实拍照片和私钥留在原工程。
