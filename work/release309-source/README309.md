# Leica camera 0.309 完整版源码快照

来源为 `/Volumes/d/18pm_camera/work/rawguard309-20261026/` 冻结的正式309测试版，包含完整 `app-src309`（含品牌图标资源）、模块脚本、全部12个精确profile的文本配置、继承的原生辅助源码、相关304/307/308/309构建及封装配方、309守卫测试与发布收据。保留原始目录和源码字节，不混入305 Lite或309之后的AI/M10R实验。

`SOURCE_MANIFEST.json` 记录351个复制文件的来源、大小和SHA-256；`EXCLUDED_MODULE_ASSETS.json` 记录冻结模块中未复制的50个二进制或封签文件及哈希。迁移前已逐文件核对冻结App收据和模块全部263个文件的发布收据。迁移脚本位于 `build-recipes/work/migrate309-20261028/migrate_full309.py`。

本快照不含原厂APK、算法库、模型、载荷归档、编译产物、发行ZIP或私钥，不能独立构建。构建配方仍保留原项目路径，需原项目的冻结父版本输入、Android SDK/NDK、JDK、Xposed/Frida依赖及外部签名材料。继承的303依赖清单另见 `../release303-source/EXTERNAL_DEPENDENCIES.json`；309新增外部输入由构建配方和 `EXCLUDED_MODULE_ASSETS.json` 记录。

309只修正Myron OS4050 RAW核心库BuildID守卫及配套scope/coverage，不改变RAW/CFA算法和其他11个profile。原发布的主机验证通过，K90PM OS4050运行、预览、最终JPEG/RAW和编辑仍待实机验收；复制源码不新增功能验收结论。本轮未重新构建、操作手机或提交云任务。

打包与签名入口、依赖和验签方法见 [PACKAGING_AND_SIGNING.md](PACKAGING_AND_SIGNING.md)。已补充激活码签发脚本及公开验签公钥，原有APK签名和模块封签代码完整保留。
