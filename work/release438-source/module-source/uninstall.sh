#!/system/bin/sh
# Keep signed verification inputs alive until Android can remove our exact APKs.
set -u
MODDIR=${0%/*}
STAGE=/data/adb/leica-camera-uninstall
LOG=/data/adb/leica-camera-uninstall.log
ORIGINAL=/data/adb/modules/leica_camera_nezha28
PENDING=/data/adb/modules_update/leica_camera_nezha28
RESUME=/data/adb/service.d/leica-camera-uninstall.sh
if [ "$0" = "$RESUME" ]; then
  [ -f "$STAGE/module/uninstall.sh" ] && [ "$RESUME" -ef "$STAGE/module/uninstall.sh" ] || exit 1
  . "$STAGE/module/root-runtime.sh" || exit 1
  nohup "$ROOT_BUSYBOX" sh "$STAGE/module/uninstall.sh" --cleanup </dev/null >> "$LOG" 2>&1 &
  exit 0
fi
. "$MODDIR/root-runtime.sh" || exit 1
if [ "${1:-}" != --cleanup ]; then
  [ -f "$MODDIR/app-installed" ] || [ -f "$MODDIR/camera-preload.conf" ] || exit 0
  umask 077
  [ ! -e "$STAGE" ] && [ ! -L "$STAGE" ] || { echo 'UNINSTALL_STAGE_EXISTS: prior signed cleanup retained; this version not staged. After prior cleanup, reinstall this official version and uninstall again'; exit 1; }
  [ ! -e "$RESUME" ] && [ ! -L "$RESUME" ] || { echo 'UNINSTALL_RESUME_EXISTS: refusing overwrite'; exit 1; }
  [ ! -L /data/adb/service.d ] || exit 1
  mkdir -p /data/adb/service.d || exit 1
  set -- "$MODDIR"/Leica-camera-*.apk
  [ "$#" = 1 ] && [ -f "$1" ] || exit 1
  draft=$(mktemp -d /data/adb/.leica-cleanup.XXXXXX) || exit 1
  trap 'rm -rf "$draft"' EXIT
  mkdir "$draft/module" || exit 1
  # Copy only the signed cleanup inputs. The module and /data/adb need not
  # share a filesystem when KernelSU uses an overlay or module image.
  cp "$1" "$MODDIR/.guard-proof" "$MODDIR/runtime.sha256" "$MODDIR/uninstall.sh" \
    "$MODDIR/root-runtime.sh" "$MODDIR/camera-install.sh" "$draft/module/" || exit 1
  if [ -f "$MODDIR/camera-preload.conf" ]; then
    cp "$MODDIR/camera-preload.conf" "$draft/module/" || exit 1
    . "$MODDIR/camera-install.sh" || exit 1
    target=$(sed -n '1p' "$MODDIR/camera-preload.conf")
    if camera_preload_path_valid "$target"; then
      camera_clear_preload_cache || echo 'UNINSTALL_PRELOAD_CACHE_PENDING'
    fi
  fi
  "$ROOT_BUSYBOX" mv -T "$draft" "$STAGE" || exit 1
  trap - EXIT
  if ! ln "$STAGE/module/uninstall.sh" "$RESUME"; then
    rm -rf "$STAGE"
    exit 1
  fi
  if ! chmod 700 "$RESUME"; then
    rm -f "$RESUME"
    rm -rf "$STAGE"
    exit 1
  fi
  nohup "$ROOT_BUSYBOX" sh "$STAGE/module/uninstall.sh" --cleanup </dev/null > "$LOG" 2>&1 &
  exit 0
fi
[ "$MODDIR" = "$STAGE/module" ] && [ ! -L "$STAGE" ] || exit 1
exec 9> "$STAGE/cleanup.lock"
"$ROOT_BUSYBOX" flock -n 9 || exit 0
echo "UNINSTALL_WAIT $(date)"
# Never block the root framework's early-boot uninstall hook on PackageManager.
waiting=0
while [ "$(getprop sys.boot_completed)" != 1 ] || [ "$(getprop sys.user.0.ce_available)" != true ]; do
  [ "$waiting" -lt 900 ] || { echo 'UNINSTALL_WAIT_TIMEOUT: retry next boot after unlock'; exit 1; }
  waiting=$((waiting + 1)); sleep 2
done
clear_stage() {
  [ "$RESUME" -ef "$MODDIR/uninstall.sh" ] || { echo 'UNINSTALL_RESUME_CHANGED: retained'; return 1; }
  rm -f "$RESUME" || return 1
  rm -rf "$STAGE"
}
cancel_if_reinstalled() {
  for installation in "$ORIGINAL" "$PENDING"; do
    [ -e "$installation" ] || [ -L "$installation" ] || continue
    [ -d "$installation" ] && [ ! -L "$installation" ] || { echo 'UNINSTALL_INSTALLATION_PATH_UNSAFE: retained'; return 1; }
    if [ ! -f "$installation/remove" ]; then
      echo "UNINSTALL_CANCELLED: fresh installation $installation"
      clear_stage || return 1
      exit 0
    fi
  done
  return 0
}
cancel_if_reinstalled || exit 1
# The framework deletes the original directory after its hook returns. A fresh
# installation cancels this pending cleanup; it must not lose its new adapter.
for pause in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
  [ -d "$ORIGINAL" ] || break
  [ -f "$ORIGINAL/remove" ] || break
  sleep 1
done
if [ -d "$ORIGINAL" ]; then
  if [ -f "$ORIGINAL/remove" ]; then
    echo 'UNINSTALL_DIRECTORY_PENDING: retry next boot'
    exit 1
  fi
  echo 'UNINSTALL_CANCELLED: module reinstalled'
  clear_stage || exit 1
  exit 0
fi
result=0
set -- "$MODDIR"/Leica-camera-*.apk
[ "$#" = 1 ] && [ -f "$1" ] || { echo 'UNINSTALL_ADAPTER_COUNT_INVALID'; exit 1; }
for adapter in "$@"; do
  owned=$(CLASSPATH="$adapter" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P --uninstall "$MODDIR" </dev/null 9>&-) || exit $?
  if [ -f "$MODDIR/camera-preload.conf" ]; then
    . "$MODDIR/camera-install.sh" || exit 1
    target=$(sed -n '1p' "$MODDIR/camera-preload.conf")
    original_sha=$(sed -n '2p' "$MODDIR/camera-preload.conf")
    if camera_preload_path_valid "$target" && [ "$original_sha" != "$CAMERA_SHA" ] &&
       [ "$(sha256sum "$target" 2>/dev/null | cut -d' ' -f1)" = "$CAMERA_SHA" ]; then
      echo 'UNINSTALL_PRELOAD_PENDING: reboot to release the camera view'
      exit 1
    fi
  fi
  # Pipes prevent transferring root-log file descriptors through Binder.
  if [ "$(getprop ro.product.device)" != byron ] && printf '%s\n' "$owned" | grep -qx LC_CAMERA_UPDATE; then
    cancel_if_reinstalled || exit 1
    output=$(/system/bin/pm uninstall-system-updates com.android.camera </dev/null 2>&1 9>&-) || result=1
    printf '%s\n' "$output"
  fi
  if printf '%s\n' "$owned" | grep -qx LC_ADAPTER; then
    cancel_if_reinstalled || exit 1
    output=$(/system/bin/pm uninstall com.kobbin.leicaflavor </dev/null 2>&1 9>&-) || result=1
    printf '%s\n' "$output"
  fi
  # Re-query active APK ownership; a successful shell status alone is insufficient.
  remaining=$(CLASSPATH="$adapter" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P --uninstall "$MODDIR" </dev/null 9>&-) || exit $?
  case "$remaining" in *LC_ADAPTER*) result=1;; esac
  if [ "$(getprop ro.product.device)" != byron ]; then
    case "$remaining" in *LC_CAMERA_UPDATE*) result=1;; esac
  fi
  active_camera=$(CLASSPATH="$adapter" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P --camera-path "$MODDIR" </dev/null 9>&-) || exit $?
  if [ -z "$active_camera" ] || [ ! -f "$active_camera" ]; then
    echo 'UNINSTALL_CAMERA_PATH_PENDING: package manager has no active com.android.camera'
    result=1
  fi
  [ "$result" = 0 ] || { echo 'UNINSTALL_FAILED: signed staging retained for diagnosis'; exit 1; }
  echo "UNINSTALL_DONE $(date) original system camera preserved"
  clear_stage || exit 1
  exit 0
done
exit 1
