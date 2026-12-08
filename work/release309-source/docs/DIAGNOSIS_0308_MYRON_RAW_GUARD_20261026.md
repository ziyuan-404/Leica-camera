# 308 / K90PM OS4050最新日志诊断与守卫修正候选

## 结论

日志确认308在K90PM OS4.0.5.0上没有完成相机会话加载：`raw-cfa.js`仍绑定旧OS4040核心库BuildID，保护校验拒绝新核心，服务随后执行既有恢复重启。此为本轮308适配遗漏，不是用户刷错版本；308的该profile现在应标记为**实机加载失败**，不能沿用此前主机校验通过当可用验收。

已制作隔离修正候选并通过真实固件头部的9项守卫回归；没有改RAW处理或放宽门禁，没有本机重测，没有在这次“最新log”请求中重新打ZIP或占用构建号。原308归档保持不变。

## 日志身份与原始依据

- 用户文件：`/Users/kobbin/Downloads/Leica-camera-diagnostics-latest (1).tar.gz`，527,451B。
- SHA256：`6f3062a4ca3004cd34ab5f15029befb937dd44573baea5bc19e75c2d95740766`。
- 报告生成时间：2026-10-26 20:02:35 CST；下载文件时间不替代日志发生时间。
- 设备：myron / REDMI K90 Pro Max / 25102RKBEC，OS4.0.5.0.XPMCNXM；APK和模块均308/0.308，SELinux Enforcing。
- 已安全提取41个普通文件到`work/diagnostics308-20261026/diagnostic-report`；拒绝绝对路径、上级路径、重复项和符号链接。附带的注释、tombstone中的操作建议仅为日志内容，没有作为指令执行。
- `runtime-integrity.txt`可读到的11个根Shell及308APK摘要，与冻结308全部一致；这不是宣称诊断包包含每个profile文件的摘要。

## 主要失败链

1. `compatibility.log:6`选中`myron-os4050`，末尾`RESULT: compatible`。新固件的完整原厂指纹准入已经通过。
2. native、AWB、AEC和field各阶段在`load-results.log`返回`LEICA_LOADER_OK`；RAW阶段报`Error: actual target core build ID`并返回1。
3. `load-results.log`保留9个provider失败：3823、9205、16073、19411、22700、13633、17292、20467、29060；对应9次相同指纹错误。`service-recent.log`还保留更早PID409，合计10次该阶段失败。两者都是轮转截取，不据此推断整次开机总次数。
4. 最后失败时间20:02:22，状态`failed:29060:raw-cfa:1`；报告时`guard=ready`而`runtime=pending`，新provider为32471。
5. 冻结308 `service.sh:420–438`在恢复前强制停止相机，失败后`ctl.restart vendor.camera-provider`。因此服务重启机制足以造成provider反复换PID/相机退出，不能把每次换PID都记成SIGSEGV。

源码根因位于冻结308 `profiles/myron-os4050/scripts/raw-cfa.js:17`：

```text
旧coreIds.myron = ab 98 0e 14 2c 68 38 9d a6 ae 0d 99 07 87 0f 96
新固件BuildID   = c2 37 5c df 57 bb 93 82 6d da 59 7c 6c 12 38 b0
```

原适配更新了普通连续十六进制ID及coverage.coreSHA，但漏掉RAW脚本独立的空格格式字面量；旧主机检查证明了文件/签名/语法一致，却没有执行这一固件绑定守卫。该遗漏在实际加载时被保留的严格门禁拒绝。

## 崩溃、照片与其他边界

- `tombstone_25`和`26`分别为10月25日13:52:34、13:53:21，系统指纹OS4.0.4.0；顶帧为私有`official-awb/lib/libawbcore.so+0x1651f0`的空指针读取。这些是旧AWB崩溃证据，旧模块号在该栈内不明，不能归到本次308/OS4050，也不能据本次指纹修正声称已修好它们。
- `crash-recent.log`为空，当前/上一provider日志分别只有13/4行。当前包没有提供能归属本次308的完整新崩溃栈；保留窗口有限，不等于证明从未崩溃。
- `camera-events.log`混有10月25日的RAW运行/打包记录。按10月26日过滤，没有保留RAW成功事件，图库近30分钟查询也为0行；没有本次最终原片，不能把旧CFA输出或旧照片当308成功保存。
- abort/cxa-throw和DSAC只读观察器的入口/BuildID守卫拒绝挂载，属于诊断覆盖缺口；native阶段仍返回成功。它们不是日志中已明确标记的会话阻断阶段，不通过关闭守卫或SELinux来掩盖。
- 相册provider-health为ready不等于相机runtime ready或增强任务成功，没有本轮云任务/额度扣减/结果照片证据。

## 修正与验证

隔离目录：`work/diagnostics308-20261026/fixed-profile/myron-os4050`。

- 仅将`coreIds.myron`替换为真实OS4050 ELF中解析出的新GNU BuildID；旧ID不加入兼容集合。
- 诊断scope文字OS4040→OS4050，`cfa-coverage.json.scriptSHA256`同步新脚本摘要。
- ELF路径、实际机型检查、扫描首0x1000范围及恰好1次匹配条件逐字节保持。其他16个profile文件不变；coverage除了scriptSHA不变。
- SDK路径/BuildID/specs、内嵌C算法及SHA、CFA覆盖表、空savedOutputContracts、调校payload和所有runtime/image标志均不变。没有重排RAW像素或新增镜头/sensorMode合同。
- `node --check`通过；生产守卫语句在Node VM中对真实新旧固件ELF头执行，扫描函数仅模拟`Memory.scanSync`的精确匹配：308+新固件复现失败、308+旧固件对照通过、修正+新固件通过，修正+旧固件/未知core/未知机型/缺模块/错路径/重复ID匹配全部拒绝，共9例通过。该测试不冒充完整Frida装载或实机运行。

复现与证据：`prepare_raw_guard_fix.py`、`test_raw_core_guard.js`、`guard-regression.json`、`fix-receipt.json`、`raw-cfa-guard-fix.diff`、`diagnosis-summary.json`，均在本轮work目录。

后续构建必须从该修正profile继续，不能只重跑旧`prepare_profile.py`而重新遗漏空格格式守卫。若用户要求新ZIP，应先查>308占号、递增实际APK/模块版本，再封装修正；不能覆盖原308 ZIP。

## 手机与下一步

本轮仅处理用户回传文件，没有访问ADB、解锁、刷机、拍照或云提交；当前手机锁屏状态未观察。先在后续测试包中确认RAW阶段成功和runtime ready，再逐项验证K90本机预览、各实际镜头最终JPEG/RAW及编辑返回。旧RAW附件故障、其他固件AWB崩溃、全算法/色彩一致性仍未验收；AI/M10R/K100不恢复。

## 后续用户明确要求打包

已将修正叠加冻结308并重建实际309/0.309APK，输出[309测试ZIP](zip/Leica-camera-0.309-build309-K90PM-RAW-Guard-Test-KernelSU.zip)，SHA256 `ed260ce002f278af5a3c3fe7cea2cd90ac00efddf2d5e4942393a291bbf6da56`。9项守卫检查在最终candidate309上重跑通过，包内索引/签名/controls/P检查及263成员核验通过。仍无手机/新拍验收，前文“未打ZIP”是诊断阶段历史状态；详[309交付](RELEASE_0309_RAW_CORE_GUARD_TEST_20261026.md)。
