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
target=$(sed -n '1p' "$MODDIR/camera-preload.conf")
expected=$(sed -n '2p' "$MODDIR/camera-preload.conf")
camera_preload_path_valid "$target" || exit 1
[ "$(sha256sum "$MODDIR/original-camera.apk" | cut -d' ' -f1)" = "$CAMERA_SHA" ] || exit 1
[ "$(sha256sum "$target" | cut -d' ' -f1)" = "$expected" ] || { echo 'CAMERA_PRELOAD_CHANGED reinstall module for this firmware'; exit 1; }
chcon u:object_r:system_file:s0 "$MODDIR/original-camera.apk" || exit 1
mount --bind "$MODDIR/original-camera.apk" "$target" || exit 1
"$ROOT_BUSYBOX" mount -o remount,bind,ro "$MODDIR/original-camera.apk" "$target" || { umount "$target"; exit 1; }
camera_clear_preload_cache || exit 1
echo "CAMERA_PRELOAD_READY $target"
