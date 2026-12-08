# 机型与实际摄像头 RAW 开发合同

用户于2026-10-17指定：确定好的机型和摄像头固定到MD，以后按合同开发。本文件是后续相机适配、CFA生成器和回归审查的共同入口；各机型账本保留完整原片/结果SHA和任务证据。新增证据可修订合同，但不能无记录地统一覆盖或退回旧转换。状态尚未通过的项目不称为成像兼容。

## 识别规则

1. 先匹配真实设备代号、原厂库/配置摘要和实际profile，再匹配M9的 `sensorType / sensorMode / rawType / width / height`。系统版本名称本身不足以准入。
2. `sensorType`、厂商JSON的 `PhysicalId`、Camera2的 `activePhysicalId` 是不同命名空间，不互相代填。后摄角色在本项目SDK中为1主摄、2超广、3长焦，仍需具体设备证据确认。倍率、界面“微距/广角”名称和拍摄请求中的逻辑焦距不能代替最终活动镜头。
3. 枚举为0=RGGB、1=GRBG、2=BGGR、3=GBRG。输入 `rawType` 是实际StartParam/physical Bayer准入值，**不等于最终保存RAW已经具有该排列**。Legend.M9.meta常省略rawType和sensorMode，省略不表示JPEG证明它们为0。
4. 下表针对M9最终序列化保存RAW。物理输入metadata保持原值；不靠改metadata掩盖像素排列。CFA合同只描述排列与转换；独立获准的AWB/AEC实验另行记录，不借颜色补偿扩张RAW/CFA合同。

## 已确定合同与验证边界

除注明外，形状均为4096×3072、MIPI10每行5120字节；所有尺寸/所有权/SDK指纹守卫继续生效。

