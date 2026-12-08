# PM4050 静态审计与 303 边界

日期：2026-10-25。审计范围为冻结 300/302 Popsicle OS4.0.5.0 profile、已有原厂 ELF 调用点收据、Pandora OS4.0.5.0 对照，以及 303 诊断导出脚本。未操作手机；不改冻结模块。

## 结论

- 300 的 Popsicle OS4.0.5.0 profile 有一个被原厂 ELF 调用点证明的 Final caller 配置不一致：实际 post-BLR 返回地址是 `0x14f130`，旧 profile 却把 `0xc6430` 用作 prepare caller、observer route 和诊断 expected caller。302 将这三处都绑定到该 profile 已有的 `engineCaller=0x14f130`。
- 没有新增的 PM 302 实机回传证据。本轮不能称 302 在 PM 实机失败或成功，也不能仅凭此前 300 现象证明这项 caller 修正解决全部拍后闪退/徕卡一瞬显示问题。
- 本次 303 APK 相对 302 只有版本标记变化。303 模块候选里的诊断脚本只扩展精确相机进程崩溃/tombstone 收集；它没有新增成像/native 修复。303 是否改善 PM 行为仍待用户实机回传。
- 扫描了 Popsicle 302 Final 路由与调用点的其余已知引用，未发现另一个可由现有 PM4050 ELF 收据证明的旧 caller 遗漏。对象布局/所有路径的真实运行时语义不在本审计可证明范围内。

## 已证实的 caller 不一致与 302 修正

原厂 ELF 收据 `work/diagnostics301-return-20261025/caller-guard-audit.json` 中 Popsicle 项记录 engine BuildID `6a2cbd2411115890cb59730eacaefb8a`、SHA256 `fe8bad33…f05756e`，callsite 在 `0x14f12c` 执行 `blr x22`，其下一条指令地址是 `0x14f130`。同一收据记录旧配置 `configuredPrepareReturn=0xc6430`、`mismatch=true`。这证明旧数值与实际 callsite 不一致；它本身不证明崩溃因果。

- 300 profile 的 route 和 spec 已用正确值 `0x14f130`，见 `work/legacy300-20261024/candidate300/module/profiles/popsicle-os4050/scripts/native.js:1260-1273`；engine 对 BLR 和 post-BLR 的 guard 也在 `:1357-1359`。
- 但同一冻结 300 profile 的 `prepare`、source observer route 和 `expectedCallerReturn` 分别仍写 `0xc6430`，见 `:1407`、`:1413`、`:1490`。这三处与以上 guard/spec 不一致。
- 冻结 302 profile 的三处现都引用 `legendPrunerVtableSpec.engineCaller`，该字段定义为 `0x14f130`；route、guard、prepare、observer 和 expected caller 可在 `work/callerfix302-20261025/candidate302/module/profiles/popsicle-os4050/scripts/native.js:1260-1273`、`:1357-1359`、`:1407`、`:1413`、`:1490` 核对。Popsicle 302 文件内没有旧 `0xc6430` caller 引用。
- Pandora 是独立 ELF/ABI：engine BuildID `91569c01fd81f806ba5aa4d9738daeda`，调用点和三处 caller 值均为 `0x1b6680`，见 `work/callerfix302-20261025/candidate302/module/profiles/pandora-os4050/scripts/native.js:1242-1255`、`:1340-1341`、`:1389`、`:1395`、`:1472`。它不能作为 PM 的 RVA 替代值。

### 生成脚本归因边界

`work/legacy300-20261024/build_300.py` 是 APK 构建器，没有 `update_native` 函数；300 模块组装器 `assemble_module300.py:206-213` 按 profile receipt 校验后用 `shutil.copy2` 集成候选文件。工作区唯一相关的 `update_native` 定义于 `work/nezha4050-port-20261023/prepare_target_profiles.py:136`：它把 engine/custom RVA 替换限制在 pruner block，并遍历 audit 给出的 RVA map，见 `:223-244`；生成 receipt `work/nezha4050-port-20261023/target-profiles/popsicle-receipt.json` 记载 `prunerRva.0xc6430` 共替换 13 处。该阶段的 `target-profiles/popsicle-os4050/scripts/native.js` 中相应三处已是 `0x14f130`，而最终 300 候选仍留有上列三处旧值。两份文件的 SHA 不同；现有 receipt 没有把三处差异归因到某一个后续变换，因此无法断言具体是哪一步漏迁/覆盖。302 已消除这三个旧 caller 值；没有发现另一处可证的 PM4050 caller 遗漏。

## 303 诊断脚本检查

`work/pmfix303-20261025/diagnostics303.sh` 的 crash 过滤只保留精确进程名 `vendor.qti.camera.provider-service_64`、`com.android.camera`、`cameraserver`（允许已知绝对路径），并把 Java FATAL EXCEPTION 与 native crash block 一起处理，见 `:190-195`。tombstone 收集分别按 provider/app/server 计数，每个组件最多两份、每份最多 512 KiB，总数最多六份，且排除 `.pb`，见 `:203-226`。没有看到将不相关进程纳入导出的匹配泄漏。

现有主机用例已运行并通过：`work/pmfix303-20261025/test_diagnostics303.py` 报 `PASS_HOST_ONLY`，覆盖 exact-name 边界、Java/native 混合块、分组件保留上限及用户 tombstones ZIP；该包得到 27 份 provider、0 份 app/server、5 份被排除，见 `diagnostics-test303.json`。这只是离线测试，不代表手机 logd/tombstone 生命周期已实机验证。

发现一个收集完整度边界而非跨进程泄漏：`:31-43` 的 provider PID 和 `:66-69` 的 app PID 直接接收 `pidof` 输出，再要求全字符串只含数字；若 `pidof` 返回多个空格分隔 PID，该轮 recent process log 会被清空/跳过。crash buffer 与 tombstone 两路不受此条件影响。当前 host test 未覆盖 `pidof` 多 PID 情况。

## 303 APK 构建结果

- APK：`work/pmfix303-20261025/build-output-303/303/leica-camera-0.303-build303.apk`
- SHA256：`3311200ea610a70bd3831a0fc9d75f467cd57bed23fc0230b37861e8e04e2c13`
- host validation：`work/pmfix303-20261025/host-validation-303.json`，状态 `PASS`。
- 从冻结 `app-src302` 做独立字节复制；pre-R8 只有 `LeicaFlavor.class` 的两个 build marker 变化。APK 归一化 DEX 等于 302；成员差异限于 Manifest、classes.dex 和签名；证书、Leica camera label、launcher label、LSPosed scope 与图标不变。302 输入前后 SHA 一致。
- APK 与报告：`work/pmfix303-20261025/build-receipt-303.json`、`source-freeze-303.json`。未封装 ZIP、未操作手机、未做实机验收。
