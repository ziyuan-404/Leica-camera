#!/system/bin/sh
MODDIR=${0%/*}
. "$MODDIR/platform.sh" || exit 1
stock_root_runtime || exit 1
set -- "$MODDIR"/Leica-camera-*.apk
[ "$#" -eq 1 ] && [ -f "$1" ] || { echo 'HELPER_APK=missing-or-ambiguous'; exit 1; }
adapter_apk=$1

echo "DEVICE=$(getprop ro.product.device)"
echo "HYPEROS=$(getprop ro.mi.os.version.name)"
if xiaomi_os_supported; then echo 'PLATFORM=HyperOS4+'; else echo 'PLATFORM=unsupported'; fi
if stock_nezha_device_supported; then echo 'DEVICE_GATE=nezha'; else echo 'DEVICE_GATE=unsupported'; fi

camera_apk_ready=0
if active_camera_sha=$(stock_package_sha com.android.camera); then
  echo "CAMERA_SHA=$active_camera_sha"
  if [ "$active_camera_sha" = "$STOCK_CAMERA_SHA" ]; then
    camera_apk_ready=1
    echo 'CAMERA_APK=ready'
  else
    echo 'CAMERA_APK=pending:camera-apk'
  fi
else
  echo 'CAMERA_APK=pending:camera-apk-unavailable'
fi

if expected_editor_sha=$(stock_editor_policy_sha); then
  echo "EDITOR_EXPECTED_SHA=$expected_editor_sha"
  if active_editor_sha=$(stock_package_sha com.miui.mediaeditor 2>/dev/null); then
    echo "EDITOR_ACTIVE_SHA=$active_editor_sha"
    [ "$active_editor_sha" = "$expected_editor_sha" ] && echo 'EDITOR_APK=ready' || echo 'EDITOR_APK=pending:editor-apk'
  else
    echo 'EDITOR_APK=pending:editor-apk-unavailable'
  fi
else
  echo 'EDITOR_POLICY=invalid-or-missing'
fi

editor_state=$(CLASSPATH="$adapter_apk" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P --editor "$MODDIR" 2>&1) || editor_state=
printf '%s\n' "$editor_state" | /system/bin/grep -E '^(EDITOR_SHA|EDITOR_VERSION|EDITOR_SIGNER|LSPOSED_)'
camera_scope_ready=0
if printf '%s\n' "$editor_state" | grep -Fx 'LSPOSED_MODULE_ENABLED=1' >/dev/null \
    && printf '%s\n' "$editor_state" | grep -Fx 'LSPOSED_CAMERA_SCOPE=true' >/dev/null; then camera_scope_ready=1; fi
if [ "$camera_apk_ready" = 1 ] && [ "$camera_scope_ready" = 1 ]; then
  echo 'CAMERA=ready:stock-native'
else
  echo 'CAMERA=pending:LSPosed-camera-scope-or-APK'
fi
if [ "$camera_scope_ready" = 1 ] && printf '%s\n' "$editor_state" | grep -Fx 'LSPOSED_EDITOR_SCOPE=true' >/dev/null; then
  echo 'EDITOR_SCOPE=ready'
elif printf '%s\n' "$editor_state" | grep -F 'LSPOSED_SCOPE_QUERY_UNAVAILABLE=' >/dev/null; then
  echo 'EDITOR_SCOPE=pending:query-unavailable'
else
  echo 'EDITOR_SCOPE=pending:LSPosed-scope'
fi

if [ -d /data/adb/modules_update/leica_camera_nezha28 ]; then
  echo 'RUNTIME=pending:reboot-required'
  echo 'GALLERY=pending:reboot-required'
else
  [ ! -f /data/adb/leica-camera-runtime/status ] || { printf 'RUNTIME='; cat /data/adb/leica-camera-runtime/status; }
  [ ! -f /data/adb/leica-camera-runtime/gallery-status ] || { printf 'GALLERY='; cat /data/adb/leica-camera-runtime/gallery-status; }
fi
