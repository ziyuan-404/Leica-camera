#!/system/bin/sh
# Before PackageManager scans the factory version; no partition writes or setprop.
MODDIR=${0%/*}
[ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || exit 0
[ -f "$MODDIR/camera-preload.conf" ] || exit 0
exec > "$MODDIR/camera-preload.log" 2>&1
if [ "${KSU_LATE_LOAD:-0}" = 1 ] || [ "$(getprop sys.boot_completed)" = 1 ]; then
  echo 'CAMERA_PRELOAD_REQUIRES_REBOOT'; exit 1
fi
. "$MODDIR/camera-install.sh"
. "$MODDIR/root-runtime.sh"
camera_startup_stage preload-start
target=$(sed -n '1p' "$MODDIR/camera-preload.conf")
expected=$(sed -n '2p' "$MODDIR/camera-preload.conf")
installed_core=$(sed -n '3p' "$MODDIR/camera-preload.conf")
installed_firmware=$(sed -n '4p' "$MODDIR/camera-preload.conf")
camera_preload_path_valid "$target" || exit 1
current_core=$(camera_sha256sum /odm/lib64/hw/camera.qcom.core.so | cut -d' ' -f1)
if ! camera_preload_core_matches "$installed_core" "$current_core"; then
  echo 'CAMERA_PRELOAD_CORE_CHANGED'
  exit 1
fi
if [ -n "$installed_firmware" ] && [ "$(camera_preload_firmware_id)" != "$installed_firmware" ]; then
  echo 'CAMERA_PRELOAD_FIRMWARE_CHANGED'
  exit 1
fi
[ "$(camera_sha256sum "$MODDIR/original-camera.apk" | cut -d' ' -f1)" = "$CAMERA_SHA" ] || exit 1
if ! factory_sum=$(camera_sha256sum "$target" 2>/dev/null) || [ "${factory_sum%% *}" != "$expected" ]; then
  echo 'CAMERA_PRELOAD_FACTORY_CHANGED'
  exit 1
fi
chcon u:object_r:system_file:s0 "$MODDIR/original-camera.apk" || exit 1
mount --bind "$MODDIR/original-camera.apk" "$target" || exit 1
"$ROOT_BUSYBOX" mount -o remount,bind,ro "$MODDIR/original-camera.apk" "$target" || { umount "$target"; exit 1; }
camera_clear_preload_cache || { umount "$target"; exit 1; }
echo "CAMERA_PRELOAD_READY $target"
camera_startup_stage preload-ready
