# Leica camera 0.304 - 四机色彩明暗实验与17PM CFA修正

已完成303基线的304四机色彩实验测试ZIP交付。此前额度重置已停工记录，用户明确继续后完成本轮；续接期间未检测到再次重置。

## 基线和修改范围

直接继承冻结303及其302 caller修正、303日志采集，不从canonical重建，不混入292或17U OS4.0.5.0底包。App版本304/0.304，名称Leica camera、作者酷安kobbin。

17P/Pandora OS4.0.5.0的M9主摄与实际5×长焦进行了两组色彩/明暗实拍。最终选择B：主摄AWB因子R0.95/B1.10、名义AE−0.55EV；长焦R0.95/B1.05、名义AE−0.20EV。AWB来自上游策略，RAW元数据携带实际增益，不对RAW像素再次缩放。主摄与长焦的LTM/TMC选择采用既有指纹守卫下的nezha OS4.0.0.28来源；超广、M3保持303；其他三机按下述共享实验扩展。

仅为Popsicle/17PM OS4.0.5.0增加主摄 `sensorType=1/sensorMode=2/rawType=0/4096×3072` 精确保存合同：RGGB经一次连续XY相移转为BGGR，边缘reflect101。原有native、ABI/所有权/物理Bayer等守卫不变；其他mode、rawType、尺寸及机型不扩大。对应coverage、来源索引与签名同步。

## 17P色彩实拍结果

参考是17U未增强M9的1×132051、5×132123。下载的专业直出134848/134855/134901另行归档，只作专业/镜头参考，不当作M9目标。

冻结303、304A、304B各主摄与长焦均保存最终JPEG与M9 RAW，完成全幅JPEG/GainMap解码、内嵌RAW前缀SHA、MIPI10全幅解包/逐字节重打包及手机文件SHA核验。B主摄IMG141016的AWB为2.006251/1/1.909798；长焦IMG141059为1.706655/1/1.575069。实际焦距分别6.62mm与17.42mm。

同一P3 ICC下手动选取的近似对应区域：主摄墙面相对参考亮度差由303约+0.253EV降为B+0.041EV，ΔE76由10.039降至1.361；地板仍+0.912EV/ΔE11.224。长焦墙面约+0.297EV，紫色区域约+0.053EV。构图、拍摄时间、场景光线并非严格配对，这些数值仅用于试验选择，不能当作物理标定精度或全场景17U一致性。阴影仍有差异。

实拍记录：[主摄B](work/color304-20261025/trial304b-main/validated.json)、[长焦B](work/color304-20261025/trial304b-tele5/validated.json)、[区域比较](work/color304-20261025/region-comparison.json)。专业主摄/长焦在304A保存完整成片；B只改M9相关payload，非M9策略字节检查保持。

## 17PM增强偏色：已确认的诊断与边界

用户附件为17PM OS4.0.5.0、303的真实主摄M9原片IMG135022及增强IMG135104。原片SHA `b125c1c069be1d731c6225f4183364fadeefa5df535e48934024a04321ccdac9`。同拍日志记录1/2/0与physicalBayer0，并明确因缺少保存合同而skip。四平面诊断中RGGB保留红色店招，错误BGGR解释将其变蓝。

只对原片内嵌RAW执行P(F)，不撤销不存在的旧full变换，不改AWB/meta/预览；C输出与独立NumPy全幅参考逐字节一致。派生JPEG SHA `57bc0348592b1d68d9201452d0fff9101269aa2a3cad3eb0c35d7ccc911d4f8b`。

在17P/304B原厂相册增强**提交1次、完成1次**，输出IMG20261025_141203，6144×8192，SHA `96298a8401d42a6fa4453adca321def2c2ddb14027f83795424dd1e517e9d252`。人工检查红色店招恢复红色，天空和楼体黄偏消除。云额度扣减不可见，没有重复提交。该结果支持精确CFA修正，但属于**PM原片派生副本在17P上的跨机诊断，不是PM安装304后新拍验收**。

证据：[原片审计](work/color304-20261025/pm-color-audit.md)、[RAW四平面](work/color304-20261025/pm-color-return/pm-raw-plane-diagnostic.json)、[派生回执](work/color304-20261025/pm-color-return/PM304-mode2-XY-diagnostic-receipt.json)、[原厂增强回执](work/color304-20261025/pm304-mode2-xy-submit.json)、[RAW合同](records/enhancement/CAMERA_RAW_CONTRACTS.md)。

## 普通拍照实况返回卡住：尚未修复

用户日志来自小米17/Pudding的302，不能归为303实测；Pudding的实况离线路径与17P不同。17P303两轮普通拍照实况→相册→返回及第二次拍摄正常；304B快速约0.42秒进入相册的回归也正常，App/provider PID不变，返回后可切5×并保存第二张完整MVIMG。两张附带MP4 ftyp；本机未安装ffprobe，未声称视频流解码验证。

没有当前Pudding303/304复现及崩溃根因，未做推测性生命周期改动，**不宣称卡住已修复或全机型通过**。303诊断能力保留。其他机型mode2审查发现不同拒绝路径，缺少各自保存RAW证据，未盲目复制PM合同。详[实况审计](work/color304-20261025/live-return-audit.md)、[304回归](work/color304-20261025/live304-test-fast/receipt.json)、[其他机型](work/color304-20261025/pm-mode2-other-devices.md)。

## 构建过程和未完成项

304A/B/C/D为内部候选，首次对外交付统一304。B装配脚本一次局部变量错误，修复后完整重跑；B开机90秒轮询在loading超时，随后明确ready15972/0.304，未回滚、未伪报首次通过。原始303及A/B保持冻结。详细记录：[SESSION_LOG](work/color304-20261025/SESSION_LOG.md)、[构建记录](work/color304-20261025/assembly-build-notes.md)。

