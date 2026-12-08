# 0.303 17PM拍照复核测试版（2026-10-25）

用户要求再次检查17PM拍完闪退、相册不显示徕卡一瞬，并输出下一ZIP。本轮使用Ponytail full，从冻结302继续，未连接或操作手机。

## 已有证据与判断

Downloads中现有PM诊断仍是300版、2026-10-24的记录；带(1)后缀的新包是小米17/Pudding301，不能当作PM栈。本轮未收到302的PM新日志，用户随后异步确认反馈来自“300 或 301”，因此不属于302修正后的失败证据。

此前17pm.zip中的IMG_20261024_210928.jpg只有1080×1440、smallPicture=true，文件填充至16MiB，缺少Legend.M9及RAW附件，是预览占位文件而非完成的M9成片。相册缺标识与内容不完整相符；不向Gallery伪写1078、不给占位图伪造附件。PM provider SIGSEGV已由旧日志证明，但该原片与21:05:32崩溃不属于同一快门事件，不能冒称同拍根因已定位。

302已纠正PM OS4050原厂Final选择器旧caller0xc6430与实际guarded caller0x14f130不匹配，三处引用均绑定既有engineCaller；303完整继承。再次核查Final/vtable/guard及迁移生成器，没有找到另一处可以证明的PM native错误。Pandora与Pudding证据不升级为PM验收。未来不可从旧canonical生成器重建抹掉302修正。

## 303实际改动

只新增诊断修正和版本封装：旧crash及tombstone过滤只接受provider，会漏掉com.android.camera自身native/Java崩溃和cameraserver。303增加这两个精确相机组件，Java按FATAL EXCEPTION/Process块筛选，拒绝近似包名；每组件最多2份文本tombstone，各不超过512KiB，保留provider原有2份容量。crash总上限512KiB，仍可能截断超长历史，不能保证恢复已轮转日志。旧provider当前/上一次PID保留逻辑不变。

所有11个profile及原厂算法载荷、Camera/Editor APK、CHI、RAW/CFA、标定、调色、实况开关与302逐字节相同。303没有额外native成像修复；若PM已安装302仍失败，303的成像路径相同，须用本轮新增App/server诊断继续定位，不能保证本包能消除闪退。

## 主机验证

- 现有32份真实tombstone仍识别27份provider，排除5份无关应用；长栈、native/Java混合块、精确进程名、后缀近似名拒绝、每组件上限、旧格式进程头和shell语法通过。
- APK303/versionName0.303；应用及启动名称Leica camera、红白图标、签名、scope与302一致；归一化DEX与302一致，pre-R8只有两处build标记变化。构建前后冻结302输入哈希一致。
- 封装要求全部文件SHA、runtime/install/payload索引、P--check、shell、controls及ZIP成员检查通过；结果与SHA见下方最终交付收据。

构建与证据在work/pmfix303-20261025：prepare_diagnostics303.py、test_diagnostics303.py、build_303.py、package_303.py、diagnostics-test303.json、host-validation-303.json、303-package-receipt.json；冻结app-src303/candidate303/module。下轮修改递增304。

本轮未访问任何手机、未解锁或云上传；手机当前锁屏状态未知。无303实机保存、RAW、相册标识或实况开关复拍验收。保留292/300正式归档及301/302/303测试，未执行最终验收prune；交付ZIP与证据使用硬链接。

## 对方测试

安装303重启后先关实况拍M9主摄，再开实况复拍，记录时间和是否闪退；闪退一次即可。检查最终大图保存与相册一瞬标识。等待约20秒，用模块操作导出新诊断，建议重命名为含303/拍摄时间的文件名，连同本次实际保存的原片发回。下一步核对PM自己的sourceFinal进入/返回、App/server/provider崩溃、最终JPEG/RAW和Gallery分类；不拿预览占位当成功。

## 最终交付

ZIP：`/Volumes/d/18pm_camera/zip/Leica-camera-0.303-build303-PM-Capture-Test-KernelSU.zip`，909584195字节（约867MiB），245成员。SHA256 `9ed158b674aeb79b04e42b18c2af018cc52dd957abc7e55849626fb94a785c6d`。所有成员SHA与索引/签名校验通过，发布ZIP与release303证据为硬链接；冻结302不变。Root复查了封装APK、11个native profile、诊断脚本和版本。

补充静态审计：PM_REVIEW303.md指出4050早期生成器产物原有正确caller，300冻结产物三处过期，不能把遗漏直接归罪于update_native生成函数；302修正保持有效。既有pidof多PID时recent日志跳过的边界未改，crash/tombstone通道仍可采集。


## 用户后续确认：17PM反馈版本

用户异步回复明确选择“300 或 301”。因此本次17PM拍完闪退/缺徕卡一瞬标识是302修正前反馈，不属于302或303实机失败证据；300与301具体哪一版仍未区分。直接测试已交付303（继承302精确Final caller修正与新增诊断），等待PM本机实际成片/原片/同拍日志；没有新增代码或重打包。
