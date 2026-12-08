# 0.301 日志采集测试版（2026-10-25）

用户明确要求生成ZIP让他人测试，本轮授权直接封装。基线为冻结300：`work/legacy300-20261024/candidate300/module`，原厂来源17Ultra Nezha OS4.0.0.28。交付性质为远程取证测试，不是动态/实况照片闪退修复版，也不是新实机成像验收。

## 本轮变更

- App versionCode301、versionName0.301，显示/启动名称Leica camera、原有红白图标、项目证书和LSPosed作用域保持。除两个build标记外，归一化DEX与300完全相同；源码36文件是独立字节副本。见work/diagnostics301-20261025/host-validation-301.json。
- 日志支持短名和/odm、/vendor/bin/hw完整provider进程路径；先筛完整crash块再限大小；最多两份camera文本tombstone，每份至多512KiB；项目tag即时快照避免logcat文件缓冲。
- 新增相机App、当前及上一provider的PID限定近期logcat快照，每份至多2MiB；provider自动重启后保留上一PID快照至下次provider变化，按boot重置避免混用。不限于项目自定义tag，便于追踪缓冲区错误。只读日志，不读照片、不自动上传。
- 保留全部native脚本、11个精确profile、原厂APK、共享payload、per-device payload、RAW/CFA及调色字节。没有native补丁、动态开关行为变更或HDR/GainMap禁用。

## 测试与证据边界

真实ZIP32份文本tombstone回归：27camera选中、5非camera排除；长栈/连续块/精确进程名/空输入/部分块检查通过。Shell模拟验证provider重启保留上一PID、同PID导出不覆盖旧快照、boot变化清空和无效PID拒绝。均为主机检查，不保证设备logcat支持和实际root读取权限，已轮转的历史无法恢复。

Pudding4050的5份最新崩溃位于GainMap输入空对象，11份在CamX缓冲区导入失败；用户确认开启动/实况照片常触发。不能以这些栈归因Popsicle/17PM的独立SIGSEGV，不能用Pandora300实测替代301验收。17PM300真实失败仍未解决，其他机型保持原验收边界。本轮未访问任何手机，未读取当前锁屏状态，不沿用旧手机状态作为本轮确认。

本轮APK构建、签名、标签、资源/代码差异检查通过；模块runtime/install/payload索引、guard签名与P--check、controls.zip逐字节及shell语法核验由package_301.py执行，正式结果以完成后的301-package-receipt.json为准。

## 对方测试步骤

通过KernelSU/APatch安装本测试ZIP，重启确认版本0.301。在相同模式/镜头下，关闭动态/实况照片作对照，再开启复现一次；已闪退不反复拍摄。记下时间、M3/M9、倍率与动态开关状态，等待约20秒，在模块管理器点本模块“操作”。发送下载目录 `Leica-camera-diagnostics-latest.tar.gz`，尽快导出发送避免后续轮转。无操作按钮时，同路径也有自动导出，但需确认文件时间是本次复现之后。无须连接电脑；原片仍按用户实际问题另行提供，日志不自动读取照片。

## 输入、构建与保留

可复现入口work/diagnostics301-20261025/build_301.py、package_301.py；隔离输入app-src301、candidate301/module；源码/构建/host/module/ZIP收据均在该目录。ZIP在release301和根zip目录使用硬链接，不重复占用ZIP空间。未完成实机最终验收，301为测试交付，因此本轮不运行正式验收后的prune；保留292/300正式归档及301测试候选。后续修复需新版本，不覆盖301。

## 最终交付核验

ZIP：`/Volumes/d/18pm_camera/zip/Leica-camera-0.301-build301-Diagnostics-Test-KernelSU.zip`，909583726字节（约867MiB），245成员；SHA256 `109faa4f1ce56aeaab6d6a49e5239465222c7414d8d8a6cd3d3e76ee974eaa0a`。主机封装收据状态PASS_HOST_ONLY，所有ZIP成员读取校验与候选SHA逐项一致，runtime/install/payload索引通过，guard签名与P--check退出0，controls和sh语法通过。根zip交付与release301证据为同一硬链接。冻结300内容未变，成像文件全部相同。未进行手机操作或实机验收，nativeCrashFixed=false。
