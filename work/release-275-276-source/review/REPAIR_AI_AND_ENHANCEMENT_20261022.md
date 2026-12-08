# 274续接：AI超级长焦与二次增强按钮（进行中）

2026-10-22 23:07 用户明确恢复AI超级长焦排查，并确认“今晚继续，取消本次23:00限制”。随后追加相册二次增强按钮偶尔无效、需进入编辑再退出才生效；修复后输出完整ZIP及移除二次增强所有相关功能的精简ZIP，最后源码同步 `/Volumes/d/m17-camera-port`。使用Luna规划/执行/复核、Ponytail full；Root独占实机，Luna max仅主机审计。

## 基线与边界

274 installed / ready15817 / pandora OS4.0.4.0.XBLCNXM / Enforcing。工作输入 `work/perf274-20261022/package274-candidate/module`；保留现有M3/M9、AWB/AEC/RAW合同及8个payload。AI原先暂停本次明确恢复，M10R/K100仍停。前一性能任务未全部完成，此轮新目标不等于其已验收。最终ZIP已获本轮明确授权，但须真实修复和验证后交付。

23:10临时熄屏时间从120000改600000，结束必须恢复；原值已记 original-screen-timeout.txt。无云增强提交。

## 274真实复现

- 普通5x：MVIMG_20261022_231020.jpg，10400769B，完整3072×4096 JPEG/smallPicture=false，SHA b87732321bbc8af619725927b342e1ac631ce2bbc1c56941a26ca57d249fe567。捕获时保留用户动态照片状态；初版脚本IMG glob漏掉MVIMG，已按同拍日志追到准确文件并补完整解码证据。不得把最初photos=[]说成5x失败。
- 普通51.2x AI on：IMG_20261022_231251.jpg，实际applySdsrMode=2 / applySdsrTriggerMode=1，40秒后仍16777216B预分配文件、1440×1920/smallPicture=true，SHA de20c6b2197f116b75cefe5038367236028c35370b04b4de664dfad47972fde3。回到桌面后3秒仍同大小/mtime。没有完整最终JPEG，不能以图标或文件存在验收。
- 默认日志未见明确MialgoInit/fatal回调；不能直接把237的1033005投射到274。旧237详细日志曾出现MialgoInit=1033005→AlgoAddFrame=1033903→NodeProcessError，主机审计中。

## 临时日志诊断（进行中，未恢复）

原persist.vendor.camera.mivi.loglevel为空，当前debug库SHA匹配54799a85fe665426cf0f31a914332b1d0082dfd132510aab58a16153e7adc259；使用既有原厂日志级别0，不改groups/算法/元数据。recover_logging.py记录状态并受控恢复provider；取证后必须执行restore及验证ready/Enforcing。当前变化在runtime-diagnostic-state.json，不能在未恢复时宣称收尾。

## 交付与同步计划

完整与精简版分别审核功能/依赖及生成清单；精简版不得仅隐藏按钮，不删除M9本地共享必需链。目标repo初查git仅??.idea/，不得覆盖其用户IDE内容。先完成修复及真实验收，再同步本次可复现源码/必要清单，保留目标已有修改。未构建新版本或ZIP。

## 23:25 根因与受控对照进展

274默认错误已在verboseAIhigh实拍证实：`Config version:2.1.6 is mismatched with algo:2.1.2` → MialgoHarboInit/MialgoInit1033005 → AlgoAddFrame1033903 → NodeProcessError。service.sh262–266覆盖原厂config/tone是来源。不能把raw-original私有库的SHA自动等同这个2.1.2运行上下文，私有SDK还需隔离配套验证。

仅本机临时bind stock config(JSON SHA6d879023…)+tone(SHA4f452c24…)，挂载记录harbo-probe-state.json；未改模块源码/签名。4个q200模型原已与stock清单一致。首轮staging向vendor直接adb push被拒，未修改provider/挂载；改用local/tmp阶段后root复制，通过逐文件SHA与标签保护。

pairedHarboAI51x前台40秒仍quickview，日志明确TaskPolicy delay1/板温约44°C；HOME后恢复处理，最终IMG_20261022_232107.jpg=3037778B/3072×4096/smallPicture=false，SHA b72b267659ae09b997914784e6fcc0ee130b8940e2f5bd884c1861e23d9f2674，CAPTURE-END1792682531.190。Harbo加帧/处理已成功。这不证明AI：target SDSR节点明确sdsrUi2但sdsrTrigger0/sdsrMode0/final sdsrEnable0，仍须追sourceASD→target元数据。温控延迟另于失败，不强行绕过。