| 机型 / profile | 实际摄像头与精确准入 | 最终保存目标和操作 | 证据状态 / 不可扩大结论 |
|---|---|---|---|
| 小米17 / pudding-os4020 | 长焦；sensor3 / mode0 / raw3(GBRG) | 工程目标BGGR；候选水平相邻像素对交换 `horizontal` | OS4020历史日志证明输入元组及旧identity执行，不能证明修正已运行。BGGR依据nezha原厂保存RAW参考；蓝衣诊断支持水平修正但无匹配固件/输入元组。标准17修正后新拍待验收。已观测activePhysical4，JSON PhysicalId2，不可混写。[17账](xiaomi17.md) |
| 小米17 / pudding-os4040（静态候选） | 长焦；候选sensor3 / mode0 / raw3(GBRG) | 候选BGGR / horizontal，依真实准入值启用 | 新ABI和静态配置核验完成；蓝衣原片sensor3及水平诊断跨机增强恢复正常，但照片省略mode/rawType且无匹配固件/运行日志，不能证明OS4040精确照片路线或本机新拍通过。runtime/imageVerified仍为false。[17账](xiaomi17.md) |
| 小米17 Pro / pandora-os4050（282） | 超广；本机sensor2 / mode0 / raw0、4096×3072，activePhysical3/2.57mm | GRBG；连续X相移 | 23:09本机M9完整JPEG+RAW、转换日志与容器摘要核验；M3同镜头完整保存。尚无本次增强。[本轮](../../PORT_NEZHA_OS4050_20261023.md) |
| 小米17 Pro / pandora-os4050（282） | 长焦；本机sensor3 / mode0 / raw2、physicalBayer2、4096×3072，activePhysical4/17.42mm | BGGR；保留原RAW，不执行主摄/超广转换 | 23:09本机M9最终RAW及JPEG保存、实际SDK元组/物理镜头核验；M3同镜头完整保存。新固件独立证据，不从PM套合同，尚无本次增强。[本轮](../../PORT_NEZHA_OS4050_20261023.md) |
| 小米17 Pro / pandora-os4050（282） | 主摄；实际日志sensor1 / mode0 / raw0(RGGB)；4096×3072 | BGGR；连续XY相移 `phase-shift`，继承精确合同 | 2026-10-23本机M9完整JPEG与RAW容器保存，实际转换日志命中；原厂声明前缀SHA匹配。无本次云增强，无mode2/超广/长焦验收。M3最终帧延迟600秒后保存，无M9 RAW合同扩张。[本轮](../../PORT_NEZHA_OS4050_20261023.md) |
| 小米17 Pro / pandora-os4020 | 主摄；sensor1 / mode0 / raw0(RGGB) | BGGR；230改连续XY相移 `phase-shift`，替代旧 `full` | 229伞二瞬梳齿反馈；230原片离线BGGR对照支持恢复空间连续性，C输出与独立完整帧参考逐字节一致。**无230本机新拍/原厂增强验收**；照片meta省略mode/rawType，不能借照片补造精确运行元组。[230记录](../../RELEASE_0230_20261018.md)、[17Pro账](xiaomi17pro.md) |
| 小米17 Pro / pandora-os4020 | 主摄；sensor1 / mode2 / raw0(RGGB) | BGGR；238由 `full` 改连续XY `phase-shift` | 2026-10-19用户237同拍日志明确1/2/raw0与full命中；撤销full后XY原片诊断增强网格明显消失，实际C全帧等价。238本地新拍仅mode0；mode2新拍未验收，不跨机扩张。[17Pro账](xiaomi17pro.md) |
| 小米17 Pro / pandora-os4020 | 超广；sensor2 / mode0 / raw0(RGGB)；已观测activePhysical3、2.57mm | **GRBG**；历史209为horizontal；本轮连续X相移候选替代pair交换，见下述相位定义 | 209本机新拍并云增强确认GRBG目标；本轮当前17Pro OS4040/225新拍200335再次明确sensor2/mode0/raw0与full→BGGR（完整pack日志），225/226回退为回归，不得沿用。**227本机新拍201354→增强201517已通过X实现验收**：实际提交/完成各1次，原片RAW/日志均核对，结果未见整幅紫色。详[本机新验收](xiaomi17pro.md)。不扩张到其他机型/元组。[209证据](../../REPAIR_0209_ULTRA_CFA_20261015.md) |
| 小米17 Pro Max / popsicle-os4020 | 主摄；sensor1 / mode0 / raw0(RGGB) | BGGR；连续XY相移 `phase-shift` | 226修正二维pair交换造成的空间梳纹；原片派生诊断单次跨机增强通过；非17PM新拍验收。[17PM账](xiaomi17promax.md) |
| 小米17 Pro Max / popsicle（OS4.0.0.44.XPBCNXM，module/helper229） | 主摄；sensor1 / mode0或2 / raw0(RGGB)；4096×3072 | 候选BGGR；新拍mode0/2均对native RawPack输出直接应用一次连续XY相移 `P`，不先执行full `T` | 239同固件诊断日志选中`popsicle` profile：mode0旧脚本执行full；mode2旧脚本guard跳过、RawPack本身成功但无CFA转换。旧mode0保存原片仅用P(T(F))作诊断，单次跨机增强后Root确认叶片/楼体网格消失；旧mode2保存RAW的P(F)诊断增强后颜色恢复。均非PM修复后新拍/本机增强验收。不可套用`popsicle-os4020` mode2 identity。详[17PM账](xiaomi17promax.md)及[239离线审计](../../work/repair239-20261019/pm-audit/PM-RAW-239-audit.md) |
| 小米17 Pro Max / popsicle（OS4.0.0.44.XPBCNXM，239） | 超广；sensor2 / mode0 / raw0(RGGB)；4096×3072；activePhysical3、2.57mm | 候选 **GRBG**；对native RawPack直接连续X `phase-shift-x` | 用户0.7 ZIP同拍16:33:57/58证据，239主摄guard漏超广；原片派生仅X、单次跨机原厂增强IMG171825后大面积紫色消失。240/242继承精确候选，无PM安装后新拍验收，不扩展其他元组。[本轮](../../REPAIR_0242_M9_LENS_PRO_PIXEL_20261019.md) |
| 小米17 Pro Max / popsicle-os4020 | 超广；sensor2 / mode0 / raw0(RGGB)；2.57mm，已观测activePhysical3 | **GRBG**；连续X相移 `phase-shift-x` | Camera.zip衣柜原片匹配日志，派生诊断单次跨机原厂增强后偏紫消失；微距ZIP的191309同精确元组已覆盖，但未重复增强该微距副本。不能将微距记作长焦通过。[诊断收据](../../work/os4040-20261017/popsicle-cfa-candidate/receipt.json) |
| 小米17 Pro Max / popsicle-os4020 | 长焦；sensor3 / mode0 / raw2(BGGR) | BGGR；`identity`，不重复转换 | 历史杯子原片派生诊断跨机增强通过；用户最新长焦爆紫反馈仍待对应长焦原片/任务核验。超广/微距结果不能关闭此问题。[17PM账](xiaomi17promax.md) |
| 小米17 Pro Max / popsicle-os4050（OS4.0.5.0.XPBCNXM） | 主摄；303本机原片的实际M9元组sensor1 / mode2 / raw0(RGGB)、4096×3072；同拍physicalBayer0，activePhysical2、6.62mm | **候选BGGR；连续XY `phase-shift`，对RawPack原输出执行一次P(F)，不先执行full T** | 303本机原片IMG_20261025_135022（SHA `b125c1c069be1d731c6225f4183364fadeefa5df535e48934024a04321ccdac9`）未发生合同变换；精确mode2合同缺失时日志明确skip。该原片只派生一次P(F)诊断，随后在17Pro/pandora OS4050 304B原厂增强提交1次、完成1次，输出IMG_20261025_141203、6144×8192、SHA `96298a8401d42a6fa4453adca321def2c2ddb14027f83795424dd1e517e9d252`；Root查看预览确认红店招与中性云颜色恢复。该候选已合入candidate304d；这仍是跨机派生诊断，**不是PM安装后新拍/运行验收**。原overlay manifest记录的是合并前候选，合并状态见[304d assembly receipt](../../work/color304-20261025/assembly-receipt-304d.json)。额度扣减不可见。详[提交收据](../../work/color304-20261025/pm304-mode2-xy-submit.json)、[RAW派生收据](../../work/color304-20261025/pm-color-return/PM304-mode2-XY-diagnostic-receipt.json)、[PM审计](../../work/color304-20261025/pm-color-audit.md)及[17PM账](xiaomi17promax.md)。 |
| 小米17 Ultra普通版 / nezha原厂精简版 | 本机原厂实际镜头与模式 | **完全原厂RAW、3A与调色**，不加本项目移植/排列/颜色处理 | 仅精确已核验Camera/Editor摘要下解锁原厂能力及相册查询入口；OS4040静态候选，无17Ultra实机验收。禁止套用上述移植机合同。[17Ultra账](xiaomi17ultra.md) |

