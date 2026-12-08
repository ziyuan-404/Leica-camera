# Leica camera 0.423 测试版

0.423 让新拍的 M10R 照片在增强页左上角显示原厂 `LEICA M10R` 图标。

[0.423 KernelSU 测试 ZIP](/Volumes/d/18pm_camera/zip/Leica-camera-0.423-build423-M10R-Editor-Label-Test-KernelSU.zip)。SHA-256 `0f1a688c89773a834f47a0094a0b5f1949630a836dd11c8bb92fa69ce2290089`。

相机在保存时识别原始 `legendmode=3`，继续将路由值写为 V1 使用的 1。原厂 EXIF builder 成功返回后，使用原厂 ASCII 写入函数在空的 `ImageDescription` 中写入 M10R 标记。已有描述保留。读写标记均限定在已验证的原厂 APK。

编辑器只在原厂 `xv.o.p1` 的 M9 图标绑定完成后读原片标记。读图在后台执行，更新图标前复核当前原片 URI 和 Fragment 视图。`Legend.M9` RAW 容器名称、增强请求类型及 0.422 的偏黄校正沿用现有链路。旧版已经保存且没有标记的 M10R V1 原片仍显示其容器对应的标签。

原厂方法经 REA 核验。相机 EXIF ASCII setter 证据 `ev_c6fd9b5a21e936f7983a20a83286325ea51b7af6bb8c6a3c05fa348f66681859`，增强页图标绑定证据 `ev_42d59c8c6163789d7dc74abbf4c7f9d86409384cb4f5d5d8792889fa3cb8ee31`。

实机通过 KernelSU 安装，自动选中 `pandora-os4060`，重启后 `ready:15928:0.423`。新拍 M10R `IMG_20261111_204557.jpg` 及 M9 对照 `IMG_20261111_204611.jpg` 都能完整解码为 3072×4096。两张 `legendmode=1`，均含已校验的 `Legend.M9` RAW 和 `.meta`。仅 M10R 有 `ImageDescription` 标记，进入增强页时实拍截图和 `M10R_EDITOR_LABEL_APPLIED` 日志均确认图标已切换。

同一 M10R 原片完成一次 V1 增强（`isV2=false`），偏黄校正命中，保存 `IMG_20261111_204752.jpg`。成片完整解码为 6144×8192，拍摄时间与原片相同。结果页截图显示 `LEICA M10R`，随后打开 M9 对照显示 `LEICA M9`。收尾实查 0.423 ready、相册 ready、SELinux Enforcing、120000 ms、锁屏。