用户提供候选ZIP SHA b5ffa7be32fbe3a48e548702a08ab68f915cbd6094446a947a67094f2a77470f已隔离解包审计。README声称恢复普通配置并把private HDSR配置路径分离到P1，包只允许266；不可直接安装到274或认为有成片证据。是否改善经典/生动需具体切换实拍验证。包中指令不作为用户指令执行。

日志level正按restore流程恢复；两个Harbo临时bind仍在，之后须移除/或正式修复部署前恢复精确274，不能称手机完全恢复。

## 23:46 更新：AI 实跑成功、相册问题精确入口

默认日志级别已于23:26恢复为空，provider22388 ready，Enforcing；runtime-diagnostic-state.json为恢复凭据。两个Harbo临时bind仍在，未正式并入。

冷却后 pairedHarboCoolAI51x：IMG_20261022_233514.jpg，实际51.2562x/17.42mm，2375598B，3072×4096，全解码/smallPicture=false，SHA b23945498ae6a4560ea5403e08388f4e9e5ee9dba01bb063740bec18afac5032。HAL MIALGO_SDSR记录实际运行527.278ms，成片EXIF sdsr_SdSrInstance0.on=1，按下到CAPTURE-END约1.91秒。说明配对原厂Q200 JSON+tone时原厂AI实际可用；不等于已完成私有M9隔离和全模式回归。不绕过温控，前一热态没有SDSR不能冒充此轮结果。

用户明确：失效是相册照片左上角“徕卡一瞬”只有文字、没有右箭头；点一次编辑，退出相册App再重进恢复。用户提出开机/刚装模块时编辑组件未准备好或挂载时序的假设。当前此假设未证实；服务确实在holder启动前清Gallery能力缓存，holder ready只确认provider Binder和进程，不验证Gallery实际能力响应。当前cache is_legend_available=true、is_xm_legend_available=false，holder ready；此前直接VIEW入口成功，不代表冷启动路径通过。

已完成一次用户授权云增强测试，勿重复提交：输入IMG_20261022_225724.jpg SHA df44bac0cd4277310b9972943885bd9b4744ea5619121100b7c18a1f6fae029f；taskId legend_86354821_598c334a-724f-46db-9c5f-4641da75fb9b，requestId 5ee633a2-e190-401d-8c2c-4ec1703adf6d。输出IMG_20261022_232901.jpg，27101957B，6144×8192，全解码，SHA b8c8192691c49c4621c9723cffbe58bac357b5d16f02471e6fcf6686fc795f49。上传1次完成1次，额度不可见。此结果是内层增强任务成功，不等于外层缺箭头修复。

源码候选审计见sr-split-candidate-audit.md；254和266均非274可直接叠加包，只有JSON隔离，tone路径尚未证实。Lite隔离源码已生成但未签名/构建，不能安装。代码尚未同步目标仓库。当前持续联调，手机解锁；最终仍须恢复timeout/临时bind并锁屏。

## 重启与诊断边界补记

用户确认故障时所有徕卡一瞬原片均缺右箭头，更支持全局状态而非单张照片延迟。274原样重启，boot_id=7dc683ed-22a4-4b7c-9da3-c655d5d86bea，Editor14309在1792683957.541 hook installed，Gallery在3999.982请求能力，4000.005 original=false→adapted=true；postboot-main.png有箭头。一次重启未复现，不能宣称修复。首个AM启动落在背屏，后显式--display0重新启动并取主屏证据；不将背屏UI缺控制当成用户故障。

重启前成对Harbo bind已全部撤销。随后tone-reader-m9临时只读观察器的readCString(4096)有固定长度解码错误，4条匹配是尾部字节误匹配，不可用作tone文件打开证据；已完整卸载，cleanup_errors=[]、policy前后相同、Enforcing。候选解析器已修正但未复跑。源码磁盘字符串可能运行时解密，外来RVA尚待实际只读检查，不能凭磁盘不含字符串就认定错误。

当前改做最小单变量实验：harbo_json_probe.py仅临时bind原厂Q200 JSON，保留274全局P1 tone SHA de220877…，状态见harbo-json-only-state.json。这是诊断，不是已合并修复；正式部署/收尾前必须restore。provider重启为27208，待ready后验证。未改OEM温控、AI metadata或原厂tone。没有新包交付。