### 连续相移定义

X：输出(x,y)=输入(x+1,y)，最后一列取输入(width−2,y)。XY：输出(x,y)=输入(x+1,y+1)，最后行/列以reflect101处理。内部样本逐值保持、空间次序连续；边界会舍弃/复用样本，**不能称所有样本无损保留**。它们不等于 `x^1/y^1` 的相邻像素对交换。现有完整帧、MIPI10低位、padding、边界和无效输入测试必须继续通过。

## 固件与profile绑定

- pudding OS4.0.4.0.XPCCNXM：新增 `pudding-os4040`，core SHA256 `f572f77efbe2c912b8b2c5541c47aa013d6cf9befa76a58793caa1b49dc1faf6`；native接口、重定位与配置离线核验完成，对应设备新拍待验收。
- popsicle OS4.0.4.0.XPBCNXM：所核验295个native与584个config文件和冻结226的旧profile逐项相同，复用 `popsicle-os4020`；禁止添加相同core的重复profile导致匹配歧义。[比对收据](../../work/os4040-20261017/receipts/popsicle/frozen226-profile-input-comparison.json)
- popsicle OS4.0.0.44.XPBCNXM：239用户诊断包记录实际`PROFILE: popsicle`，module/helper229、provider23077；core SHA256 `be4bdd94740895ccedcfba56ca6708935017c10d0022a9456cf65742512e8a6a`，Build ID `68 f9 99 b9 b6 21 d5 71 9f 28 e9 65 74 a5 2a d1`。`popsicle-os4020` core SHA不同（`7f8cfccd86f76784218c5c82f41af21f34bfbdf5978e12c223499d82f2ff4c9e`），不参与该次路由；profile选择依实际core指纹，不按OS名称推断。[239 RAW审计](../../work/repair239-20261019/pm-audit/PM-RAW-239-audit.md)
- pandora：profile以真实core/config摘要选择。OS4040用户报告与当前连接测试机分开记录，不能混用provider PID、拍摄或锁屏状态。
- nezha OS4.0.4.0.XPACNXM原厂精简版：Camera 6.7.000280.0、Editor 2.10.43.0.6，精确APK摘要见[17Ultra账](xiaomi17ultra.md)。APK变动时重新核验能力入口，不能扩大白名单。

