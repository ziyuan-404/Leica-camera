#!/system/bin/sh
SKIPUNZIP=1
[ "${KSU:-false}" = true ] || [ "${APATCH:-false}" = true ] || abort '需要 KernelSU 或 APatch/FolkPatch Root 模块环境'
[ -d /data/adb/modules/zygisk_lsposed ] && [ ! -f /data/adb/modules/zygisk_lsposed/disable ] || abort '需要先安装并启用 LSPosed，重启后再安装本包'
[ -d /data/adb/modules/zygisksu ] && [ ! -f /data/adb/modules/zygisksu/disable ] || abort '需要先安装并启用 ZygiskNext，重启后再安装本包'
ui_print '- 作者：酷安kobbin'
ui_print '- 正在校验 Leica camera 徕卡一瞬精简控制包'
unzip -o "$ZIPFILE" -d "$MODPATH" >&2 || abort 'ZIP extraction failed'
MODDIR=$MODPATH
. "$MODDIR/platform.sh" || abort 'Platform controls are missing'
stock_root_runtime || abort 'Root runtime unavailable'
module_version_code=$(sed -n 's/^versionCode=//p' "$MODDIR/module.prop")
case "$module_version_code" in ''|*[!0-9]*) abort 'Module versionCode is invalid';; esac
[ "$module_version_code" -gt 0 ] || abort 'Module versionCode is invalid'
set -- "$MODDIR"/Leica-camera-*-build"$module_version_code".apk
[ "$#" -eq 1 ] && [ -f "$1" ] && [ ! -L "$1" ] || abort 'Current-version Leica camera helper APK missing or ambiguous'
adapter_apk=$1
CLASSPATH="$adapter_apk" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P --check "$MODDIR" || abort 'Signed module integrity check failed'
for stale_apk in "$MODDIR"/Leica-camera-*.apk; do
  [ -e "$stale_apk" ] || [ -L "$stale_apk" ] || continue
  [ "$stale_apk" = "$adapter_apk" ] && continue
  [ -f "$stale_apk" ] || abort 'Unexpected stale helper APK path; refusing recursive cleanup'
  rm -f "$stale_apk" || abort 'Could not remove stale helper APK from module directory'
done
set -- "$MODDIR"/Leica-camera-*.apk
[ "$#" -eq 1 ] && [ "$1" = "$adapter_apk" ] || abort 'Leica camera helper APK count invalid after cleanup'
module_version=$(sed -n 's/^version=//p' "$MODDIR/module.prop")
[ -n "$module_version" ] || abort 'Module version is missing'
ui_print "- Leica camera $module_version (build $module_version_code)"
xiaomi_os_supported || abort '仅支持小米 HyperOS 4 及以上'
stock_nezha_device_supported || abort '此精简包只适用于物理设备 nezha；其他机型请使用完整兼容包'
active_camera_sha=$(stock_package_sha com.android.camera) || abort '无法核验当前系统相机 APK'
[ "$active_camera_sha" = "$STOCK_CAMERA_SHA" ] || abort '系统相机版本待适配；未替换相机或启动相机服务'
expected_editor_sha=$(stock_editor_policy_sha) || abort '已签名的 stock-editor.sha256 策略无效'
active_editor_sha=$(stock_package_sha com.miui.mediaeditor 2>/dev/null || true)
if [ "$active_editor_sha" = "$expected_editor_sha" ]; then
  ui_print '- 相册编辑器版本已匹配；二瞬仍需 LSPosed 作用域与 Provider 检查'
else
  ui_print "- 相机可用；相册编辑器待适配（active SHA: ${active_editor_sha:-missing}）"
fi

# An update can leave the full module's boot hooks and payload in MODPATH.
# Remove those files only; active mounts are left for the required reboot.
rm -f "$MODDIR/camera-preload.conf" "$MODDIR/post-fs-data.sh" "$MODDIR/camera-install.sh" \
  "$MODDIR/session.sh" "$MODDIR/editor-install.sh" "$MODDIR/diagnostics.sh" "$MODDIR/root-runtime.sh" \
  "$MODDIR/original-camera.apk" "$MODDIR/original-editor.apk" "$MODDIR/payload.tar" "$MODDIR/payload.sha256" \
  "$MODDIR/source-scripts.json" "$MODDIR/system.prop" "$MODDIR/sepolicy.rule"
rm -rf "$MODDIR/scripts" "$MODDIR/bin" "$MODDIR/profiles" "$MODDIR/harbo"

install_output=$(/system/bin/pm install -r "$adapter_apk" 2>&1) || { ui_print "$install_output"; abort 'Leica camera helper installation failed'; }
ui_print "$install_output"
CLASSPATH="$adapter_apk" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P "$MODDIR" || abort 'Installed helper verification failed'
touch "$MODDIR/app-installed"
set_perm_recursive "$MODDIR" 0 0 0755 0644
set_perm "$MODDIR/service.sh" 0 0 0755
set_perm "$MODDIR/action.sh" 0 0 0755
set_perm "$MODDIR/uninstall.sh" 0 0 0755
ui_print '- 系统相机、相册编辑器、账号和照片均未被替换或清除'
ui_print '- 重启后启用 LSPosed Leica camera，并勾选 com.android.camera；二瞬就绪还要求 com.miui.mediaeditor 作用域'
ui_print '- 若从完整模块升级，重启后旧挂载才会消失；安装期间没有执行卸载或全局卸载挂载'
