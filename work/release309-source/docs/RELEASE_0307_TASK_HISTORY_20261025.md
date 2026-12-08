# Leica camera 0.307 — 二次增强编辑任务历史

状态：307完整测试ZIP已交付；17P实际入口、退出重进、进程重启与整机重启验收通过，手机已锁屏。

## 问题与证据

用户从「徕卡一瞬」右上角进入「编辑任务」，只显示标题和「展示7天内任务」，历史列表空白。17P完整304/306上实际入口已复现；数据库仍有122条LEGENDARY任务，其中60条符合原厂7天、有效期和有效状态条件。完整记录没有被清空。

冻结原厂编辑器SHA256为 `92049bff99de111fd59d3838d461019ea0c4b3b58a024ba9bf8da68df40c7e07`。其 `fw.d.a()` 仅在nezha/LCC且中国区时注册徕卡任务分页，移植四机未通过设备判断，原厂分页注册表没有该项。

内部306尝试在初始化后创建原厂分页工厂，实测失败，没有发布ZIP。306b诊断定位为反射构造失败；直接读取原厂DEX确认 `fw.b` 没有构造方法，只有 `c()`，原厂经优化的代码可以自行分配它，普通反射无法调用不存在的构造器。旧反编译树曾与实际APK不一致，已弃用其类名映射；本轮保存了精确APK重新反编译及DEX字段证据。

## 307改动

从完整304D继续，保留四机调色、PM CFA和全部11个profile。沿用306的Gallery入口一次调用，仅替换隔离源码中的 `EditorTaskHistory`。

- 精确原厂编辑器、主进程及pudding/pandora/popsicle/myron四机范围。
- 仅在原厂任务初始化调用内、分页缺失且中国区允许时，对原厂能力查询的一次false结果提供兼容值，由原厂代码自行注册分页。
- 调用结束、抛异常或嵌套调用返回后恢复线程状态；其他线程和其他能力查询保留原结果，已有分页不强推。
- 账号、数据库、任务有效期、用户删除状态、增强提交、授权和额度逻辑由原厂及既有代码维护。

近7天之外的记录仍按原厂规则处理。本修复不从图片反造历史任务。

## 验收记录

307 APK实际版本307/0.307，名称及启动入口均为Leica camera，签名与304一致。主机自检通过，11个shell、127个JS、controls、运行/安装/载荷索引、签名及P检查通过；全部profile、原厂APK、native/CFA载荷与304D逐字节一致。

17P/Pandora OS4.0.5.0的实际相册右上角入口显示「处理完成（60）」；退出后重进、结束编辑器进程后从相册重进均通过，进程PID确已变化。数据库任务数量122→122，任务键集合完全保留；原厂加载流程将2条旧的中断任务更新为失败状态（status/message/errorCode），没有删除任务或创建任务。

证据：`history307-ui-validation.json`、`db-native-reconciliation307.json`、`actual-task-after307.png`、`task-process-restart307.png`。

旧任务缩略图灰色另有明确原因：这60条任务所引用的本地原片与结果文件检查均不存在。恢复任务列表不会恢复已缺失的照片文件；本轮没有重跑旧增强或伪造预览图。

整机重启回归通过，任务键与数量均保留；完整手机runtime/install索引、实际安装APK SHA、307版本及Enforcing核验通过。电源测试设置已恢复，临时测试图片/探针已移除；最终showing=true、所有屏幕off，gallery状态ready:provider-health。

原始及失败过程见 `work/history306-20261025/SESSION_LOG.md`；原厂证据见 `exact-editor-evidence/`、`factory-dex-inventory.json`、`diagnostic306b-filtered.log`。

本轮未提交新的云端增强任务。其他三机尚未实机验收。304调色的全场景17U一致性、PM本机新拍确认，以及Pudding普通实况相册返回卡住，仍按既有未解决项记录。

## 最终交付（2026-10-25T16:52:15.577125+08:00）

- ZIP：[Leica-camera-0.307-build307-Editor-Task-History-Test-KernelSU.zip](zip/Leica-camera-0.307-build307-Editor-Task-History-Test-KernelSU.zip)，909591921字节，245成员全部SHA逐项核验，项目zip与证据副本为硬链接。
- ZIP SHA256：`a486e92cf0ea0ce16e1eb081155bb6049fcdd18257149161256b3079d65f8c4a`。
- runtime索引SHA256：`53bdb6e4c1315c3398c8cad7232d93bd9fca510f8f1c277cd3b529c43e2edf5a`；冻结模块：`work/history306-20261025/candidate307/module`；源码：`app-src307`。
- 手机最终`ready:15862:0.307`、Enforcing、锁屏true/off；APK SHA `91b227939b7aaeca4f1730bf24ce0faf555611b34d6b130b2a84a4c4ffa3746b`。
- [打包回执](work/history306-20261025/307-package-receipt.json)、[设备验收](work/history306-20261025/device-validation-307.json)、[整机重启回归](work/history306-20261025/history307-device-reboot-validation.json)、[最终锁屏实查](work/history306-20261025/final-phone-state307-last.log)。
- [恢复列表截图](work/history306-20261025/actual-task-after307.png)、[进程重启后截图](work/history306-20261025/task-process-restart307.png)、[整机重启后截图](work/history306-20261025/task-device-reboot307.png)。

307主机与实机结果只覆盖本轮历史列表修复，其他三机仅代码/离线一致性检查。内部306/306b未发布；另一个305 Lite任务保持独立。新构建须分配大于307且未占用的版本。

过程中的构建门禁、临时诊断APK一致性拒绝及恢复、ZIP排序检查拒绝和重跑均有轻量日志，没有将失败候选作为交付。307首次修复后的可见结果与重进/重启验证均通过。启动时的新TAG日志已被系统环形缓冲覆盖，最终空的TAG抓取文件不作为命中证据；分页显示与三种重建回归是真实验收证据。