## 尚未确定，禁止猜测补齐

- 小米17主摄/超广及其他sensorMode：现有生成器静态候选不是成片验收；不因GBRG长焦修正成功宣布其他镜头通过。
- 小米17 Pro物理长焦及其他新元组：不以“5倍”主摄裁切照片代替长焦证明；不从17PM长焦identity推导本机排列。
- 17PM raw3主摄/超广、raw1长焦、其他sensorMode或尺寸：配置允许值和实际保存合同分别检查；没有逐项证据不能新增已验证合同。
- M3继续原厂黑白路径，不命中M9的CFA修正；M10R本地预览/拍摄/保存另行验收，不借M9结果宣布通过。

## 后续开发必须检查

修改前查本表和对应机型账；生成器、运行脚本、coverage与最终包必须一致。`savedOutputContracts` 的精确覆盖优先于静态配置行的候选targetBayer，不能把候选表中的统一BGGR当作超广最终目标。

每次新增/修改合同，补齐固件与模块号、实际活动镜头、精确元组、转换前后RAW与原片/结果SHA、元数据不变检查、实际云提交/完成和额度可见性。分别标记离线、派生诊断/跨机处理、用户确认、本机新拍与本机增强；新证据只更新对应机型和镜头。合同回归检查纳入构建审查，不能以菜单可选、静态配置或方法返回未报错作为照片通过。

## 本轮状态

2026-10-17：本表已建立并写入AGENTS.md。227已在17Pro完成超广X新拍＋原厂增强、M9主摄保存与M3黑白回归。AI扫描误跑M9 AWB已从122次降为0次，但相机首帧事件约1.6秒，未证明显著加速。新增图.zip核验完成；17PM最新长焦反馈、标准17/17PM修正后本机新拍及17Ultra实机仍未验收。手机最终锁屏true/off；详本轮记录。

2026-10-18：用户要求230交付，17Pro主摄mode0的保存排列实现改为连续XY；mode2仍full。仅主机离线原片对照、native逐字节参考及模块签名检查，无230本机新拍/增强任务，不能升级成片验收；其他机型合同不变。详[230记录](../../RELEASE_0230_20261018.md)。

## 231 新机工程试验（不属于上述已确定保存合同）

用户2026-10-18要求K90PM复用17Pro的RAW二次增强处理方式，并让K100PM共用。共用的是固定私有SDK、MIPI10打包后连续相移与所有权守卫；两机输入排列、core/config指纹和准入仍分别核对。K90主摄BGGR保留identity、超广BGGR→工程目标GRBG用Y；K100主摄GBRG→工程目标BGGR用X、超广BGGR→工程目标GRBG用Y。两机只列mode0/4096×3072工程候选，其他路线暂不改；`savedOutputContracts`为空，这些目标不是测得的M9最终保存合同。

K90的3张用户DNG真实解码均BGGR，覆盖2.61/6.62/17.27mm，主摄白电平16383、其余1023；它们是OS3.0.310.0专业RAW，不提供OS4040 Legend.M9保存排列或SDK mode/rawType运行证据。K100现有3张OS4.0.4.0.XGNCNXM专业DNG输入证据：主摄5.84mm GBRG、超广2.56mm BGGR、长焦17.27mm BGGR，TIFF与解码CFA一致；主摄X和超广Y的完整MIPI10帧方法对照与独立参考逐字节一致，长焦仅identity且保持禁用。焦距只用于镜头候选归组，DNG/静态PhysicalId不等于activePhysicalId或真实SDK StartParam。

