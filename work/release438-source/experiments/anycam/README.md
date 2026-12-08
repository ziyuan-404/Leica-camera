# AnyCam 徕卡一瞬手机测试

Build 488 试验在原厂 `StyleTrans::DIPS_Run` 出口交付 AnyCam 的同帧 YUV，自动试验入口不另存成片。水印、相册索引和 JPEG 文件由原厂后续管线处理。首次试验限定物理主摄 1×、确认关闭 Ultra HDR、源 AWB 和原厂模型的请求号均能与抓拍关联，并且在模型截止时间内完成。条件不满足时使用原厂模型。其他焦段、Ultra HDR 主图与增益图的一致性及高开销 X100VI 配置仍需实拍验证。相机模拟保留三张卡片的宽度，可横划第四张。参数在取景下方的相机内面板调整。

Build 487 在相机拍照设置中增加「徕卡一瞬模式」。选「小米管线」时沿用原厂选择器与成片。选「双 DCP 还原」时，一瞬快门自动请求 AnyCam 重渲染，相册 `Pictures/LeicaAnyCam` 保存独立 SDR JPEG，原 JPEG 保留一瞬原始数据供二瞬使用。再次点击选中的模拟打开对应参数。RAW16 与 JPEG 无法唯一配对时取消 AnyCam 出片。

自动拍摄优先使用与捕获时间和物理焦距匹配的逐帧 AWB 数据。单位增益、缺失数据或时间不匹配时只用场景色温，并记录 `source=cct-fallback`。逐帧增益若与 JPEG 的 AISP 增益一致，记录 `captureResultMatchesAisp=true`。该读数在 17 Pro Max 上可能已经包含徕卡模式的增益。M9 与 M (Typ 240) 可在目标侧选择模拟 AWB 或跟随源白点。X100VI 与 M (Typ 240) 的目标 Adobe DCP 和 AnyCam 资源随本机测试包供运行环境解包。

build 486 的 KernelSU「操作」启动一次实拍测试。进入徕卡一瞬，选择 M9 或 M10R，只拍一张。模块从已有的 RawPack 输入桥复制未白平衡的 Bayer RAW16，读取对应照片的模式、曝光和白平衡数据，在手机上调用 AnyCam v1.2.0 的原始渲染引擎。成片保存到相册的 `Pictures/LeicaAnyCam`。

源镜头使用 17 Pro Max 专业 RAW 的内嵌矩阵，目标使用对应的 Leica Adobe Standard DCP。M9 使用 AnyCam 的场景 AWB。M10-R 使用拍摄白平衡驱动动态 CC0，沿用上游默认策略。照片是 AnyCam 输出的 SDR JPEG。当前单张试验仍通过原厂预览及快门获取 RAW，并独立保存 AnyCam JPEG。后续的默认直出接管需要相机保存入口和同帧 RAW 的绑定。

测试范围限定在该机型的 4096 × 3072 RAW。源白点使用匹配 JPEG 的 AISP 三通道增益估计，日志标记 `source=aisp-jpeg-gains`。这组增益可能带有模式处理，当前作为测试估计使用。增益缺失或无效时回退到场景色温，日志标记 `source=cct-fallback`。独立回放可加 `--cct-only` 做旧方法的对照。直接处理 DNG 时使用该 DNG 的拍摄白点。源白点的 `SceneWhite` 日志与目标显影的 `targetCCT`、`wb` 分别输出。输入使用 RawPack 前的像素，当前未应用额外镜头阴影校正。

运行环境已装在这台手机的 `/data/local/tmp/leica-anycam-arm64`。它使用独立 Debian arm64 根目录、CPU PyTorch、RawPy、固定的 AnyCam 提交 `79c63d6e275ecd8a82b5322c9e90dc222b07c439`、本机已有的两份 Leica Adobe DCP，以及三颗镜头的 DNG 标定文件。KernelSU 包包含捕获钩子和单张试验入口，运行依赖和 Adobe 配置位于该独立目录。构建脚本为 `build_capture.py`。
