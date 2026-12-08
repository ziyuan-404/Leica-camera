#!/system/bin/sh
# Reuse the six field-tested scripts only after checking the actual camera ABI.
set -eu
. "${0%/*}/root-runtime.sh"
# mksh closes high descriptors on exec; use the same ash as KernelSU boot.
if [ "${1:-}" != ash ]; then
  exec "$ROOT_BUSYBOX" sh "$0" ash
fi
MODDIR=${0%/*}
BASE=/data/vendor/camera/leica-moment-nezha28
RUNDIR=/data/adb/leica-camera-runtime
mkdir -p "$RUNDIR"
chmod 700 "$RUNDIR"
exec >> "$RUNDIR/service.log" 2>&1
echo "START $(date)"
echo "BOOT_ID $(cat /proc/sys/kernel/random/boot_id)"
echo "ROOT_RUNTIME framework=$ROOT_FRAMEWORK busybox=$ROOT_BUSYBOX"
echo 'pending:boot-owner' > "$RUNDIR/gallery-status"
exec 9> "$RUNDIR/service.lock"
"$ROOT_BUSYBOX" flock -n 9 || exit 0
echo waiting-boot > "$RUNDIR/status"
setprop sys.leica_camera.guard blocked
setprop sys.leica_camera.profile ""
setprop sys.leica_camera.runtime pending
setprop sys.leica_camera.m10r_ready '' || true
while [ "$(getprop sys.boot_completed)" != 1 ]; do sleep 2; done
[ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || exit 0
[ "$(getenforce)" = Enforcing ]
cd "$MODDIR"
adapter_apk=$(ls "$MODDIR"/Leica-camera-*.apk)
state_check() {
  CLASSPATH="$adapter_apk" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P "${1:---repair}" "$MODDIR" 9>&-
}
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
gallery_health_bundle_pid() {
  case "$1" in *'
'*) return 0;; esac
  printf '%s\n' "$1" | sed -n \
    -e 's/^Result: Bundle\[{leica_gallery_ready=true, provider_pid=\([0-9][0-9]*\)}\]$/\1/p' \
    -e 's/^Result: Bundle\[{provider_pid=\([0-9][0-9]*\), leica_gallery_ready=true}\]$/\1/p'
}
gallery_provider_health() {
  health_pid_before=$(/system/bin/pidof com.miui.mediaeditor 2>/dev/null) || return 1
  case "$health_pid_before" in ''|*[!0-9]*) echo 'GALLERY_PROVIDER_HEALTH_BAD_INITIAL_PID'; return 1;; esac
  health_call_result=0
  health_output=$("$ROOT_BUSYBOX" timeout -k 1 5 /system/bin/content call --user 0 --uri content://com.miui.mediaeditor.api --method leica_camera_gallery_ready_v1 2>&1) || health_call_result=$?
  if [ "$health_call_result" != 0 ]; then
    echo 'GALLERY_PROVIDER_HEALTH_CALL_FAILED: bounded timeout or content error'
    return 1
  fi
  health_pid_after=$(/system/bin/pidof com.miui.mediaeditor 2>/dev/null) || return 1
  case "$health_pid_after" in ''|*[!0-9]*) echo 'GALLERY_PROVIDER_HEALTH_BAD_FINAL_PID'; return 1;; esac
  [ "$health_pid_before" = "$health_pid_after" ] || { echo 'GALLERY_PROVIDER_HEALTH_PID_CHANGED'; return 1; }
  health_bundle_pid=$(gallery_health_bundle_pid "$health_output")
  case "$health_bundle_pid" in ''|*[!0-9]*) echo 'GALLERY_PROVIDER_HEALTH_BAD_BUNDLE'; return 1;; esac
  [ "$health_bundle_pid" = "$health_pid_after" ] || { echo 'GALLERY_PROVIDER_HEALTH_BUNDLE_PID_MISMATCH'; return 1; }
  echo "GALLERY_PROVIDER_HEALTH_OK pid=$health_bundle_pid"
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
        echo 'pending:provider-health' > "$RUNDIR/gallery-status"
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
m10r_watch_pid=
m10r_watch_ticks=
stop_m10r_watch() {
  [ -n "$m10r_watch_pid" ] || return 0
  if [ -n "$m10r_watch_ticks" ] &&
      [ "$(holder_owner_start_ticks "$m10r_watch_pid" 2>/dev/null || true)" = "$m10r_watch_ticks" ]; then
    kill -TERM "$m10r_watch_pid" 2>/dev/null || true
  fi
  wait "$m10r_watch_pid" 2>/dev/null || true
  m10r_watch_pid=
  m10r_watch_ticks=
}
watch_m10r_bridge() {
  expected="$CAMERA_PROFILE:$1"
  [ "$(getprop sys.leica_camera.m10r_ready)" = "$expected" ] || return 0
  # Subscribe to a single provider health event without scanning the service log.
  logcat -b main --pid="$1" -v raw -e '"event":"m10r-awb-bridge-down","pid":'"$1"',' \
    -m 1 -s LeicaNativeEvents:I '*:S' &
  health_logger=$!
  health_logger_ticks=$(holder_owner_start_ticks "$health_logger" 2>/dev/null || true)
  trap 'if [ -n "$health_logger_ticks" ] && [ "$(holder_owner_start_ticks "$health_logger" 2>/dev/null || true)" = "$health_logger_ticks" ]; then kill -TERM "$health_logger" 2>/dev/null || true; fi' EXIT
  trap 'exit 0' HUP INT TERM
  wait "$health_logger" || true
  if [ "$(getprop sys.leica_camera.m10r_ready)" = "$expected" ]; then
    setprop sys.leica_camera.m10r_ready '' || true
    echo "M10R_BRIDGE_DOWN provider=$1"
  fi
}
controller_exit() {
  result=$?
  set +e
  stop_m10r_watch
  holder_stop_owned
  echo 'pending:provider-owner-stopped' > "$RUNDIR/gallery-status"
  setprop sys.leica_camera.profile ""
  setprop sys.leica_camera.runtime stopped
  setprop sys.leica_camera.m10r_ready '' || true
  echo "CONTROLLER_EXIT $(date) result=$result"
  setprop ctl.start cameraserver
}
trap controller_exit EXIT
trap 'exit 0' HUP INT TERM
# Unsupported installs intentionally omit the adapter. Authenticate and repair
# files first; require an active adapter only after the real ABI is supported.
camera_startup_stage verify-runtime-start
if ! state_check --repair-files || ! camera_sha256sum -c runtime.sha256 >/dev/null; then
  touch "$MODDIR/disable"
  setprop sys.leica_camera.guard blocked
  echo 'disabled:state-check:reinstall-and-reboot' > "$RUNDIR/status"
  exit 1
fi
camera_startup_stage verify-runtime-ready
echo initializing > "$RUNDIR/status"
nohup sh "$MODDIR/diagnostics.sh" > "$RUNDIR/diagnostics.log" 2>&1 </dev/null 9>&- &
. "$MODDIR/platform.sh"
if ! xiaomi_os_supported; then
  echo 'unsupported:platform' > "$RUNDIR/status"
  exit 0
fi
if camera_byron_requested; then
  # This profile never owns the vendor provider or the Gallery service.
  trap - EXIT
  setprop sys.leica_camera.stock_backend ''
  if camera_byron_stock_supported "$adapter_apk" && state_check; then
    setprop sys.leica_camera.stock_backend byron-os4050
    setprop sys.leica_camera.runtime stock-byron
    echo 'stock-backend:byron-os4050' > "$RUNDIR/status"
    echo 'stock:byron-os4050' > "$RUNDIR/gallery-status"
  else
    echo 'unsupported:byron-firmware-or-camera' > "$RUNDIR/status"
  fi
  {
    echo "ro.product.device=$(getprop ro.product.device)"
    echo "ro.build.version.incremental=$(getprop ro.build.version.incremental)"
    cat "$RUNDIR/status"
  } > "$MODDIR/compatibility.log"
  exit 0
fi
if ! camera_abi_supported; then
  echo "unsupported:${ABI_REASON:-camera-abi}" > "$RUNDIR/status"
  echo '作者：酷安kobbin；相机底层待适配，未修改系统相机'
  exit 0
fi
camera_startup_stage abi-ready
installed_core=$(sed -n '3p' "$MODDIR/camera-preload.conf" 2>/dev/null || true)
if [ -n "$installed_core" ] && [ "$installed_core" != "$CAMERA_CORE_SHA" ]; then
  echo 'unsupported:profile-changed:reinstall-zip' > "$RUNDIR/status"
  echo '相机 ABI 配置已变更，请重新刷入安装包以加载对应载荷'
  exit 0
fi
if ! state_check; then
  touch "$MODDIR/disable"
  setprop sys.leica_camera.guard blocked
  echo 'disabled:state-check:reinstall-and-reboot' > "$RUNDIR/status"
  exit 1
fi
if ! camera_restore_labels; then
  echo 'failed:payload-labels:check-service.log' > "$RUNDIR/status"
  exit 1
fi
setprop sys.leica_camera.guard ready
# Gallery remains pending until holder and installed-provider health both pass.
# Refresh only the regenerable Gallery capability cache after that gate.
echo waiting-unlock > "$RUNDIR/status"
while [ "$(getprop sys.user.0.ce_available)" != true ]; do sleep 2; done
camera_startup_stage user-unlocked
. "$MODDIR/camera-install.sh"
if ! camera_finish_install; then
  if camera_refresh_preload; then
    echo 'waiting-reboot:camera-preload' > "$RUNDIR/status"
    echo '已验证 OTA 后的相机 ABI 并更新预装相机指纹；重启后继续加载'
    exit 0
  fi
  echo 'failed:camera-install:check-camera-preload.log-and-service.log' > "$RUNDIR/status"
  echo '原签名相机安装未完成，停止底层加载；请检查开机挂载及安装日志'
  exit 1
fi
camera_startup_stage camera-install-ready
setprop sys.leica_camera.profile "$CAMERA_PROFILE"
. "$MODDIR/editor-install.sh"
if editor_prepare; then
  if gallery_holder_start; then
    if gallery_provider_health; then
      if gallery_refresh_capabilities; then
        echo 'ready:provider-health' > "$RUNDIR/gallery-status"
        echo 'GALLERY_READY: provider hook health verified and capability cache invalidated'
      else
        echo 'pending:capability-refresh:check-editor-state.log' > "$RUNDIR/gallery-status"
        holder_stop_owned
        echo 'GALLERY_PENDING: capability refresh failed; camera runtime remains independent'
      fi
    else
      echo 'pending:provider-health:check-editor-state.log' > "$RUNDIR/gallery-status"
      holder_stop_owned
      echo 'GALLERY_PENDING: provider hook health failed; camera runtime remains independent'
    fi
  else
    echo 'pending:editor-or-provider-holder:check-editor-state.log' > "$RUNDIR/gallery-status"
    echo 'GALLERY_PROVIDER_HOLDER_PENDING: camera runtime remains independent'
  fi
else
  echo 'pending:editor-install-or-scope:check-editor-state.log' > "$RUNDIR/gallery-status"
  echo 'GALLERY_EDITOR_PENDING: camera runtime remains independent'
fi
if [ -f "$MODDIR/editor-state.log" ] && grep -Eq '^LSPOSED_(MODULE_ENABLED=[0-]|CAMERA_SCOPE=false)' "$MODDIR/editor-state.log" &&
   ! grep -q '^LSPOSED_SCOPE_QUERY_UNAVAILABLE=' "$MODDIR/editor-state.log"; then
  echo 'pending:lsposed-camera-scope' > "$RUNDIR/status"
  echo '相机作用域未启用；在 LSPosed 启用本模块和 com.android.camera 后重启'
  exit 0
fi
private_harbo_split_profile() {
  case "${PROFILE_DIR:-}" in
    "$MODDIR/profiles/myron-os4040"|"$MODDIR/profiles/myron-os4050"|"$MODDIR/profiles/pandora"|"$MODDIR/profiles/pandora-os4020"|"$MODDIR/profiles/popsicle"|"$MODDIR/profiles/popsicle-os4020"|"$MODDIR/profiles/pudding"|"$MODDIR/profiles/pudding-os4020"|"$MODDIR/profiles/pudding-os4040"|"$MODDIR/profiles/pandora-os4050"|"$MODDIR/profiles/pandora-os4060"|"$MODDIR/profiles/pandora-os4080"|"$MODDIR/profiles/popsicle-os4050"|"$MODDIR/profiles/pudding-os4050"|"$MODDIR/profiles/pudding-os4060"|"$MODDIR/profiles/popsicle-os4060"|"$MODDIR/profiles/popsicle-os4080"|"$MODDIR/profiles/myron-os4060") return 0;;
    *) return 1;;
  esac
}
stage_private_harbo_json() {
  private_harbo_split_profile || { echo 'PRIVATE_HARBO_UNSUPPORTED_PROFILE'; return 1; }
  private_harbo_source=$MODDIR/harbo/harbo_sr_config.json
  private_harbo_destination=/data/vendor/lc/harbo.json
  private_harbo_tmp=/data/vendor/lc/.harbo.json.tmp.$$
  private_harbo_expected=a2be1f124b95c3af028f353d53557c669b64123e26eee828ef8b73de4a44e85f
  [ -d /data/vendor/lc ] && [ ! -L /data/vendor/lc ] || return 1
  [ -f "$private_harbo_source" ] && [ ! -L "$private_harbo_source" ] || return 1
  [ ! -L "$private_harbo_destination" ] || return 1
  [ ! -e "$private_harbo_destination" ] || [ -f "$private_harbo_destination" ] || return 1
  [ ! -e "$private_harbo_tmp" ] && [ ! -L "$private_harbo_tmp" ] || return 1
  private_harbo_source_sha=$(camera_sha256sum "$private_harbo_source" | cut -d' ' -f1)
  [ "$private_harbo_source_sha" = "$private_harbo_expected" ] || return 1
  cp "$private_harbo_source" "$private_harbo_tmp" || { rm -f "$private_harbo_tmp"; return 1; }
  chmod 0644 "$private_harbo_tmp" || { rm -f "$private_harbo_tmp"; return 1; }
  chcon u:object_r:vendor_file:s0 "$private_harbo_tmp" || { rm -f "$private_harbo_tmp"; return 1; }
  private_harbo_tmp_sha=$(camera_sha256sum "$private_harbo_tmp" | cut -d' ' -f1)
  if [ "$private_harbo_tmp_sha" != "$private_harbo_expected" ]; then
    rm -f "$private_harbo_tmp"
    return 1
  fi
  mv -f "$private_harbo_tmp" "$private_harbo_destination" || { rm -f "$private_harbo_tmp"; return 1; }
  private_harbo_readback_sha=$(camera_sha256sum "$private_harbo_destination" | cut -d' ' -f1)
  [ "$private_harbo_readback_sha" = "$private_harbo_expected" ] || return 1
  private_harbo_label=$(ls -Zd "$private_harbo_destination" 2>/dev/null | awk '{print $1}')
  [ "$private_harbo_label" = u:object_r:vendor_file:s0 ] || return 1
  echo "PRIVATE_HARBO_JSON_READY sha=$private_harbo_readback_sha label=$private_harbo_label"
}
if ! stage_private_harbo_json; then
  echo 'PRIVATE_HARBO_JSON_STAGE_FAILED'
  exit 1
fi
# Mounts are private to this module; the original partitions are never written.
am force-stop --user 0 com.android.camera </dev/null >/dev/null 2>&1
setprop ctl.stop cameraserver
current=$(camera_sha256sum /odm/lib64/hw/com.qti.chi.override.so | cut -d' ' -f1)
patched=$(camera_sha256sum "$PROFILE_DIR/chi-override.so" | cut -d' ' -f1)
original=$(awk '$2=="lib64/hw/com.qti.chi.override.so" {print $1}' "$PROFILE_DIR/stock-native.sha256")
if [ "$current" = "$patched" ]; then
    :
elif [ -n "$original" ] && [ "$current" = "$original" ]; then
    layer=$BASE/ksu-layer
    mkdir -p "$layer"
    mount -t tmpfs -o size=16m,mode=755 leica-camera-ksu "$layer"
    mkdir -p "$layer/hw"
    cp "$PROFILE_DIR/chi-override.so" "$layer/hw/com.qti.chi.override.so"
    chown root:root "$layer" "$layer/hw" "$layer/hw/com.qti.chi.override.so"
    chmod 0755 "$layer" "$layer/hw"
    chmod 0644 "$layer/hw/com.qti.chi.override.so"
    [ "$(stat -c %a "$layer")" = 755 ] && [ "$(stat -c %a "$layer/hw")" = 755 ] && [ "$(stat -c %a "$layer/hw/com.qti.chi.override.so")" = 644 ] || exit 1
    [ "$(camera_sha256sum "$layer/hw/com.qti.chi.override.so" | cut -d' ' -f1)" = "$patched" ] || exit 1
    chcon -R u:object_r:vendor_file:s0 "$layer"
    mount -t overlay overlay -o "ro,lowerdir=$layer:/odm/lib64" /odm/lib64
else
    echo 'Unknown CHI; refusing to mount'; exit 1
fi
if ! awk '$5=="/odm/etc/camera" && /config-delta/ {f=1} END{exit !f}' /proc/self/mountinfo; then
  # The device rejects case-folded F2FS lower layers; use the same tmpfs pattern as CHI.
  config_layer=$BASE/config-delta-layer
  mkdir -p "$config_layer"
  mount -t tmpfs -o size=420m,mode=755 leica-camera-config "$config_layer"
  cp -R "$BASE/config-delta/." "$config_layer/"
  # Keep each profile's stock Harbo JSON for its original OEM path; HDSR reads P1 JSON privately.
  # Preserve the existing P1 model and tone overlays below.
  if ! private_harbo_split_profile; then echo 'PRIVATE_HARBO_UNSUPPORTED_PROFILE'; exit 1; fi
  cp "$MODDIR"/harbo/harbo_sr_p1_*.minn "$MODDIR"/harbo/harbo_o1_sr_tone.minn "$config_layer/"
  # Apply the DSAC queue limit on profiles with the same OEM DSAC binary.
  dsac_library=/odm/lib64/libcom.xiaomi.dsac.so
  dsac_stock=/odm/etc/camera/xiaomi/DSACSettings.json
  dsac_key='"DelayTimeMaxLimit"[[:space:]]*:'
  dsac_delay='"DelayTimeMaxLimit"[[:space:]]*:[[:space:]]*600000([[:space:]]*([,}]|$))'
  if [ -r "$dsac_library" ] && [ -r "$dsac_stock" ] &&
      [ "$(camera_sha256sum "$dsac_library" | cut -d' ' -f1)" = afe376b2c0352e1b85beafeb8601d276770abb6839c9775c25c517d144016f22 ] &&
      [ "$(grep -o "$dsac_key" "$dsac_stock" | wc -l)" -eq 1 ] &&
      grep -Eq "$dsac_delay" "$dsac_stock"; then
    mkdir -p "$config_layer/xiaomi"
    sed -E "s/$dsac_delay/\"DelayTimeMaxLimit\": 5000\1/" "$dsac_stock" > "$config_layer/xiaomi/DSACSettings.json"
    echo 'DSAC foreground queue limit: 600000 -> 5000 ms; thermal thresholds preserved'
  fi
  [ -z "$(find "$config_layer" ! -type d ! -type f -print)" ] || exit 1
  chown -R root:root "$config_layer"
  find "$config_layer" -type d -exec chmod 0755 {} \;
  find "$config_layer" -type f -exec chmod 0644 {} \;
  [ -z "$(find "$config_layer" -type d ! -perm 0755 -print)" ] && [ -z "$(find "$config_layer" -type f ! -perm 0644 -print)" ] || exit 1
  chcon -R u:object_r:vendor_configs_file:s0 "$config_layer"
  mount -t overlay overlay -o "ro,lowerdir=$config_layer:/odm/etc/camera" /odm/etc/camera
fi
setprop ctl.restart vendor.camera-provider || echo "PROVIDER_RESTART_FAILED"
camera_startup_stage provider-restarted
sleep 2
last=
attempts=0
ready_since=0
degraded=0
checks=0
retry_after=0
setprop sys.leica_camera.runtime pending
# Keep operational races out of errexit; integrity/setup failures still fail closed.
while [ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ]; do
  gallery_holder_monitor
  now=$(cut -d. -f1 /proc/uptime)
  setprop sys.leica_camera.heartbeat "$now" || true
  checks=$((checks + 1))
  if [ "$checks" -ge 300 ] && [ ! -d /data/adb/modules_update/leica_camera_nezha28 ]; then
    checks=0
    if ! state_check; then
      echo 'disabled:state-check:reinstall-and-reboot' > "$RUNDIR/status"
      exit 1
    fi
  fi
  if [ -f "$RUNDIR/recover-request" ]; then
    rm -f "$RUNDIR/recover-request"
    echo "RECOVERY_REQUEST $(date)"
    # Retained scripts cannot be safely reloaded into a partly initialized PID.
    last=$(pidof vendor.qti.camera.provider-service_64 || true)
    ready_since=0
    setprop sys.leica_camera.runtime pending || true
    if setprop ctl.restart vendor.camera-provider; then
      attempts=0; degraded=0; retry_after=0
      echo waiting-provider > "$RUNDIR/status"
    else
      degraded=1
      setprop sys.leica_camera.runtime degraded || true
      echo 'degraded:provider-restart:tap-module-action-or-reboot' > "$RUNDIR/status"
      echo 'RECOVERY_REQUEST_RESTART_FAILED'
    fi
  fi
  target=$(pidof vendor.qti.camera.provider-service_64 || true)
  if [ "$degraded" = 1 ] && [ "$retry_after" -gt 0 ] && [ "$now" -ge "$retry_after" ]; then
    active_clients=$(/system/bin/dumpsys media.camera </dev/null 2>/dev/null | awk '/^Active Camera Clients:/ {a=1;next} a && /^Allowed user IDs:/ {a=0} a {print}' | tr -d '[:space:]')
    if [ "$active_clients" != '[]' ]; then
      retry_after=$((now + 30))
      sleep 3
      continue
    fi
    # Bounded bursts separated by a quiet period; never reload a partial PID.
    echo "RECOVERY_COOLDOWN_RETRY $(date)"
    last=$target
    if setprop ctl.restart vendor.camera-provider; then
      attempts=0; degraded=0; ready_since=0; retry_after=0
      echo waiting-provider > "$RUNDIR/status"
    else
      retry_after=$((now + 120))
    fi
  fi
  if [ -n "$last" ] && [ "$target" = "$last" ] && [ "$ready_since" -gt 0 ] && [ $((now - ready_since)) -ge 60 ]; then
    attempts=0
  fi
  if [ "$target" != "$last" ] || [ -z "$target" ]; then
    setprop sys.leica_camera.runtime pending || true
    stop_m10r_watch
    if [ "$degraded" = 0 ]; then
      if [ "$attempts" -ge 3 ]; then
        degraded=1
        retry_after=$((now + 120))
        echo 'degraded:recovery-budget:tap-module-action' > "$RUNDIR/status"
        setprop sys.leica_camera.runtime degraded || true
        setprop ctl.start cameraserver || true
        echo "RECOVERY_DEGRADED $(date) target=$target attempts=$attempts"
      elif [ -z "$target" ]; then
        echo waiting-provider > "$RUNDIR/status"
      else
        echo "loading:$target" > "$RUNDIR/status"
        echo "RECOVERY_LOAD $(date) previous=$last target=$target attempt=$((attempts + 1))"
        am force-stop --user 0 com.android.camera </dev/null >/dev/null 2>&1 || true
        if setprop ctl.stop cameraserver; then
          sleep 1
          target=$(pidof vendor.qti.camera.provider-service_64 || true)
          if [ -n "$target" ]; then
            attempts=$((attempts + 1))
            if /system/bin/sh "$MODDIR/session.sh" "$target" "$PROFILE_DIR" 9>&- && [ "$(pidof vendor.qti.camera.provider-service_64 || true)" = "$target" ]; then
              last=$target
              if [ "$(getprop sys.leica_camera.m10r_ready)" = "$CAMERA_PROFILE:$target" ]; then
                watch_m10r_bridge "$target" 9>&- &
                m10r_watch_pid=$!
                m10r_watch_ticks=$(holder_owner_start_ticks "$m10r_watch_pid" 2>/dev/null || true)
              fi
              ready_since=$(cut -d. -f1 /proc/uptime)
              setprop sys.leica_camera.heartbeat "$ready_since" || true
              setprop sys.leica_camera.runtime "ready:$target" || true
              echo "ready:$target:0.438" > "$RUNDIR/status"
              echo "READY $(date) provider=$target"
              camera_startup_stage runtime-ready
              rm -f "$RUNDIR/failure-last.txt"
            else
              echo "RECOVERY_FAILED $(date) target=$target attempts=$attempts"
              /system/bin/sh "$MODDIR/diagnostics.sh" export 9>&- >/dev/null 2>&1 || true
              setprop ctl.restart vendor.camera-provider || echo 'PROVIDER_RESTART_FAILED'
            fi
          else
            echo 'PROVIDER_DISAPPEARED before=session'
            echo waiting-provider > "$RUNDIR/status"
          fi
        else
          attempts=$((attempts + 1))
          echo 'CAMERASERVER_STOP_FAILED'
        fi
      fi
    else
      setprop sys.leica_camera.runtime degraded || true
    fi
  fi
  sleep 3
done
