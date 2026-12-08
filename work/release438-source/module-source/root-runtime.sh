#!/system/bin/sh
# Resolve the actual root runtime instead of requiring rewritten absolute paths.
root_runtime() {
  adb_root=/data/adb
  ROOT_BUSYBOX=
  for framework in ${APATCH:+ap} ${KSU:+ksu} ksu ap magisk; do
    candidate=$adb_root/$framework/bin/busybox
    [ "$framework" != magisk ] || candidate=$adb_root/magisk/busybox
    [ -x "$candidate" ] || continue
    ROOT_BUSYBOX=$candidate
    ROOT_FRAMEWORK=$framework
    export ROOT_BUSYBOX ROOT_FRAMEWORK ASH_STANDALONE=1
    return 0
  done
  echo 'ROOT_RUNTIME_MISSING: compatible BusyBox required' >&2
  return 1
}
root_runtime

# KernelSU's standalone ash can prefer the slower BusyBox applet for bare commands.
camera_sha256sum() {
  if [ -x /system/bin/sha256sum ]; then
    /system/bin/sha256sum "$@"
  else
    sha256sum "$@"
  fi
}

camera_startup_stage() {
  if read -r camera_boot_uptime _ < /proc/uptime; then
    printf 'BOOT_STAGE %s uptime=%s\n' "$1" "$camera_boot_uptime"
  fi
}

# Android may restore /data/vendor labels at boot. Reapply only our payload
# trees after the signed module and actual camera ABI have been verified.
camera_restore_labels() {
  base=/data/vendor/camera/leica-moment-nezha28
  for path in "$base" "$base/config-delta" /data/vendor/lc /data/vendor/camera/lcasdmodels /data/vendor/lcaec /data/vendor/lcpref /data/vendor/lcawb; do
    [ -d "$path" ] && [ ! -L "$path" ] || return 1
  done
  chcon u:object_r:vendor_camera_data_file:s0 "$base" || return 1
  chcon -R u:object_r:vendor_configs_file:s0 "$base/config-delta" || return 1
  for name in isolated-v84 m9-runtime official-asd official-awb official-aec raw-original-100; do
    [ -d "$base/$name" ] && [ ! -L "$base/$name" ] || return 1
    chcon -R u:object_r:vendor_file:s0 "$base/$name" || return 1
  done
  chcon u:object_r:vendor_file:s0 "$base"/nezha28-tuned-*.bin || return 1
  chcon -R u:object_r:vendor_file:s0 /data/vendor/lc /data/vendor/camera/lcasdmodels || return 1
  chcon -R u:object_r:vendor_camera_data_file:s0 /data/vendor/lcaec /data/vendor/lcpref /data/vendor/lcawb || return 1
  echo CAMERA_PAYLOAD_LABELS_READY
}