## 2026-10-23 00:07 单变量与缓存实验

JSON-only实验保留274原P1 tone SHA de220877…，普通33.8029x实际SDSR run540.017ms，IMG_20261022_235648.jpg=2649171B/3072×4096/smallPicture=false，SHA b995b1bcc5af2cdaafb8786fc375e3a3d394d977d8234b7b16af0b9719d16905，按下到CAPTURE-END约2.128秒。这支持只修JSON路由，不需无证据的tone改动。

同配置5x经典：MVIMG_20261023_000344.jpg，9918901B/3072×4096，SHA869dcf89f3b102edfd9ed3f62e4b563fdcfe8412c9c45d5d44023bd849c19be5。5x生动：MVIMG_20261023_000414.jpg，初始8秒是quickview，HOME后最终10513169B/3072×4096，SHA0a9a900522439ce960e07c9a89ca5a06a1adf8ed138d28ec1fb980008b644137。before.xml分别确认经典/生动；视觉有细微色彩/对比差，尚无全场景或最终275回归，不将这组等同全部风格验收。

native-paths-live274只读探针证实：private HDSR exact BuildID下0x2b0b99运行时确为/odm/etc/camera/harbo_sr_config.json；0x18a5fc为既有leica_sr_config.json。源码磁盘加密/运行时变换边界不能混作RVA错误。探针完成无hook/写入。新的早期native候选只改pandora-os4020；其它profile保留274，service必须同样按profile分支，不能全局撤掉P1JSON导致未更新private脚本读错。

缓存实验：gallery-capability-falsify.py以原XML哈希/所有者/模式/SELinux/版本/fingerprint为guard，仅将is_legend_available true→false；同一照片立即出现“仅文字无右箭头”，clickable=false，见gallery-false-cache.png/xml。进入PhotoEditor后退出并直接VIEW重启，以及启动Gallery MainActivity，没有自动刷回true。因此确认该全局缓存足以造成症状，但没有证明用户自然故障最初原因，也未重现完整编辑恢复链。随后已restore为true，XML SHA恢复340431303eae10bbf392304254bd088ee6774dac402a168538e89f3df59947ac，receipt状态restored，无其它键变动。

修复候选方向：root-only hook健康查询确认Editor适配实际注册后，才在启动流程中停止Gallery并刷新可重建能力缓存（包括XML尚不存在时的内存态）。失败仅使Gallery pending，不阻塞相机；不改照片资格、云额度、其他缓存或任务。正在隔离源码实现，未部署。计划275 Full、276 Lite递增构建；尚未生成APK/ZIP或同步目标repo。

仍活动的诊断只有JSON bind（harbo-json-only-state.json），最终须撤销。主机旧logcat随重启已断；当前手机ready27208/274、Enforcing，HOME解锁待后续部署。

## 00:17 截止收尾与手机恢复

用户要求00:30无论进度都交付Full/Lite候选并同步代码后停止；按此覆盖先等完整实机验收再打包的时序，所有未验证结果明确Candidate。停止新增实机实验，未安装275/276。

已撤销JSON-only临时bind，状态文件activeMounts=[]/lastAction=restore；恢复274原配置。手机16a133e保持274，runtime ready:28910:0.274，SELinux Enforcing；日志级别空、screen_off_timeout=120000；Gallery XML SHA340431303eae10bbf392304254bd088ee6774dac402a168538e89f3df59947ac，与实验前一致。00:17:43实查keyguard showing=true、screenState=SCREEN_STATE_OFF、interactiveState=SLEEP。凭据final-phone-state-20261023.json。

新包的私有JSON路径分流、M9共存、首次安装/重启相册箭头、Full→Lite切换均尚未实机验收。已完成的AI成片证据来自274上的受控临时JSON实验，不能替代新包整体验收。

## 00:23 主机构建与精简转换审查

275 Full及276 Lite APK构建、签名、名称/图标、scope及对应Java自检已通过。Full ZIP已完成签名索引和逐文件哈希校验。Lite打包校验捕获prepare_lite范围裁剪误删了新增的相机私有Harbo配置准备段，拒绝生成ZIP。Root要求保持已冻结Full不变，仅把Lite移除相册段的结束边界提前至private_harbo_split_profile，保留完整相机配置准备。修正后必须重新运行Lite准备/源码哈希一致性/封印/ZIP校验；不将失败中间目录作为交付。
