#!/system/bin/sh
set -u
MODDIR=${0%/*}
STAGE=/data/adb/leica-camera-uninstall
LOG=/data/adb/leica-camera-uninstall.log
ORIGINAL=/data/adb/modules/leica_camera_nezha28
PENDING=/data/adb/modules_update/leica_camera_nezha28
RESUME=/data/adb/service.d/leica-camera-uninstall.sh
if [ "$0" = "$RESUME" ]; then
  [ -f "$STAGE/module/uninstall.sh" ] && [ "$RESUME" -ef "$STAGE/module/uninstall.sh" ] || exit 1
  MODDIR=$STAGE/module
  . "$MODDIR/platform.sh" || exit 1
  stock_root_runtime || exit 1
  nohup "$ROOT_BUSYBOX" sh "$MODDIR/uninstall.sh" --cleanup </dev/null >> "$LOG" 2>&1 &
  exit 0
fi
. "$MODDIR/platform.sh" || exit 1
stock_root_runtime || exit 1
if [ "${1:-}" != --cleanup ]; then
  [ -f "$MODDIR/app-installed" ] || exit 0
  umask 077
  [ ! -e "$STAGE" ] && [ ! -L "$STAGE" ] || { echo 'UNINSTALL_STAGE_EXISTS: prior cleanup retained; refusing overwrite'; exit 1; }
  [ ! -e "$RESUME" ] && [ ! -L "$RESUME" ] || { echo 'UNINSTALL_RESUME_EXISTS: refusing overwrite'; exit 1; }
  [ ! -L /data/adb/service.d ] || exit 1
  mkdir -p /data/adb/service.d || exit 1
  mkdir "$STAGE" || exit 1
  "$ROOT_BUSYBOX" cp -al "$MODDIR" "$STAGE/module" || exit 1
  ln "$STAGE/module/uninstall.sh" "$RESUME" || exit 1
  chmod 700 "$RESUME" || exit 1
  nohup "$ROOT_BUSYBOX" sh "$STAGE/module/uninstall.sh" --cleanup </dev/null > "$LOG" 2>&1 &
  exit 0
fi
[ "$MODDIR" = "$STAGE/module" ] && [ ! -L "$STAGE" ] || exit 1
exec 9> "$STAGE/cleanup.lock"
"$ROOT_BUSYBOX" flock -n 9 || exit 0
echo "UNINSTALL_WAIT $(date)"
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
for pause in 1 2 3 4 5; do
  [ -d "$ORIGINAL" ] || break
  [ -f "$ORIGINAL/remove" ] || break
  sleep 1
done
if [ -d "$ORIGINAL" ]; then
  if [ -f "$ORIGINAL/remove" ]; then echo 'UNINSTALL_DIRECTORY_PENDING: retry next boot'; exit 1; fi
  echo 'UNINSTALL_CANCELLED: module reinstalled'
  clear_stage || exit 1
  exit 0
fi
set -- "$MODDIR"/Leica-camera-*.apk
[ "$#" = 1 ] && [ -f "$1" ] || { echo 'UNINSTALL_ADAPTER_COUNT_INVALID'; exit 1; }
adapter=$1
owned=$(CLASSPATH="$adapter" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P --uninstall "$MODDIR" </dev/null 9>&-) || exit $?
case "$owned" in *LC_CAMERA_UPDATE*) echo 'STOCK_UNINSTALL_REFUSED_CAMERA_UPDATE_TOKEN'; exit 1;; esac
if printf '%s\n' "$owned" | grep -qx LC_ADAPTER; then
  cancel_if_reinstalled || exit 1
  output=$(/system/bin/pm uninstall com.kobbin.leicaflavor </dev/null 2>&1 9>&-) || { printf '%s\n' "$output"; exit 1; }
  printf '%s\n' "$output"
fi
remaining=$(CLASSPATH="$adapter" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P --uninstall "$MODDIR" </dev/null 9>&-) || exit $?
case "$remaining" in *LC_CAMERA_UPDATE*|*LC_ADAPTER*) echo 'STOCK_UNINSTALL_FAILED: signed staging retained'; exit 1;; esac
echo "STOCK_UNINSTALL_DONE $(date) removed only the owned Leica camera helper"
clear_stage || exit 1
