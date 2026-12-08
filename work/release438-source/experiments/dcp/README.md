# 17 Pro Max 徕卡一瞬色彩实验

## 手机测试包

这两版测试都在 AISP 输出之后接入。A 映射的是已经去马赛克并应用白平衡的线性 RGB，B 替换原厂 StyleTrans 推理。当前结果用于评估这两种后端方案。要验收传感器空间的双 DCP 对消，须另行确认同一份变换后 RAW 能进入原厂 AWB 统计和徕卡一瞬显影。

在 `dist/` 中。两个包都以 build 470 为底包，模块 ID 相同，通过 KernelSU 交替覆盖安装，每次切换后重启。两个测试包都移除了适配器对 M9 独立中性色校正与 M10R 相册增强独立色彩匹配的注册调用。适配器版本号沿用 470，便于交替安装。回退时覆盖安装原 build 470 模块包并重启。

| 模块 | 手机拍照时的处理 |
| --- | --- |
| build 481 · DCP Linear M9 | 在原厂 AllinOne 完成后，对 M9 的 `RGB161616` 缓冲做 17 Pro Max 实际镜头 DNG 矩阵 → 17 Ultra 对应镜头 DCP 映射。原厂 B2Y/StyleTrans/LeicaFilter 继续处理。主图和从这块 RGB 缓冲生成的 GainMap 都能接到校正后的数据。 |
| build 482 · AnyCam M9 | 用 AnyCam M9 引擎的矩阵与曲线生成各物理镜头的色彩查找表。拍摄时读主图 B2Y 的线性输入，按同帧元数据选表。仅当 StyleTrans 输入与准备好的帧号、地址和 FD 一致时，直接写入该帧的 YUV 并跳过 `DIPS_Run` 推理。随后沿用原厂镜头处理、LeicaFilter 和 JPEG 保存。Ultra HDR 照片使用 AnyCam 渲染主图并沿用原厂 GainMap。 |

现有模块先验证原始函数入口，再安装诊断或 ABI 钩子。A 在 AllinOne ABI 桥释放请求副本前处理结果。B 在已验证的 B2Y 钩子内处理输入和输出，接入经现有诊断验证的 Legend 和 StyleTrans 入口。安装后若当前相机 APK 已与包内原签名 APK 完全一致，就暂停开机预挂载。

两个包仅接受 **小米 17 Pro Max / OS4.0.8.0.XPBCNXM**。处理范围是 **徕卡一瞬、M9、4096 × 3072 的处理缓冲**，根据实际焦距选择超广角 2.57 mm、主摄 6.62 mm 或长焦 21.77 mm 标定。数码裁切按实际物理镜头选表。场景 CCT 限定在 3700–7000 K。各镜头使用 4000–6500 K 的六个表，按当前场景 CCT 选最近的一档。A 和 B 均按 AISP 输出是 D50 白平衡后的线性 RGB16 实现。B 保留原厂风格后处理的 LUT 层，格点表用于近似该条件下的 AnyCam M9 点运算。

已有检查包括包内签名和索引、目标库的 Build ID 与函数入口、生成脚本语法和 Android ARM64 编译。在这台 17 Pro Max 上用 4096 × 3072 合成 RGB 跑过两段内核及行填充、VU 色度顺序，NDK 编译的内核耗时约 0.15 s 和 0.18 s。该耗时属于独立内核测试，装机后 Frida 编译版本与相机完整保存时间要另测。

刷包后在同一构图拍照。用 `adb logcat -d -s LeicaDcpTrial` 查看实际路径，模块的 `camera-events.log` 也会保留这些事件。A 的成片应伴随 `dcp-applied`，B 的成片应伴随 `anycam-replaced-styletrans`。`ready` 只说明已装钩，`skipped` 时沿用原厂处理。B 的 GainMap 与新主图组合后的 HDR 观感仍需实拍验证。二瞬依然走独立 RAW 附件与相册增强。

build 482 在 17 Pro Max 实拍验证了 0.7×、1×、2×、5×、10×。五张 JPEG 均保存成功并记录了 `anycam-replaced-styletrans`，使用的物理镜头依次为超广角、主摄、主摄、长焦、长焦。当前内核的逐帧准备耗时约 3.2–3.6 秒。

模块构建在下文电脑端依赖基础上另需 `pyelftools`、`cryptography` 和 Node.js，使用原工作区的 build 470 与既有本地签名配置。`build/dcp/inputs/` 中的 `LCExifProbe_B.dng`、`LCExifProbe_ultrawide.dng`、`LCExifProbe_telephoto.dng` 分别是这台 17 Pro Max 的主摄、超广角、长焦专业模式 RAW。构建脚本核对每份 DNG 的实际焦距。命令为 `build/dcp/venv/Scripts/python.exe -X utf8 work/release438-source/experiments/dcp/build_mobile.py`。

## 电脑端样片

在 `dcp测试` 工作树运行。输入是手机的 DNG。四张输出可检查同一帧 RAW 经两套方案后的颜色和影调。测试程序先在电脑端重放目标处理阶段。

