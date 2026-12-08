# 0.437 小米17长焦与专业录像测试版

基于 0.436，包含三项有界实验。没有连接手机、提交云任务或进行手机录像/拍照验收。

1. 长焦原片白平衡：只调整 pudding-os4060 私有 payload 的两个长焦传感器中各一条 mode4/module22/feature7 M9 AWBPreference，完整标签保留，原 30550B payload 替成该 profile 的主摄 M9 payload，六组 grid 的红/蓝偏好数组归一化；40 个 tar 成员除目标两条记录外数据和元信息保持。其他设备/固件、其他镜头、RAW、CFA、AWBCCM 和其他标定保留。候选及收据 `work/tele-main-audit-20261114/tele-awb-experiment.json`。对用户场景未证实选择了该记录或其增益方向；历史 Pandora 271→272 同时改变过其他 native 路径，272→273 也改变 AEC，不能证明它单独改善图片。可能改善、无效或加重偏色。0.436 可回滚。原 0.436 所有机型二次增强色差实验保留。
2. 专业录像倍率：原 APK 的 mode180 原始倍率表 `[0.6,1,3.2,4.3]`；仅 pudding、当前后摄、精确模式及相同完整表命中时，hook 共享 `com.android.camera.data.data.i.U(int,boolean)` 的返回值，克隆后把中间的3.2替为2.6，首尾/其余值保留。原 APK 静态链从 ToggleView 点击→i.H→i.U 获取具体浮点→zoom manager 的 setZoomRatio；未证明 manager→Camera2 request、物理镜头或防抖视场。若运行时数组不同、前后摄状态不同或路径未命中则保守跳过。U 还有其他消费者，端点虽然不变，中间选择项仍可能影响相关消费方；手机运行与切换缓存未验证。测试 `bash work/provideo-zoom-candidate-20261114/run-host-test.sh`。
3. 安装兼容与诊断：修正 abi-context 对 runtime status 的读取路径；为 stock-view 临时目录创建、挂载和清理添加错误及阶段证据。9项宿主故障注入保持旧返回值、ABI 判定和哈希检查，运行 `python3 -B work/diagnostics-stock-view-20261114/test_platform.py` 和 `python3 -B work/diagnostics-abi-status-20261114/test_status.py`。用户0.432安装输出为 `unsupported:stock-view`、仅安装诊断，五行兼容日志与 mkdir 失败模拟一致但不是根因确认；该诊断增强不能绕过校验或声称修复安装故障。

APK 编译和各测试是宿主模拟，用户小米17仍需安装并重启后验证；如安装依然报 stock-view，请保留完整安装页面输出，并通过模块操作导出 compatibility 和诊断包。除 pudding-os4060 两个 profile 文件外其余 profile 保持字节一致，严格运行封签及配置检查。

录像运行诊断局限：当前只有倍率表严格命中并发生替换时记录 `HAL_PRO_VIDEO_ZOOM`；没有该日志不能区分是不同倍率表、前后摄状态、hook 失效还是日志未保留。宿主额外以 Xposed/Android 替身调度真实 U after-hook，覆盖两种布尔参数和前/后模式，但不等同真实框架或 Camera2。

ZIP `zip/Leica-camera-0.437-build437-Color-Video-Diagnostics-Test-KernelSU.zip`，SHA-256 `0e1dd7a5bb9194307c2e87ac2d891a0f9b6605f5da9855a58e97e28494dbbf51`，990,007,322 字节；APK SHA-256 `bf2af5f0ace10929620df7de42aa53bb9b27316ffad0a28a90a3f6051509d030`。351 成员、签名、运行及安装索引、其余 profile 不变和 16 套原厂视图主机检查通过，免本模块激活码保留；收据 `work/camera-update437-20261114/package-receipt-437.json`。