K100已有module 0.229兼容性诊断状态`unsupported:camera-abi`，所报core SHA与本版选定Songyuan OTA core一致；这不是成像验收。两款DNG均为输入/离线方法证据，不等于M9最终保存RAW；无两机M9新拍、保存RAW或云增强验收，证据不得跨机升级。详[K90账](redmi_k90promax.md)、[K100账](redmi_k100promax.md)及[K100 DNG独立复核](../../work/release231-20261018/k100-dng-independent-review.md)。

## 2026-10-19 旧17PM固件兼容候选

`popsicle-os40040` 以实际OS4.0.0.40 core SHA `3a9e6a1b15c4ee5ec79047d6fd5f045894843cb4afcf2eb83c0f67e2120f1e07` 单独准入。237离线候选严格继承233主摄XY／超广X→GRBG／长焦identity的三项保存合同和内嵌C；不新增已验证排列、不统一镜头。296项native/584项config、函数地址/ABI边界已独立审查；policy完整函数等价仍未通过，目标固件实机安装、预览和成片未验收。M10R本轮剥离。详[17PM账](xiaomi17promax.md)与[237记录](../../REPAIR_0237_COMPAT_REAR_SCANNER_20261019.md)。

## 2026-10-19：238精确mode2变更与PM证据归属修订

Pro/pandora-os4020：主摄sensor1/mode2/raw0/4096x3072，从full改连续XY；237用户同次runtime与RAW绑定，原片撤销full再XY的原厂增强诊断完成1次，网格明显消失。238本地安装/新拍保存已过，但该新拍实际mode0，不能冒充mode2新拍验收。

PM/popsicle-os4020：238新增的sensor1/mode2/raw0/4096×3072 `identity` 工程候选现已撤回，合同恢复冻结237内容（不含该mode2项）。此前把其他路径/历史full记录归给了此profile；239同设备日志和运行route表明，用户.44实际选中`popsicle`，mode2经base guard跳过，没有先行full可撤销。`IMG134753`撤full诊断只证明该副本增强颜色可恢复，不能作为此.44 mode2的生产变换模拟。旧.40也未扩入本合同。

PM/popsicle（OS4.0.0.44.XPBCNXM）：239离线隔离候选仅包含sensor1/mode0或2/raw0/4096×3072，保存目标BGGR、连续XY。**生产候选对mode0和mode2的新拍均直接在native RawPack输出上应用一次P，不先做full T，也没有撤销步骤。**另有旧保存原片诊断：旧mode0 2×保存图已包含旧脚本的full排列，故只对该诊断副本执行P(T(F))；旧mode2保存RAW没有旧full，则诊断副本执行P(F)。mode0诊断增强由Root在17Pro/pandora提交并完成1次，叶片/楼体规则网格消失；mode2的P(F)诊断增强此前也完成1次。两次均为跨机派生图诊断，不表示PM实际安装后新拍通过。详[17PM账](xiaomi17promax.md)与[239 RAW审计](../../work/repair239-20261019/pm-audit/PM-RAW-239-audit.md)。


### 2026-10-23 23:32 / 283 local five-stop evidence

Ten final photos validated: M3 232155/232201/232206/232905/232911; M9 232655/232700/232706/232711/232716. Receipts `work/nezha4050-port-20261023/lens283-m3-receipts.json` and `lens283-m9-receipts.json` include full decode, SHA, EOF bounds, payload prefix SHA, Primary SOS SHA and capture-end/actual physical-lens evidence. Main2/6.62mm; ultra3/2.57mm; tele4/17.42mm. This is local final-image/container evidence only, not cloud enhancement or all algorithm acceptance. No enhancement submitted.

M9 runtime RAW tuples: main1/mode0/raw0 RGGB->BGGR phaseXY; ultra2/mode0/raw0 RGGB->GRBG phaseX; tele3/mode0/raw2 physicalBayer2 unchanged. Main2x records target ZSL sensorMode5 but RAW SDK mode0; both M3/M9 main2x have AISP sensorMode validation errors (dst15 != actual0). Do not record this as mode2 or fully successful AISP. The DFX code `153002005` also appears in OS4020-era/210 traces; this is an inherited, unresolved AISP boundary. See [host audit](../../work/nezha4050-port-20261023/aisp-mode-contract-audit.md). Physical17Pro OS4050 only; no17/17PM runtime acceptance.