| 输出 | 处理流程 |
| --- | --- |
| `A0_relative_cc.jpg` | DNG 标定 → OffLineM9 相对色彩矩阵 → 17 Ultra M9 调校和 StyleTrans 模型 → LeicaFilter |
| `A1_17U_dcp.jpg` | 相同 DNG → DNG 标定或源 DCP → 17 Ultra 对应镜头 Adobe DCP → 同一套 M9 模型和 LeicaFilter |
| `B_AnyCam_m9.jpg` | 相同 DNG → Leica M9 机身空间 → AnyCam M9 白平衡、颜色和影调 |
| `B_AnyCam_m10r.jpg` | 相同 DNG → Leica M10-R 机身空间 → AnyCam M10-R 白平衡、颜色和影调 |

A 的 StyleTrans 采用 OffLineM9 从原厂模型导出的权重和 PyTorch 实现。原厂相机抓拍、CamX、硬件 QNN 和动态主摄 AI 矩阵属于手机端。B 用 AnyCam 的机身引擎取代这段风格处理，真实 Leica 机身风格和小米徕卡一瞬存在观感差异。B 输出 SDR JPEG。A 可加 `--hdr` 输出 GainMap JPEG。

没有 17 Pro Max 的 Adobe DCP 时，A 用拍摄 DNG 的内嵌矩阵并应用 17 Ultra 目标 DCP，模型前景象可能因校正影响重新测光。B 从相同 DNG 的内嵌 `ColorMatrix` 和可用的 `ForwardMatrix` 建立源标定。只有源和目标都带 Adobe HueSatMap 时，B 才开启非线性对消。若有真实源镜头的 Adobe 文件，可传 `--source-dcp`。

## 运行

第三方源、模型、DCP 和照片分别从原位置读取。先在工作树根目录准备依赖和两个已锁定提交的 checkout。

```powershell
python -m venv build/dcp/venv
& build/dcp/venv/Scripts/python.exe -m pip install numpy rawpy tifffile threadpoolctl exifread opencv-python pillow torch
git clone https://github.com/benbaobaoshigemi/OffLineM9.git build/dcp/OffLineM9
git -C build/dcp/OffLineM9 checkout --detach 89bb0617cddd2b5c4f54cdae9948f8f65cb8790c
git clone https://github.com/benbaobaoshigemi/AnyCam.git build/dcp/AnyCam
git -C build/dcp/AnyCam checkout --detach 79c63d6e275ecd8a82b5322c9e90dc222b07c439
```

`--target-dir` 默认为工作区的 `Adobe DCP`。AnyCam 从 Adobe 原安装目录或 `ANYCAM_ADOBE_DIR` 读取 `M9 Digital Camera Adobe Standard.dcp` 与 `LEICA M10-R Adobe Standard.dcp`。使用 CUDA 版 PyTorch 时可显式传 `--device cuda`。

```powershell
& build/dcp/venv/Scripts/python.exe -X utf8 work/release438-source/experiments/dcp/compare.py build/dcp/inputs/LCExifProbe_B.dng --lens main --output build/dcp/outputs/main-1x --hdr
```

`--variant a` 和 `--variant b` 可单独重跑。`--half` 降低 RAW 解码尺寸。A 的 `--cct` 和 `--lux-index` 可固定同一次对照的场景条件。B 用目标机身的白平衡逻辑，可分别用 `--m9-wb` 和 `--m10r-wb` 配置。

## 本次出图

`build/dcp/outputs/main-1x/` 中是同一张 17 Pro Max 主摄 1× RAW 的四张 `3072 × 4096` 输出，均已解码。之前的两张 EXIF 探针携带的是同一帧 RAW，采用其中拍摄字段较完整的 `LCExifProbe_B.dng`。它的型号字段曾用于 EXIF 改写测试，源校正使用实际内嵌矩阵，目标配置按物理镜头指定。

A 两张都实跑了 `high` 和 `colorfix` 模型，主图 ICC 和 `1536 × 2048` 增益图可解码。加入 17 Ultra DCP 后，相对 A0 的全图中位 ΔE76 约为 0.9，原片近中性色区域的中位 Δa* 为 +0.23、Δb* 为 −0.62。A1 的重测光短曝光倍率也从 0.501 变为 0.517。

B 两张均完成渲染。缺少 Adobe 源 DCP 时，这次 AnyCam 只使用矩阵桥接。默认曝光下，两种 AnyCam 输出都明显比 A 更亮，风格和白平衡也不同。该样片只有一个主摄场景和一套光照，结果可以确认处理链有效运行。判断能否解决日光、暖光或跨镜头偏色，还需用这些各自对应的实拍参考比较。

## 手机端原厂管线

Build 470 的 `AllinOneInstance0 → virtualInstanceAIORGBSplit` 向主图和 GainMap B2Y 提供 `RGB161616`。到 StyleTrans 时已经是 `YUV420_NV12`。A 从分流前接入，B 在原厂的 StyleTrans 执行入口替换该帧结果。原始 GainMap 还有来自 RAW anchor 的一条支路，二瞬读取的也是独立 RAW 附件。