还需要PM304本机复拍/增强、Pudding普通实况问题复现、其他机型独立校准；17P阴影与全场景一致性未完成。AI/M10R/K100未恢复。

## 额度停工与续接

14:18检测额度75%→2%且重置窗口变化，按用户要求停工、锁屏并记录。用户随后明确 `/luna 请继续`，从保存状态续接；没有重复提交PM云诊断。历史记录见[停工回执](work/color304-20261025/quota-reset-stop.json)与[会话日志](work/color304-20261025/SESSION_LOG.md)。

## 用户新增：四机补偿扩展

本轮范围为 pandora-os4050、pudding-os4050、popsicle-os4050、myron-os4040 四个当前适配目标；旧固件七个profile、17U原厂路径与K100保持原状。

- 四机M9主摄采用R0.95/B1.10、名义AE−0.55EV，共享实验预设，不是四台独立物理校准。
- 四机M9长焦采用R0.95/B1.05。新增三机在各自原厂9600/9800/10000曲线上逐值除以增益因子取整，保留原曲线；不复制17P中性曲线。
- 17P长焦已有的名义−0.20EV继续保留。新增三机的官方tele本就没有相应M9 module550曝光叶，故保留原厂长焦AEC，不补入17P曝光表，也不改module514/515。
- 新增三机主摄M9 LTM/TMC改走既有ABI和注册表守卫下的nezha源策略；CC、超广、M3及RAW/CFA不随调色扩张。PM CFA修正单独继承。
- 17P已有本机实拍，另外三机只有离线配置/字段/代码检查；其新参数的本机成片、RAW增益与视觉效果未验收。

隔离生成器 [prepare_color_all304.py](work/color304-20261025/prepare_color_all304.py)，[输入审计](work/color304-20261025/color-all-devices-audit304.md)，[策略manifest](work/color304-20261025/policy-all-devices/manifest.json)。每个新增profile仅6个tar成员的精确M9字段变化；tele AEC及其他成员不变。native C全域660组检查只改变(7,1,4)、(7,1,6)两组。

## 续接后的17P实拍回归

含PM修正的C候选于ready17417/0.304、Enforcing完成：主摄143503及超广143604 M9最终JPEG/GainMap/RAW全幅解码、逐字节重打包、手机SHA；M3主摄143752最终3072×4096黑白JPEG与Legend.MONOPAN附件4343258字节完整、前缀SHA/边界及手机SHA通过。相机模型选择辅助脚本两次遇旧UI规则不匹配，依据实际M9/M3卡片和描述修正后完成；均是拍摄前的自动化选择失败，不是相机拍摄失败。

[主摄](work/color304-20261025/final304-main/validated.json)、[超广](work/color304-20261025/final304-ultra/validated.json)、[M3](work/color304-20261025/final304-m3-main/validated.json)。这些证据属于C候选；最终扩展将保留Pandora全部运行文件字节，最终D已确认Pandora全部文件与C逐字节一致，并完成整机runtime/install索引核对。

## 最终合并主机验收

最终候选为 `work/color304-20261025/candidate304d/module`，继承303→304B→PM修正C→四机扩展D。最终运行索引SHA256：`0782cbfe8c9b316bd9351b9e800443a2340ed5ec97667a0114dc08e650124c49`。相对C恰15个变化项（9个profile文件及说明/来源/签名索引）；Pandora、PM两份CFA、APK304、原始成像底包、诊断、旧7profile不变。`P --check`、签名、索引、controls、11份shell与127份JS语法检查通过。

[最终装配回执](work/color304-20261025/assembly-receipt-304d.json)、[独立差分复核](work/color304-20261025/review-all-devices304.md)。D首次装配因把300历史来源行当作303当前哈希而拒绝提交；仅两份native历史行经冻结300原文件与302继承关系确认后修正，完整重跑通过，未将旧300运行代码混入。

## 最终ZIP及手机状态（2026-10-25T15:10:49.248592+08:00）

- ZIP：[Leica-camera-0.304-build304-MultiDevice-Color-Test-KernelSU.zip](zip/Leica-camera-0.304-build304-MultiDevice-Color-Test-KernelSU.zip)；909589319字节、245成员全部逐项核验，证据副本为硬链接。
- ZIP SHA256：`5b5dbc439475a7e6d4d34d52c36821a5cf73f1907f38e677d58b0a81d06091bf`。
- [打包回执](work/color304-20261025/304-package-receipt.json)、[最终设备校验](work/color304-20261025/final-device-d-validation.json)、[锁屏证据](work/color304-20261025/final-phone-state.log)。
- D实拍M9长焦5× IMG_20261025_150538.jpg，3072×4096，17.42mm；JPEG/GainMap/RAW全幅解码重打包与手机SHA通过，SHA `fb66778d8edabb1b46e485f49508346e442dda65b2f0950144824c3f9a5a1487`。
- 手机最终 `ready:25624:0.304`、Enforcing、showing=true、屏幕off；APK304/0.304已验证。
- 首次D启动测试辅助脚本反复拉起相机，出现preview-stop-before-awb失败。停止该主机脚本后，模块恢复第2轮到ready25624；随后真实成片及完整运行/安装文件校验通过。首次启动不能记为无异常通过，辅助脚本已改为仅启动一次。
- 本版是实验测试交付：17P阴影及全场景17U等效尚未完成，其他三机未实拍；PM仅原片派生的跨机云诊断通过，待PM本机304复拍；Pudding普通实况相册返回卡住未解决。
- 另一个任务已占用305 Lite；后续新构建须分配大于305的未占用版本，不覆盖本304或305。