### 2026-10-24 00:33 / Pandora4050 real enhancement results
The above283 M9 tuples now have exact same-phone OEM enhancement outputs under processing module284: main1x IMG232655→IMG20261024_002849, ultra0.7x IMG232700→002538, tele5x IMG232706→002706; all6144x8192. Fresh284 main2x IMG20261024_001704→002328 also completed, but its RAW SDK tuple is sensor1/mode0/raw0 and must not become mode2 evidence. Main RGGB→BGGR XY, ultra RGGB→GRBG X and tele physicalBGGR/raw2 identity remain distinct. Complete input/output SHA and task/save correlation: work/nezha4050-port-20261023/enhancement284-summary.json. Four cloud submissions/four final files, no repeat, quota deduction not visible. Three M3 local SDK enhancements separately completed3072x4096 (main/ultra/tele); these are not cloud or M9 CFA acceptance. Internal main2x AISP15/0 and AllinOne diagnostic is retained as unresolved inherited behavior despite successful enhancement; no mode override. K90/17/17PM/old OS4 outcomes are not inferred from Pandora4050.


2026-10-24 285/Pandora OS4050: three new M9 physical2/3/4 inputs and cloud final6144x8192 completed once each, receipts in work/nezha4050-port-20261023/enhancement285-summary.md/json. Source modes/contracts preserved; no new sensorMode2 assertion. Mainneutral no excess; ultraneutral applied with visible local boundary issue under investigation; teleno-neutral-reference guard retains OEM cloud result, confirmed isolated replay. M3main newcapture+localenhancement011245→011322 passed fullfile/decode/hash, no cloudquota. Do not count allvisual/otherdevice acceptance.


## 286 超广角二次增强实机回归（2026-10-24 01:42）

- 手机：17 Pro/pandora，OS4.0.5.0.XBLCNXM，ready:15681:0.286；源为单套nezha OS4.0.5.0。
- 新拍M9超广角：IMG_20261024_013949.jpg，实际physical3/focal2.57mm，sensor2/mode0/raw0，RGGB→GRBG连续X（reflect101边界）。3072×4096完整JPEG与RAW附件哈希/范围校验通过；不是quickview。原片18306005字节，SHA256 059d7d106314db5012d9b41e3ecfd0151c6c1c290f2f60e734e2fa9cb4e95fc8。
- 仅提交一次原厂M9云增强；任务/原片URI/自动保存日志关联通过。结果IMG_20261024_014058.jpg，6144×8192，30337000字节，SHA256 a284fa39d9f6b95fc3c2a32492478312e704567ede99bd75ad1bc598141bc2a8；全部JPEG帧解码与手机/主机SHA通过。额度界面不可见，不声称结算成功。
- 最新V1 M9 neutral ultra hook实际执行。Root检查最终成片全幅及紫色垫子裁切，未再出现285明显色块硬边；用户效果确认仍待进行。修复是Java端参考值整数除法与product-floor不连续，不声称恢复无法取得的v0.1.6 DEX原始语义。
- 286数学代码对285主摄/长焦原片＋缓存原厂结果只读回放：主摄activeBins=0保持无校正；长焦仍报insufficient neutral reference，生产hook保留原厂结果的保护未取消。未重复云上传；这是回放证据，不是286新拍主摄/长焦增强。
- 286相对285仅M9NeutralCorrection改变；其余35源码文件、11精确profile、payload与原厂Camera/Editor全部不变。M3不进入该hook；285本机M3本地增强及284多镜头结果保留各自版本边界。
- 实况运镜已按用户最新要求暂停，入口保持关闭，无App/HAL移植。
- 其他17机型、K90PM OS4.0.4.0及旧OS4 profiles仅离线适配，尚无对应手机新拍验收。不跨机型声称通过；M10R/K100/独立AI修复仍停止。
- 手机收尾：01:41:50 keyguard showing=true、mScreenOn=false、mWakefulness=Dozing（系统息屏显示状态）、Enforcing。不是解锁亮屏，也不把Dozing记成完全OFF。
- 无正式ZIP；待用户确认效果再按既有项目约定交付。未进行正式交付后的旧产物清理，保留冻结输入与回退。

