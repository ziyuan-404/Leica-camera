# 0.309 K90PM RAW核心库守卫修正测试包

用户在确认308日志根因后明确要求打包测试。已从冻结完整308叠加审核过的守卫修正，构建309/0.309实际APK和模块并交付。

## 交付

- [Leica-camera-0.309-build309-K90PM-RAW-Guard-Test-KernelSU.zip](zip/Leica-camera-0.309-build309-K90PM-RAW-Guard-Test-KernelSU.zip)
- SHA256：`ed260ce002f278af5a3c3fe7cea2cd90ac00efddf2d5e4942393a291bbf6da56`
- 917,836,255B，约875.3MiB，263个成员；同目录提供`.zip.sha256`。
- 项目`zip/`与本轮`work/rawguard309-20261026/release309/`使用硬链接；旧308/307归档不改。
- 实际APK和模块版本309/0.309，应用/启动入口`Leica camera`、原红底白字图标、签名证书及作用域不变，作者`酷安kobbin`。
- APK SHA256：`c3b0b740170a7eba215a9aed98fa275c24226bebf0b5742526b039a4eae7f0be`。

## 修正范围

仅修正`myron-os4050/scripts/raw-cfa.js`中漏更新的空格格式核心库BuildID：旧OS4040的`ab980e142c68389da6ae0d9907870f96`→OS4050真实`c2375cdf57bb93826dda597c6c1238b0`，scope文字同步OS4050，coverage的脚本SHA同步。

仍要求真实机型、精确库路径、扫描首0x1000范围及恰好1次匹配；没有跳过RAW阶段或接受任意固件。RAW/CFA算法、SDK守卫、覆盖表、savedOutputContracts、标定/调色/模型/原厂载荷不变。其他11个profile及Myron其余文件全部保持308字节。完整307的编辑任务历史兼容和完整308功能保留，不混入Lite。

308回传显示该守卫拒绝导致会话失败并触发既有服务恢复重启；旧OS4040 AWB崩溃不能归到308，修正也不宣称修好旧AWB崩溃。根因详[308诊断](DIAGNOSIS_0308_MYRON_RAW_GUARD_20261026.md)。

## 真实主机验证

- 37个Java源文件由308独立复制，构建前后字节不变；预R8类仅`LeicaFlavor.class`两处版本标记变化，规范化DEX与308相同。APK清单/DEX/签名之外成员与308完全相同。
- aapt/apksigner验证309实际版本、名称、启动入口、图标映射、签名证书和作用域。`EditorTaskHistory.main`作用域/嵌套/门禁/线程隔离自检通过。
- 在**实际candidate309目录**重跑9项生产守卫测试：旧308+真实OS4050 ELF头复现拒绝，修正+OS4050通过，旧固件/未知core/未知机型/缺模块/错路径/重复ID匹配拒绝，旧脚本+旧固件作为正对照。扫描使用真实新旧ELF首0x1000字节，Frida扫描为限定主机桩，不冒充实机加载。
- `node --check`、全部根Shell语法、runtime257/install2/payload1索引、封签、controls及实际`P --check`通过。
- 与冻结308的完整差异白名单仅版本/说明/来源/controls/索引/封签及上述2个profile文件；原308、根payload、原厂Camera/Editor、所有其他profile/成像字节保持不变。
- ZIP263个成员逐项验证清单、SHA256、完整读取CRC、长度及权限后交付；未用虚构设备验收记录替代主机测试。

运行索引SHA256：`1e09dc40d40408379d7f9966977c0e938455a60af19ee3a0cf1903001655b82a`。

## 冻结输入与续接

目录`work/rawguard309-20261026/`包含`app-src309`、`build-output-309/309`、`candidate309/module`、`build_309.py`、`package_309.py`、`source-freeze-309.json`、`build-receipt-309.json`、`host-validation-309.json`、`assembly-receipt-309.json`、`guard-regression-309.json`、`309-package-receipt.json`及ZIP硬链接。

后续从冻结309模块与源码继续，不能仅重跑旧Myron生成器而重新遗漏空格格式守卫。309已占号，下一构建>309先查号。

## 未验收项和手机状态

本轮无手机/ADB/解锁/安装/拍摄/云操作，当前锁屏状态未观察。309仍待K90PM OS4050真实测试：先确认不再`failed:...:raw-cfa:1`、runtime稳定ready、相机可稳定打开，再检验各实际镜头最终JPEG/RAW及编辑返回。此次守卫修正没有实机成功证据，不称全部闪退、缺RAW附件、旧AWB问题或全算法/颜色一致性已解决。

原厂内部BSS/变长比较动态语义及既有其他机型问题保留；AI/M10R/K100不恢复。不在实机验收前清理历史正式发行或必要构建输入。
