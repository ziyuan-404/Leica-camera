# 0.436 长焦偏色测试版

基于已交付的 0.434，面向 pudding（小米17）、pandora（17 Pro）、popsicle（17 Pro Max）、myron（K90 Pro Max）共用 Editor V1 `Legend.M9` 的真实长焦 `sensorType=3`，在已验证的旧分支之后，根据当前原片与增强图的色彩差异有界估计残余校正。旧色彩及主摄/超广角路径保留；精确 Editor 签名、元数据、设备、几何与颜色空间守卫保持。参考不足时跳过；低纹理、检测到影调专属变化或明显画面偏移时不做新增校色，小范围运动和局部错位仍有误判可能。

## 离线证据

- 生产 Java 色彩计算与宿主 Android 图像模拟：用户小米17长焦图的目标墙色组色相绝对误差中位 13.15°→8.86°；历史17 Pro长焦样片黄组 19.38°→12.25°，但该组约5.17%像素误差增加超过2°，另一个17 Pro场景有约6.39%的青蓝像素误差增加超过2°。这些是原片作为参考的缩图代理，不是色卡或主观画质验收。结果 `work/tele-corpus435-20261114/replay/candidate-results-768-guard.json`。
- 多色合成图单独改变曝光、gamma、裁切或所测平移没有触发新增校正；gamma加暖偏色仍可触发，记录 `work/tele-corpus435-20261114/replay/synthetic-color-guard-results.json`。另一周期纹理位移实验中小位移仍可能触发，不能保证任意错位均被拒绝。
- 生产入口通过 Editor/Android mock 验证四机、Pandora 4.0.4/4.0.6 已识别长焦、横竖屏、缺中性样本回退、无效 metadata/签名/几何/色域拒绝、纯影调与位移守卫。运行 `python3 -B work/tele-color436-20261114/host-guard-checks/run_checks.py --candidate work/tele-color436-20261114/app-src --tele-routing`。这不是实际 Android 应用端到端验证。
- 同一 6144×8192 图像在主机 Java 回放中，0.434 因跳过约0.97秒/477MB峰值，候选处理约4.86秒/695MB峰值。计时含 JVM 启动、RGBA 读写，不含预先 Pillow JPEG 解码；不可作为手机实际性能。全图 direct buffer 与可能的可变位图副本可能增加内存占用及增强耗时，未验证不同手机的内存压力。见 `work/tele-adaptive435-20261114/README.md` 和 `bench-full.json`。

无本轮手机、云端操作，17 Pro Max 和 K90 Pro Max 缺可验证的当前长焦原片/增强图配对；不能称四机全部真实色准合格。0.435 是中止构建的内部候选，未发布 ZIP；本版不宣称修复标准版既有停用状态。

交付 ZIP：`zip/Leica-camera-0.436-build436-Telephoto-Color-Test-KernelSU.zip`，SHA-256 `f8286a8c7981eee3a72ecc502b73be5ba553ba985f07edfcad3c3c6aaaf6f3e8`，990,004,704 字节。模块签名、安装/运行校验索引、351个 ZIP 成员及16套配置离线检查通过；免模块激活流程保留。APK SHA-256 `86a137a232bb89ad2c612dfefe5874d773a0198bbb90f83296c903f173758659`。完整收据：`work/tele-color436-20261114/package-receipt-436.json`。