证据：phone286-runtime-receipt.json、phone286-locked.log、phone286-capture-events.log、lens286-m9-receipts.json、IMG_20261024_013949-enhancement286.json、对应events.log、phone286-neutral.log、neutral-replay286/main.log与tele.log。


### 2026-10-24 289补传回归与原厂对照

17P/Pandora4050既有各镜头RAW/CFA合同保持，289h四个M9倍率/实际镜头组合均实拍验证，详work/m9-yellowgreen289-20261024/photos289-final-summary.json。未统一改变Bayer排列。新增原机17U公开Camera2标定实查证据位于source17u-stock/calibration-probe/phone-characteristics.json（相对本轮work目录）；这是静态特征读取，不新增未经运行验证的sensorMode合同，也不表示矩阵已用于本地M9。17U实际新拍与普通原厂RAW保持未变。其他三台没有本轮新拍合同。


## 2026-10-24 290三机色调衔接候选

pudding-os4050、popsicle-os4050、myron-os4040仅新增按17P289机制的同帧Gamma/GTM条件补传；全部RAW/CFA文件、coverage、标定payload保持289字节不变。本轮无三机新拍，不新增任何已验证镜头/sensorMode/保存排列合同。逻辑5→物理2和activePhysical2只作为运行准入条件，不是三机静态PhysicalId或已测Camera2结果。详RELEASE_0290_MULTIDEVICE_TONE_20261024.md。


## 2026-10-24 291主摄M9补偿实验

用户允许补偿实验，并要求RAW配套元数据减黄绿。最新精确profile的两种主摄供应商配置，AWBPreference22/feature7系数R0.96/B1.10，AEC550/feature7目标名义−0.19EV；其他三机复用17P初值，不代表独立传感器标定。上游实际AWB增益由原厂保存为AISP_AWBGAIN；不额外缩放RAW像素，不改CFA/黑白电平/M3/其他镜头合同。仅有旧版真实RAW配套增益传递证据，本版无新拍、云上传或增强验收；不能新增已验证sensorMode或跨机套用结果。详RELEASE_0291_M9_CALIBRATION_EXPERIMENT_20261024.md和work/m9-calibration291-20261024/。


## 2026-10-24 292主摄M9补偿与原生倍率

用户允许补偿实验，四最新profile各两种主摄供应商改为绝对R0.99/B1.08，AEC名义−0.19EV沿用291；M3、专业、侧镜头与原有RAW/CFA不变。App活动倍率路径恢复17/Pudding2.6×，17P/17PM/K90PM5×；只替换精确旧3.2值，保留本机实际注册表/ID，不把HIS编号当Camera2 ID。

17P292真实主摄M9 physical2/6.62mm：RGGB→BGGR XY；5× physical4/17.42mm：BGGR identity；完整MIPI10/protobuf/最终SHA通过。M3 MONOPAN及专业1250万回归通过。新主摄RAW AWB为2.09047/1/1.87515，确认上游补偿序列化，无RAW像素再次缩放。17U175641最新未增强原片作为对照，时间/光线/构图差异不支持精确拟合；292仍偏亮，阴影/视觉一致性未验收。无本轮云增强。详RELEASE_0292_M9_REFERENCE_ZOOM_20261024.md及work/m9-reference292-20261024/。
## 300 旧版来源 / Pandora OS4.0.5.0 本机检查（2026-10-24）

300 从冻结 280 的 Nezha OS4.0.0.28 根载荷恢复，未并入 291/292 AWB/AEC/RAW 补偿实验。17 Pro/Pandora OS4.0.5.0 本机 M9 主摄 1×、超广 0.7×、实际长焦 5×三张最终 JPEG 的内嵌 M9 RAW 容器、MIPI10 全幅解码与逐字节重打包通过；分别见 `work/legacy300-20261024/phone300-m9-main/validated.json`、`phone300-m9-ultra/validated.json`、`phone300-m9-tele5/validated.json`。此检查只证明本机新拍 RAW 结构完整，并未提交云端增强，也未给 mode2 或其他设备扩充 CFA 合同。17/pudding 与 17PM/popsicle 的 OS4.0.5.0 profile、K90PM/myron 的 OS4.0.4.0 profile 仅通过固件哈希/配置离线适配；需各自实机新拍和增强验收。完整发布边界见 `RELEASE_0300_LEGACY_OS4050_20261024.md`。


