# 0.302 原厂Final路由修正测试版（2026-10-25）

## 问题与修正

301远程测试已返回有效小米17/Pudding OS4.0.5.0诊断：4次新的GainMap输入空指针SIGSEGV，包含崩溃前provider日志与两份tombstone，未有最终照片验收。原消息的无后缀路径仍是旧300/PM文件；真正新增包是Downloads/Leica-camera-diagnostics-latest.tar(1).gz，SHA27670fa012f51ce7fbe817e21159f11cd6f3ab121c561e69b4dc16fd20ab0617。未要求用户重发已有文件。

已查明两个最新profile的Final选择器返回地址迁移遗漏：Pudding已守卫正确地址0x1ba5d0但prepare仍用0x1bd9c0；Popsicle已守卫0x14f130但prepare仍用0xc6430。共享selector仅真实caller等于初始化值才执行完整旧17U来源sourceFinal；因此原配置在这些已守卫调用点无法命中预期策略。Pandora及其余9个profile一致。Root原厂ELF验证BLR/return、BuildID、守卫窗口和实际shipping helper代码，未用猜测偏移。

302仅把两个最新profile各3处prepare/observer/diagnostic引用绑定到各自已有的legendPrunerVtableSpec.engineCaller。原始Final策略、helper二进制、所有入口/指纹/精确pipeline/所有权守卫保持；未修改HDR/GainMap开关、buffer格式、CFA/RAW、标定、调色、M3/M9策略。不能说这是手动调色或简单空指针跳过。302适配器只递增版本和build标记，301诊断继续保留。

源码分析与日志可证明该路由缺陷，但“这一个缺陷足以解释/修复全部实况问题”尚未实机证实。旧observer也错，所以没有source-final日志不能单独证明native未执行；结论依赖prepare、helper真实机器码及实际调用点共同证明。实况YuvEIS invalid-input-handle对应另笔114623任务，仍独立待查；目标114655实际live状态未被完整字段记录，不能仅从scene名推断。unsupported algotype=1亦存在于Pandora成功样本，不改该字段规避。

## 变更/验收边界

基线work/diagnostics301-20261025/candidate301/module；隔离overlay、APK和候选module在work/callerfix302-20261025。只改Pudding/Popsicle OS4050各三引用，其他9profile完整保留；原厂Camera/Editor、payload、profile payload-extra与所有RAW合同不变。App显示/启动名称Leica camera、原红白图标、签名、Xposed scope维持。安装平台仍HyperOS4+，底层精确指纹准入不放宽，未知目标待适配。

302是修正代码测试候选，不是实机验收成功版。Pudding301实际失败不能升级成302通过；Popsicle是同类静态缺陷修正，无302当前PM新拍。Pandora300的成功不跨版或跨机使用。K90/旧profile边界不变，M10R/K100/独立AI不恢复。本轮没有访问任何手机，没有云上传、没有测试解锁；手机当前锁屏状态未知，不以旧状态冒充本轮实查。

## 主机验证与复现

Root核对源/目标真实ELF和payload内selector原件；all11profile调用配置扫描发现仅两项不一致；Node语法与exact mode路由检查通过；基于生产selector.c的10个host场景证明旧caller转target、正确caller的M9/M3转source、普通图或错误caller仍转target。仅主机dispatch验证，不是相机成片测试。收据overlay-receipt302.json、root-overlay-review302.json和诊断目录caller-guard-audit.json互相绑定；不重编译/替换原nativehelper。

可复现构建入口prepare_overlays302.py、run_host_dispatch_302.py、build_302.py、package_302.py。最终APK与封装检查结果见host-validation-302.json、302-package-receipt.json。根zip交付与release302证据使用硬链接，不另存重复大ZIP。本轮未做实机最终验证，不进行正式验收后的prune，保留292/300正式归档及301/302测试。

## 对方测试

安装302后重启确认版本。先关闭动态/实况照片，M9主摄拍一张确认最终大图保存与相册一瞬标识；再开启相同开关复拍一次，记下时间、模式/倍率和是否乱码/闪退。已闪退一次不必反复拍摄。等待约20秒，模块“操作”导出下载目录的Leica-camera-diagnostics-latest.tar.gz；建议改为含302及拍摄时间的文件名再发送，避免同名旧包混淆。同时提供本次真正保存的原片以核验JPEG/RAW，而非只给quickview或smallPicture占位。M3/其他镜头与PM须各自验证，不能以单张主摄通过全部结案。

## 最终交付核验

ZIP：`/Volumes/d/18pm_camera/zip/Leica-camera-0.302-build302-Final-Caller-Test-KernelSU.zip`，909584064字节（约867MiB），245成员。SHA256 `f182ecb1cadb361fe5602502657fbb394e6e8a62685b5706e9228700bb9ffc1e`。主机封装、全部成员SHA、runtime/install/payload索引、签名/P--check、shell/JS语法与controls逐字节检查通过。Root复查ZIP内APK与host收据、两个overlay哈希和301诊断字节一致。冻结301未变，发布ZIP与release302证据为硬链接。302没有实机保存/增强验收，nativeCrashFixed=false表示未证实完整崩溃修复，不表示已知地址错误仍存在。
