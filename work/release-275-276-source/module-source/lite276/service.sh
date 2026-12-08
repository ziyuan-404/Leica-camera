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
exec 9> "$RUNDIR/service.lock"
"$ROOT_BUSYBOX" flock -n 9 || exit 0
echo waiting-boot > "$RUNDIR/status"
setprop sys.leica_camera.guard blocked
setprop sys.leica_camera.runtime pending
while [ "$(getprop sys.boot_completed)" != 1 ]; do sleep 2; done
[ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || exit 0
[ "$(getenforce)" = Enforcing ]
cd "$MODDIR"
adapter_apk=$(ls "$MODDIR"/Leica-camera-*.apk)
state_check() {
  CLASSPATH="$adapter_apk" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P "${1:---repair}" "$MODDIR" 9>&-
}
controller_exit() {
  result=$?
  set +e
  setprop sys.leica_camera.runtime stopped
  echo "CONTROLLER_EXIT $(date) result=$result"
  setprop ctl.start cameraserver
}
trap controller_exit EXIT
trap 'exit 0' HUP INT TERM
# Unsupported installs intentionally omit the adapter. Authenticate and repair
# files first; require an active adapter only after the real ABI is supported.
if ! state_check --repair-files || ! sha256sum -c runtime.sha256 >/dev/null; then
  touch "$MODDIR/disable"
  setprop sys.leica_camera.guard blocked
  echo 'disabled:state-check:reinstall-and-reboot' > "$RUNDIR/status"
  exit 1
fi
echo initializing > "$RUNDIR/status"
nohup sh "$MODDIR/diagnostics.sh" > "$RUNDIR/diagnostics.log" 2>&1 </dev/null 9>&- &
. "$MODDIR/platform.sh"
if ! xiaomi_os_supported; then
  echo 'unsupported:platform' > "$RUNDIR/status"
  exit 0
fi
if ! camera_abi_supported; then
  echo "unsupported:${ABI_REASON:-camera-abi}" > "$RUNDIR/status"
  echo '作者：酷安kobbin；相机底层待适配，未修改系统相机'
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
echo waiting-unlock > "$RUNDIR/status"
while [ "$(getprop sys.user.0.ce_available)" != true ]; do sleep 2; done
. "$MODDIR/camera-install.sh"
if ! camera_finish_install; then
  echo 'failed:camera-install:check-camera-preload.log-and-service.log' > "$RUNDIR/status"
  echo '原签名相机安装未完成，停止底层加载；请检查开机挂载及安装日志'
  exit 1
fi
private_harbo_split_profile() {
  [ "${PROFILE_DIR:-}" = "$MODDIR/profiles/pandora-os4020" ]
}
stage_private_harbo_json() {
  private_harbo_split_profile || return 0
  private_harbo_source=$MODDIR/harbo/harbo_sr_config.json
  private_harbo_destination=/data/vendor/lc/harbo.json
  private_harbo_tmp=/data/vendor/lc/.harbo.json.tmp.$$
  private_harbo_expected=a2be1f124b95c3af028f353d53557c669b64123e26eee828ef8b73de4a44e85f
  [ -d /data/vendor/lc ] && [ ! -L /data/vendor/lc ] || return 1
  [ -f "$private_harbo_source" ] && [ ! -L "$private_harbo_source" ] || return 1
  [ ! -L "$private_harbo_destination" ] || return 1
  [ ! -e "$private_harbo_destination" ] || [ -f "$private_harbo_destination" ] || return 1
  [ ! -e "$private_harbo_tmp" ] && [ ! -L "$private_harbo_tmp" ] || return 1
  private_harbo_source_sha=$(sha256sum "$private_harbo_source" | cut -d' ' -f1)
  [ "$private_harbo_source_sha" = "$private_harbo_expected" ] || return 1
  cp "$private_harbo_source" "$private_harbo_tmp" || { rm -f "$private_harbo_tmp"; return 1; }
  chmod 0644 "$private_harbo_tmp" || { rm -f "$private_harbo_tmp"; return 1; }
  chcon u:object_r:vendor_file:s0 "$private_harbo_tmp" || { rm -f "$private_harbo_tmp"; return 1; }
  private_harbo_tmp_sha=$(sha256sum "$private_harbo_tmp" | cut -d' ' -f1)
  if [ "$private_harbo_tmp_sha" != "$private_harbo_expected" ]; then
    rm -f "$private_harbo_tmp"
    return 1
  fi
  mv -f "$private_harbo_tmp" "$private_harbo_destination" || { rm -f "$private_harbo_tmp"; return 1; }
  private_harbo_readback_sha=$(sha256sum "$private_harbo_destination" | cut -d' ' -f1)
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
current=$(sha256sum /odm/lib64/hw/com.qti.chi.override.so | cut -d' ' -f1)
patched=$(sha256sum "$PROFILE_DIR/chi-override.so" | cut -d' ' -f1)
original=$(awk '$2=="lib64/hw/com.qti.chi.override.so" {print $1}' "$PROFILE_DIR/stock-native.sha256")
if [ "$current" = "$patched" ]; then
    :
elif [ -n "$original" ] && [ "$current" = "$original" ]; then
    layer=$BASE/ksu-layer
    mkdir -p "$layer"
    mount -t tmpfs -o size=16m,mode=755 leica-camera-ksu "$layer"
    mkdir -p "$layer/hw"
    cp "$PROFILE_DIR/chi-override.so" "$layer/hw/com.qti.chi.override.so"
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
  # Stage P1 JSON on Pandora's private path; other profiles keep the global
  # P1 JSON copy. Keep P1 model and tone overlays unchanged for this test.
  if ! private_harbo_split_profile; then
    cp "$MODDIR/harbo/harbo_sr_config.json" "$config_layer/"
  fi
  cp "$MODDIR"/harbo/harbo_sr_p1_*.minn "$MODDIR"/harbo/harbo_o1_sr_tone.minn "$config_layer/"
  chcon -R u:object_r:vendor_configs_file:s0 "$config_layer"
  mount -t overlay overlay -o "ro,lowerdir=$config_layer:/odm/etc/camera" /odm/etc/camera
fi
setprop ctl.restart vendor.camera-provider || echo "PROVIDER_RESTART_FAILED"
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
  now=$(cut -d. -f1 /proc/uptime)
  setprop sys.leica_camera.heartbeat "$now" || true
  checks=$((checks + 1))
  if [ "$checks" -ge 20 ] && [ ! -d /data/adb/modules_update/leica_camera_nezha28 ]; then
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
              ready_since=$(cut -d. -f1 /proc/uptime)
              setprop sys.leica_camera.heartbeat "$ready_since" || true
              setprop sys.leica_camera.runtime "ready:$target" || true
              echo "ready:$target:0.276" > "$RUNDIR/status"
              echo "READY $(date) provider=$target"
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