## 2026-10-25 / 304D 四机M9颜色实验与CFA边界

candidate304d在C基础上纳入三机共享色彩overlay；Pandora保留已选B策略及既有RAW/CFA合同（B长焦AE名义−0.20EV）。四个最新profile的M9 AWB共享主摄R0.95/B1.10、长焦R0.95/B1.05曲线补偿；主摄module550/feature7四条九浮点叶名义−0.55EV。新增的Pudding/Popsicle/Myron仅改主摄AE，长焦AEC保持原厂不变（`teleAEStops=null`）；不向它们导入Pandora长焦AE。颜色改动不直接缩放RAW像素、不改既有CFA合同；PM精确mode2 XY CFA候选是独立变更，已随C保留在D。Pandora304C的[主摄143503](../../work/color304-20261025/final304-main/receipt.json)、[超广143604](../../work/color304-20261025/final304-ultra/receipt.json)与[M3主摄143752](../../work/color304-20261025/final304-m3-main/receipt.json)提供本机保存证据；这些是C的实拍，不代表D在Pudding、PM或Myron上的实机验收。三外机结果仍是离线实验，不能称独立校准或成片通过。详[共享策略manifest](../../work/color304-20261025/policy-all-devices/manifest.json)、[独立复核](../../work/color304-20261025/review-all-devices304.md)与[304D装配收据](../../work/color304-20261025/assembly-receipt-304d.json)。

## 2026-10-26 / Myron OS4050离线候选，不新增RAW验收合同

输入myron OS4.0.5.0.XPMCNXM OTA SHA256 `8e53d96b42791863271e695c4c56362184c5f4a53acd6d567bdd3cffdc566d5b`；新core `036b42b5a9155fed51f841f9ce8c3e291063d3ca39081f7419786ee00ff81cec`，须用隔离`myron-os4050` profile，不能直接套307旧`myron-os4040`指纹。CFA脚本保持307字节，仅coverage的core绑定更新；`savedOutputContracts=[]`、runtime/image/savedOutput标志仍false。调校使用新固件非策略记录与完整307策略，不直接改RAW像素/黑白电平/排列。没有连接K90、新拍或增强，不新增已测镜头、activePhysicalId、sensorMode、SDK rawType或输出Bayer合同；旧版缺RAW附件也未据此宣称修好。详[本轮离线适配](../../ADAPT_MYRON_OS4050_20261026.md)及[K90账](redmi_k90promax.md)。

同日随后按用户明确要求封装308离线测试ZIP；12个profile和成像载荷与审核集成字节相同，当前标志和空savedOutputContracts不变。主机签名/封装通过不新增实机RAW/CFA验收，仍无本轮新拍或云提交。详[308交付](../../RELEASE_0308_K90PM_OS4050_TEST_20261026.md)。

同日最新308回传确认Myron4050 RAW阶段在进入实际成片前被旧coreIds守卫拒绝，现记录为真实加载失败。修正候选只将空格格式BuildID绑定OS4050并更新scope/脚本SHA，所有CFA实现、覆盖表和savedOutputContracts保持不变。9项真实ELF头主机守卫测试不是新镜头/sensorMode/RAW排列或最终照片验收；10-25旧OS4040的RAW记录和AWB崩溃不提升为308证据。详[最新诊断](../../DIAGNOSIS_0308_MYRON_RAW_GUARD_20261026.md)。

同日后续按用户要求封装309守卫测试ZIP，实际309/0.309APK。包内Myron4050仅修正coreIds/scope/coverage脚本摘要，CFA算法、表和空savedOutputContracts不变；guard9项主机测试通过，不新增任何本机新拍/保存/增强验收。详[309交付](../../RELEASE_0309_RAW_CORE_GUARD_TEST_20261026.md)。

