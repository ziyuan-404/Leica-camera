# 0.432 四机二次增强色彩测试版

[KernelSU 测试 ZIP](/Volumes/d/18pm_camera/zip/Leica-camera-0.432-build432-Multi-Device-Enhancement-Color-Test-KernelSU.zip)，990,001,134 字节，SHA-256 `b3b7cb3ca946134651533e54d361251023a94275cca686682b0205ee8b67bd6f`。

四款已适配机型的小米原厂 V1 M9 附件增强加入同图测色校正。按原片中性区域与增强结果的色差估计红绿、蓝绿比例，在至少三个亮度区间出现同向明显偏差时有界校正。小米 17 Pro 已验证的旧校正路径保留。颜色估算在增强图色彩空间进行。四机配置、免激活与 0.430 首帧优化沿用 0.431。

此次输入为小米 17 三对照片。主机对 ZIP 中真实原片及增强主图运行生产 Java 校正代码，超广中性区域 R/G 为原片 0.995、增强后 1.184、回放校正后 1.000，B/G 为 0.977、0.933、0.973。主摄和长焦在当前样本未触发中性色门限。两者增强后偏暗的亮度差异仍存在。 [回放记录](/Volumes/d/18pm_camera/work/enhancement-color432-20261113/host-replay/measured432.json)

四机 16 套安装配置离线回放，APK 与模块签名、索引、351 个 ZIP 成员、旧激活标记检查均通过。 [打包回执](/Volumes/d/18pm_camera/work/enhancement-color432-20261113/package-receipt-432.json)

主机回放使用宿主 JPEG 解码、色彩转换和近似 Canvas，覆盖真实照片与生产校正数学。没有运行原厂 Editor 真实界面、真实云请求或各机型安装。增强结果的亮度和 HDR 增益图保留差异需通过设备回传验证。 [回放方法](/Volumes/d/18pm_camera/work/enhancement-color432-20261113/host-replay/README.md)

真实 APK 的编辑器接入类和 M9 附件类型已按 SHA 绑定检查。独立宿主测试覆盖四机入口、三摄、V1/V2 类型区分、缺失元数据、弱色偏和无足够中性色样本。纯红偏、蓝偏以及颜色正常的合成回归通过；旧版主摄历史样本的 0.431 和 0.432 校正输出逐字节一致。[测试脚本](/Volumes/d/18pm_camera/work/enhancement-color432-20261113/host-guard-checks/run_checks.py)
