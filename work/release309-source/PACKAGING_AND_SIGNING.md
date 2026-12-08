# 309打包与签名

以下路径相对于本快照；保留脚本的原项目路径与冻结输入守卫，不能在快照中直接重新运行原309发布入口来覆盖冻结版本。

| 阶段 | 已纳入的代码 |
| --- | --- |
| 309 APK构建与检查 | `build-recipes/work/rawguard309-20261026/build_309.py` |
| APK构建、zipalign、apksigner签名与验签 | `build-recipes/work/compat234-20261019/build237.py`，由 `work/startup279-20261023/build_release_279.py`、`work/legacy300-20261024/build_300.py` 等逐层转换调用 |
| 309模块组装、守卫回归、controls及ZIP打包 | `build-recipes/work/rawguard309-20261026/package_309.py` |
| SHA-256索引、模块ECDSA封签与验签 | `build-recipes/work/ai-sdsr274-20261022/finalize_candidate_package.py` 中的 `seal` 等函数 |
| 激活码签发及构建自检依赖 | `build-recipes/sh/generate_activation_key.sh` |
| 公开验签公钥 | `build-recipes/sh/.leica-signing/public.der` |

APK使用本机 `/Users/kobbin/.android/debug.keystore` 的 `androiddebugkey` 签名；冻结309证书SHA-256为 `f6798ee9e94e4ceb7e6fcf6aa7b096cdfeba9646d6530deb6094a4d829d698b5`，可用Android SDK的 `apksigner verify --print-certs APK` 检查。APK签名与模块ECDSA封签是两套不同材料。

模块索引签名输入为 `LCIDX1\n` 加 `runtime.sha256` 原始字节，使用外部 `sh/.leica-signing/private.pem` 签名，`public.der` 验签；生产代码和App校验器均已包含。最终KernelSU ZIP由309封装脚本逐成员检查SHA、CRC、大小及权限；该ZIP没有额外的ZIP签名步骤。

私钥 `private.pem`、`issuer-private.pk8` 和APK keystore保留本机、不纳入Git。需要重建同签名版本时，必须由维护者在本机恢复原材料；不要用 `generate_activation_key.sh --init` 替换既有发布公钥。SDK/NDK/JDK、Xposed/Frida、原厂APK与模型、父版本冻结输入仍需外部提供。

本次仅补齐源代码快照，未执行签发、重新构建或生成新发行包。
