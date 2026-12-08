#!/system/bin/sh
SKIPUNZIP=1
[ "${KSU:-false}" = true ] || [ "${APATCH:-false}" = true ] || abort '需要 KernelSU 或 APatch/FolkPatch Root 模块环境'
[ -d /data/adb/modules/zygisk_lsposed ] && [ ! -f /data/adb/modules/zygisk_lsposed/disable ] || abort '需要先安装并启用 LSPosed（zygisk_lsposed），重启后再安装本包'
[ -d /data/adb/modules/zygisksu ] && [ ! -f /data/adb/modules/zygisksu/disable ] || abort '需要先安装并启用 ZygiskNext（zygisksu），重启后再安装本包'
ui_print '- 作者：酷安kobbin · 酷安半夏子鹓'
ui_print '- 正在解压 Leica camera 0.438'
ui_print '- 正在按原厂相机底层指纹自动匹配本包配置'

unzip -o "$ZIPFILE" -d "$MODPATH" >&2 || abort 'ZIP extraction failed'
cd "$MODPATH" || abort 'Invalid module directory'
sha256sum -c install.sha256 >/dev/null || abort 'Installer checksum failed'
sha256sum -c runtime.sha256 >/dev/null || abort 'Runtime checksum failed'
sha256sum -c payload.sha256 >/dev/null || abort 'Payload checksum failed'
. "$MODPATH/platform.sh"
. "$MODPATH/root-runtime.sh"
xiaomi_os_supported || abort '仅支持小米 HyperOS 4 及以上'
MODDIR=$MODPATH
if camera_byron_requested; then
  byron_adapter="$MODPATH/Leica-camera-0.438-build467.apk"
  [ -f "$byron_adapter" ] || abort '找不到适配器 APK'
  camera_byron_stock_supported "$byron_adapter" || abort '17 Max 测试版需要国行 OS4.0.5.0.XAFCNXM 和原厂相机 6.7.000500.0'
  . "$MODPATH/camera-install.sh"
  install_apk "$byron_adapter" || abort 'Leica adapter installation failed'
  CLASSPATH="$byron_adapter" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P "$MODPATH" || abort 'Leica adapter verification failed'
  touch "$MODPATH/app-installed"
  set_perm_recursive "$MODPATH" 0 0 0755 0644
  for script in service.sh action.sh diagnostics.sh uninstall.sh; do
    set_perm "$MODPATH/$script" 0 0 0755
  done
  rm -f "$MODPATH/payload.tar" "$MODPATH/payload.sha256"
  ui_print '- 小米 17 Max 调色盘测试版。请在 LSPosed 勾选相机 com.android.camera，然后重启。'
  ui_print '- 使用原厂相机和成像底层。徕卡一瞬、二瞬待适配。'
  return 0
fi
if ! camera_abi_supported; then
  ui_print "- 机型：$(getprop ro.product.device) / $(getprop ro.build.version.incremental)"
  [ -z "$CAMERA_CORE_SHA" ] || ui_print "- 原厂相机核心 SHA-256：$CAMERA_CORE_SHA"
  tail -n 20 "$ABI_REPORT" >&2
  abort "相机适配检查失败：$ABI_REASON。现有相机保留，请保存完整安装日志"
