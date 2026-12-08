#!/system/bin/sh
set -eu
MODDIR=${0%/*}
. "$MODDIR/platform.sh"
stock_root_runtime
if [ "${1:-}" != ash ]; then
  exec "$ROOT_BUSYBOX" sh "$0" ash
fi
MODDIR=${0%/*}
RUNDIR=/data/adb/leica-camera-runtime
mkdir -p "$RUNDIR"
chmod 700 "$RUNDIR"
exec >> "$RUNDIR/stock-service.log" 2>&1
echo "START $(date)"
echo "BOOT_ID $(cat /proc/sys/kernel/random/boot_id)"
echo "ROOT_RUNTIME framework=$ROOT_FRAMEWORK busybox=$ROOT_BUSYBOX"
exec 9> "$RUNDIR/service.lock"
"$ROOT_BUSYBOX" flock -n 9 || exit 0
echo 'pending:boot-owner' > "$RUNDIR/gallery-status"
echo 'pending:boot-owner' > "$RUNDIR/status"
while [ "$(getprop sys.boot_completed)" != 1 ]; do sleep 2; done
[ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || exit 0
adapter_apk=
set -- "$MODDIR"/Leica-camera-*.apk
[ "$#" = 1 ] && [ -f "$1" ] || { echo 'STOCK_NATIVE_HELPER_COUNT_INVALID'; exit 1; }
adapter_apk=$1
state_check() {
  CLASSPATH="$adapter_apk" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P "${@}" "$MODDIR" 9>&-
}
if ! state_check --check; then
  touch "$MODDIR/disable"
  echo 'disabled:signature-or-integrity' > "$RUNDIR/status"
  echo 'pending:module-integrity' > "$RUNDIR/gallery-status"
  exit 1
fi
if ! state_check; then
  echo 'disabled:helper-verification' > "$RUNDIR/status"
  echo 'pending:helper-verification' > "$RUNDIR/gallery-status"
  exit 1
fi
if ! xiaomi_os_supported; then
  echo 'unsupported:platform' > "$RUNDIR/status"
  echo 'pending:platform' > "$RUNDIR/gallery-status"
  exit 0
fi
if ! stock_nezha_device_supported; then
  echo 'unsupported:device' > "$RUNDIR/status"
  echo 'pending:device' > "$RUNDIR/gallery-status"
  exit 0
fi
active_camera_sha=$(stock_package_sha com.android.camera 2>/dev/null || true)
if [ "$active_camera_sha" != "$STOCK_CAMERA_SHA" ]; then
  echo "unsupported:camera-apk:${active_camera_sha:-unavailable}" > "$RUNDIR/status"
  echo 'pending:camera-apk' > "$RUNDIR/gallery-status"
  exit 0
fi
editor_state=$(state_check --editor 2>&1) || editor_state=
printf '%s\n' "$editor_state" > "$RUNDIR/editor-state.log"
if ! printf '%s\n' "$editor_state" | grep -Fx 'LSPOSED_MODULE_ENABLED=1' >/dev/null \
    || ! printf '%s\n' "$editor_state" | grep -Fx 'LSPOSED_CAMERA_SCOPE=true' >/dev/null; then
  echo 'pending:LSPosed-camera-scope' > "$RUNDIR/status"
  echo 'pending:LSPosed-camera-scope' > "$RUNDIR/gallery-status"
  exit 0
fi
echo 'ready:stock-native' > "$RUNDIR/status"
expected_editor_sha=$(stock_editor_policy_sha 2>/dev/null || true)
active_editor_sha=$(stock_package_sha com.miui.mediaeditor 2>/dev/null || true)
should_start_gallery=0
if [ -z "$expected_editor_sha" ] || [ "$active_editor_sha" != "$expected_editor_sha" ]; then
  echo "pending:editor-apk:${active_editor_sha:-unavailable}" > "$RUNDIR/gallery-status"
else
  if printf '%s\n' "$editor_state" | grep -Fx 'LSPOSED_EDITOR_SCOPE=true' >/dev/null; then
    should_start_gallery=1
    echo 'pending:provider-holder-start' > "$RUNDIR/gallery-status"
  else
    echo 'pending:LSPosed-scope' > "$RUNDIR/gallery-status"
  fi
fi
holder_pid=
holder_stop=
holder_ready=
holder_done=
holder_log=
holder_owner_pid=
holder_owner_ticks=
holder_owner_boot=
holder_moddir=
holder_pid_ticks=
holder_active=0
holder_failed=0
holder_cmdline_matches() {
  [ -n "${1:-}" ] && [ -r "/proc/$1/cmdline" ] || return 1
  holder_cmdline=$("$ROOT_BUSYBOX" tr '\000' ' ' < "/proc/$1/cmdline" 2>/dev/null) || return 1
  case "$holder_cmdline" in
    *"com.kobbin.leicaflavor.P --hold-editor-provider $holder_moddir $holder_owner_pid $holder_owner_ticks $holder_owner_boot"*) return 0;;
  esac
  return 1
}
holder_child_alive() {
  [ -n "${holder_pid_ticks:-}" ] && [ -r "/proc/$1/stat" ] || return 1
  holder_stat=$(cat "/proc/$1/stat") || return 1
  holder_tail=${holder_stat##*) }
  holder_state=$(printf '%s\n' "$holder_tail" | "$ROOT_BUSYBOX" awk '{print $1}')
  case "$holder_state" in Z|X|x) return 1;; esac
  holder_ticks=$(printf '%s\n' "$holder_tail" | "$ROOT_BUSYBOX" awk '{print $20}')
  [ "$holder_ticks" = "$holder_pid_ticks" ]
}
holder_process_matches() {
  holder_child_alive "$1" || return 1
  holder_cmdline_matches "$1" || return 1
  holder_child_alive "$1"
}
holder_stop_owned() {
  [ -n "${holder_stop:-}" ] || return 0
  if [ -z "${holder_pid_ticks:-}" ] && [ -n "${holder_pid:-}" ] && [ -r "/proc/$holder_pid/stat" ]; then
    holder_pid_ticks=$(holder_owner_start_ticks "$holder_pid" 2>/dev/null || true)
  fi
  : > "$holder_stop"
  holder_wait=0
  while [ -n "${holder_pid:-}" ] && holder_child_alive "$holder_pid" && [ "$holder_wait" -lt 10 ]; do
    sleep 1
    holder_wait=$((holder_wait + 1))
  done
  if [ -n "${holder_pid:-}" ] && holder_child_alive "$holder_pid"; then
    kill -TERM "$holder_pid" 2>/dev/null || true
    holder_wait=0
    while holder_child_alive "$holder_pid" && [ "$holder_wait" -lt 5 ]; do
      sleep 1
      holder_wait=$((holder_wait + 1))
    done
  fi
  if [ -n "${holder_pid:-}" ] && holder_child_alive "$holder_pid"; then
    echo 'GALLERY_PROVIDER_HOLDER_TERM_TIMEOUT'
    kill -KILL "$holder_pid" 2>/dev/null || true
    holder_wait=0
    while holder_child_alive "$holder_pid" && [ "$holder_wait" -lt 5 ]; do
      sleep 1
      holder_wait=$((holder_wait + 1))
    done
  fi
  holder_safe_cleanup=0
  if [ -n "${holder_pid:-}" ]; then
    holder_status=$(cat "$holder_done" 2>/dev/null || true)
    if [ "$holder_status" = GALLERY_PROVIDER_HOLDER_RELEASED ] || \
        { [ -n "${holder_pid_ticks:-}" ] && ! holder_child_alive "$holder_pid"; } || \
        { [ -z "${holder_pid_ticks:-}" ] && [ ! -d "/proc/$holder_pid" ]; }; then
      holder_safe_cleanup=1
      if ! holder_child_alive "$holder_pid"; then wait "$holder_pid" 2>/dev/null || true; fi
    else
      echo 'GALLERY_PROVIDER_HOLDER_STOP_NOT_CONFIRMED: owner marker retained'
    fi
  else
    holder_safe_cleanup=1
  fi
  if [ "$holder_safe_cleanup" = 1 ]; then
    rm -f "$holder_stop" "$holder_ready" "$holder_done"
  fi
  holder_pid=
  holder_active=0
}
holder_owner_start_ticks() {
  holder_stat=$(cat "/proc/$1/stat") || return 1
  holder_tail=${holder_stat##*) }
  holder_ticks=$(printf '%s\n' "$holder_tail" | "$ROOT_BUSYBOX" awk '{print $20}')
  case "$holder_ticks" in ''|*[!0-9]*) return 1;; esac
  printf '%s\n' "$holder_ticks"
}
gallery_holder_start() {
  [ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || return 1
  [ ! -d /data/adb/modules_update/leica_camera_nezha28 ] || return 1
  holder_owner_pid=$$
  holder_owner_ticks=$(holder_owner_start_ticks "$holder_owner_pid") || return 1
  holder_owner_boot=$(cat /proc/sys/kernel/random/boot_id) || return 1
  holder_moddir=$(CDPATH= cd "$MODDIR" && pwd -P) || return 1
  holder_stop="$RUNDIR/provider-holder-stop.$holder_owner_boot.$holder_owner_pid.$holder_owner_ticks"
  holder_ready="$RUNDIR/provider-holder-ready.$holder_owner_boot.$holder_owner_pid.$holder_owner_ticks"
  holder_done="$RUNDIR/provider-holder-done.$holder_owner_boot.$holder_owner_pid.$holder_owner_ticks"
  holder_log="$RUNDIR/provider-holder.$holder_owner_boot.$holder_owner_pid.$holder_owner_ticks.log"
  [ ! -e "$holder_stop" ] || return 1
  rm -f "$holder_ready" "$holder_done"
  holder_pid_ticks=
  : > "$holder_log"
  CLASSPATH="$adapter_apk" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P \
    --hold-editor-provider "$holder_moddir" "$holder_owner_pid" "$holder_owner_ticks" "$holder_owner_boot" \
    >> "$holder_log" 2>&1 </dev/null 9>&- &
  holder_pid=$!
  holder_expected_ready="GALLERY_PROVIDER_HOLDER_READY $holder_pid $holder_owner_pid $holder_owner_ticks $holder_owner_boot"
  holder_wait=0
  while [ "$holder_wait" -lt 20 ]; do
    if [ -z "$holder_pid_ticks" ] && [ -r "/proc/$holder_pid/stat" ]; then
      holder_pid_ticks=$(holder_owner_start_ticks "$holder_pid" 2>/dev/null || true)
    fi
    if kill -0 "$holder_pid" 2>/dev/null && [ -d "/proc/$holder_pid" ]; then
      if holder_process_matches "$holder_pid" && [ -f "$holder_ready" ] \
          && grep -Fx "$holder_expected_ready" "$holder_ready" >/dev/null 2>&1 \
          && /system/bin/pidof com.miui.mediaeditor >/dev/null 2>&1; then
        holder_active=1
        echo 'ready:provider-holder' > "$RUNDIR/gallery-status"
        echo "GALLERY_PROVIDER_HOLDER_READY pid=$holder_pid owner=$holder_owner_pid"
        return 0
      fi
    fi
    if [ -f "$holder_done" ] || ! kill -0 "$holder_pid" 2>/dev/null || [ ! -d "/proc/$holder_pid" ]; then break; fi
    sleep 1
    holder_wait=$((holder_wait + 1))
  done
  holder_failed=1
  echo 'pending:provider-holder-start' > "$RUNDIR/gallery-status"
  echo 'GALLERY_PROVIDER_HOLDER_PENDING: startup gate or bounded handshake failed'
  holder_stop_owned
  return 1
}
gallery_holder_monitor() {
  [ "$holder_active" = 1 ] || return 0
  if [ -f "$holder_done" ] || ! holder_process_matches "$holder_pid"; then
    holder_active=0
    holder_failed=1
    echo 'pending:provider-holder-exited' > "$RUNDIR/gallery-status"
    echo 'GALLERY_PROVIDER_HOLDER_PENDING: provider or owner exited; no automatic restart'
  fi
}
controller_exit() {
  result=$?
  set +e
  active_before_exit=$holder_active
  holder_stop_owned
  if [ "$active_before_exit" = 1 ]; then echo 'pending:provider-owner-stopped' > "$RUNDIR/gallery-status"; fi
  echo "CONTROLLER_EXIT $(date) result=$result"
}
trap controller_exit EXIT
trap 'exit 0' HUP INT TERM
if [ "$should_start_gallery" = 1 ]; then gallery_holder_start || true; fi
checks=0
while [ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] \
    && [ ! -d /data/adb/modules_update/leica_camera_nezha28 ]; do
  gallery_holder_monitor
  checks=$((checks + 1))
  if [ "$checks" -ge 20 ]; then
    checks=0
    if ! state_check --check || ! state_check; then
      touch "$MODDIR/disable"
      echo 'disabled:helper-integrity' > "$RUNDIR/status"
      exit 1
    fi
    active_camera_sha=$(stock_package_sha com.android.camera 2>/dev/null || true)
    if [ "$active_camera_sha" != "$STOCK_CAMERA_SHA" ]; then
      echo "unsupported:camera-apk:${active_camera_sha:-unavailable}" > "$RUNDIR/status"
      exit 0
    fi
    if [ "$holder_active" = 1 ]; then
      active_editor_sha=$(stock_package_sha com.miui.mediaeditor 2>/dev/null || true)
      if [ "$active_editor_sha" != "$expected_editor_sha" ]; then
        echo 'pending:editor-apk-changed' > "$RUNDIR/gallery-status"
        exit 0
      fi
    fi
  fi
  sleep 3
done