fi
ui_print "- 已验证的相机底层配置：$CAMERA_PROFILE"
[ -z "$CAMERA_CORE_SHA" ] || ui_print "- 原厂相机核心 SHA-256：$CAMERA_CORE_SHA"
. "$MODPATH/camera-install.sh"
camera_prepare_preload || abort '无法核验系统预装相机路径，未修改相机；请提供完整安装日志'
# The payload contains only the enumerated project-owned paths, never /system.
for payload in payload.tar "$PROFILE_DIR/payload-extra.tar"; do
[ -f "$payload" ] || continue
tar -tf "$payload" | while IFS= read -r entry; do
  case "$entry" in
    data/vendor/camera/leica-moment-nezha28/*|data/vendor/camera/lcasdmodels/*|data/vendor/camera/lcasdmodels/|data/vendor/lc/*|data/vendor/lc/|data/vendor/lcaec/*|data/vendor/lcaec/|data/vendor/lcpref/*|data/vendor/lcpref/|data/vendor/lcawb/*|data/vendor/lcawb/) ;;
    *) exit 1;;
  esac
done || abort 'Unexpected payload path'
done
ui_print '- 正在停止本模块旧加载进程，保留应用数据和LSPosed勾选'
camera_quiesce_previous || abort '旧加载进程未安全退出；请重启恢复后重试，未开始替换算法'
ui_print '- Restoring the tested private algorithms and configuration'
/system/bin/am force-stop com.android.camera >/dev/null 2>&1
setprop ctl.stop cameraserver
setprop ctl.stop vendor.camera-provider
sleep 1
for payload in payload.tar "$PROFILE_DIR/payload-extra.tar"; do
[ -f "$payload" ] || continue
if ! tar -xpf "$payload" -C /; then
  setprop ctl.start vendor.camera-provider
  setprop ctl.start cameraserver
  abort 'Payload installation failed'
fi
done
camera_restore_labels || abort 'Camera payload labels failed'
ui_print '- Installing the original signed camera and Leica camera launcher'
setprop ctl.start vendor.camera-provider
setprop ctl.start cameraserver
camera_result=0
camera_install_original || camera_result=$?
case "$camera_result" in
  0) ;;
  2) ui_print '- 系统预装相机版本较高；已准备原签名兼容安装，重启并解锁后自动完成'
     ui_print '- 当前相机尚未替换，重启前不要作为成像验收' ;;
  *) abort 'Original camera installation failed';;
esac
install_apk "$MODPATH/Leica-camera-0.438-build467.apk" || abort 'Leica adapter installation failed'
CLASSPATH="$MODPATH/Leica-camera-0.438-build467.apk" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P "$MODPATH" || abort 'Leica adapter registration or checksum verification failed'
. "$MODPATH/editor-install.sh"
if editor_prepare; then
  ui_print '- 原签名相册编辑器已核验；二瞬需勾选 com.miui.mediaeditor（相册编辑），只勾相册不够'
else
  ui_print '- 相机安装完成；相册编辑器暂未就绪，请查看 editor-state.log 并提供诊断，二瞬待适配'
fi
touch "$MODPATH/app-installed"
set_perm_recursive "$MODPATH" 0 0 0755 0644
set_perm "$MODPATH/bin/leica-loader" 0 0 0755
set_perm "$MODPATH/bin/frida-server" 0 0 0755
set_perm "$MODPATH/service.sh" 0 0 0755
set_perm "$MODPATH/session.sh" 0 0 0755
set_perm "$MODPATH/action.sh" 0 0 0755
set_perm "$MODPATH/diagnostics.sh" 0 0 0755
set_perm "$MODPATH/post-fs-data.sh" 0 0 0755
set_perm "$MODPATH/camera-preload.conf" 0 0 0600
rm -f "$MODPATH/payload.tar" "$MODPATH/payload.sha256"
ui_print '- 首次安装：在 LSPosed 启用 Leica camera，勾选相机 com.android.camera 和小米相册-编辑 com.miui.mediaeditor；不要勾选系统框架'
ui_print '- 打开相机完成原厂首次使用引导，然后重启'
ui_print '- 若状态 waiting-camera，请打开相机完成首次引导，最长等待5分钟'
ui_print '- Reboot once. Runtime status: /data/adb/leica-camera-runtime/status'

ui_print '- 熄屏后自动导出相机诊断；可在模块页点击“操作”立即刷新 Download/Leica-camera-diagnostics-latest.tar.gz'
ui_print '- 已内置禁用相机启动升级弹窗及设置页升级入口；须在 LSPosed 启用 Leica camera 并勾选相机'
