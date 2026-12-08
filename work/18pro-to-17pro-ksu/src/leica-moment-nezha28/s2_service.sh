#!/system/bin/sh
# S2 controller.  Drop-in replacement for service.sh with the load policy fixed:
#   - readiness is verified against the run's own evidence (run_id, PID, script hash)
#     instead of trusting ksu_loader.c's strstr() result alone
#   - retries are bounded, single-controller and backed off
#   - exhausting the budget yields an explicit DEGRADED state and STOPS restarting
#     the provider, instead of exit 1 leaving the phone permanently unpatched
#   - a load is never started while the camera is shooting or saving
#   - recover.sh is the manual entry back out of DEGRADED
#
# Mounts, platform/ABI gating and script order are unchanged from the tested
# service.sh: this candidate changes the load/recovery policy only.
set -eu
MODDIR=${0%/*}
BASE=/data/vendor/camera/leica-moment-nezha28
RUNDIR=/data/adb/leica-camera-runtime
RUNS=$RUNDIR/runs
# The retry budget is capped, not merely defaulted: an outer recovery script that
# exported a large or unparseable LEICA_LOAD_BUDGET must not silently turn the
# bounded retry loop back into an unlimited one.
BUDGET=${LEICA_LOAD_BUDGET:-6}
case "$BUDGET" in ''|*[!0-9]*) BUDGET=6 ;; esac
[ "$BUDGET" -ge 1 ] || BUDGET=1
[ "$BUDGET" -le 6 ] || BUDGET=6
. "$MODDIR/s2_lib.sh"
mkdir -p "$RUNDIR" "$RUNS"
chmod 700 "$RUNDIR"
exec >> "$RUNDIR/service.log" 2>&1
echo "START $(date) pid=$$ budget=$BUDGET"
while [ "$(getprop sys.boot_completed)" != 1 ]; do sleep 2; done
[ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || exit 0
[ "$(getenforce)" = Enforcing ]
cd "$MODDIR"
sha256sum -c runtime.sha256 >/dev/null
if [ "${1:-}" != locked ]; then
  exec /data/adb/ksu/bin/busybox flock -n "$RUNDIR/service.lock" /system/bin/sh "$0" locked
fi
. "$MODDIR/platform.sh"
if ! xiaomi_os_supported; then echo 'unsupported:platform' > "$RUNDIR/status"; exit 0; fi
if ! camera_abi_supported; then
  echo 'unsupported:camera-abi' > "$RUNDIR/status"
  echo '作者：酷安kobbin；相机底层待适配，未修改系统相机'
  exit 0
fi
trap 'setprop ctl.start cameraserver' EXIT
trap 'exit 0' HUP INT TERM

setstatus() { echo "$1" > "$RUNDIR/status"; }
attempts() { n=$(cat "$RUNDIR/attempts" 2>/dev/null || echo 0); case "$n" in ''|*[!0-9]*) echo 0 ;; *) echo "$n" ;; esac; }
bump()     { echo "$(( $(attempts) + 1 ))" > "$RUNDIR/attempts"; }
reset_attempts() { echo 0 > "$RUNDIR/attempts"; rm -f "$RUNDIR/degraded"; }

# Never preempt an in-flight shot: the provider restart would abort a save.
# The timestamp comparison goes through s2_should_defer so a failed `stat`
# (empty value) can never abort the controller under `set -e`.
busy_shooting() {
  if dumpsys activity activities 2>/dev/null | grep -q 'topResumedActivity.*com.android.camera'; then return 0; fi
  newest=$(ls -t /sdcard/DCIM/Camera/*.jpg 2>/dev/null | head -1) || true
  [ -n "$newest" ] || return 1
  mt=$(stat -c %Y "$newest" 2>/dev/null) || true
  s2_should_defer "$(date +%s)" "$mt"
}

# Load one script, capture its own output under this run id, then verify it.
load_one() {
  name=$1
  out="$RUNS/$RUN_ID/$name.jsonl"
  sha=$(sha256sum "$MODDIR/scripts/$name.js" | cut -d' ' -f1)
  echo "$name $sha $target" >> "$RUNS/$RUN_ID/index"
  if ! "$MODDIR/bin/leica-loader" 127.0.0.1:39860 "$target" "$MODDIR/scripts/$name.js" retain > "$out" 2>&1; then
    echo "load $name loader-rc-failed"
    return 1
  fi
  if ! s2_verify_ready "$name" "$out" "$target" "$sha" "$MODDIR/runtime.sha256"; then
    echo "load $name verify-failed"
    return 1
  fi
  return 0
}

# ---- mounts (unchanged from the tested service.sh) ----
am force-stop com.android.camera >/dev/null 2>&1
setprop ctl.stop cameraserver
current=$(sha256sum /odm/lib64/hw/com.qti.chi.override.so | cut -d' ' -f1)
case "$current" in
  c34b98c3e3477912a1d3facf9d8ee670afe897d29e189e3694bfbe40089a3161) :;;
  122b9659047a20272c90141e13b47eb973d66364c332c83e736645b89a767eda)
    layer=$BASE/ksu-layer
    mkdir -p "$layer"
    mount -t tmpfs -o size=16m,mode=755 leica-camera-ksu "$layer"
    mkdir -p "$layer/hw"
    cp "$MODDIR/chi-override.so" "$layer/hw/com.qti.chi.override.so"
    chcon -R u:object_r:vendor_file:s0 "$layer"
    mount -t overlay overlay -o "ro,lowerdir=$layer:/odm/lib64" /odm/lib64
    ;;
  *) echo 'Unknown CHI; refusing to mount'; exit 1;;
esac
if ! awk '$5=="/odm/etc/camera" && /config-delta/ {f=1} END{exit !f}' /proc/self/mountinfo; then
  config_layer=$BASE/config-delta-layer
  mkdir -p "$config_layer"
  mount -t tmpfs -o size=420m,mode=755 leica-camera-config "$config_layer"
  cp -R "$BASE/config-delta/." "$config_layer/"
  cp "$MODDIR/harbo/harbo_sr_config.json" "$config_layer/"
  cp "$MODDIR"/harbo/harbo_sr_p1_*.minn "$MODDIR"/harbo/harbo_o1_sr_tone.minn "$config_layer/"
  chcon -R u:object_r:vendor_configs_file:s0 "$config_layer"
  mount -t overlay overlay -o "ro,lowerdir=$config_layer:/odm/etc/camera" /odm/etc/camera
fi
setprop ctl.restart vendor.camera-provider
sleep 2

last=
while [ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ]; do
  target=$(pidof vendor.qti.camera.provider-service_64 || true)
  if [ -n "$target" ] && [ "$target" != "$last" ]; then
    used=$(attempts)
    if [ "$(s2_policy "$used" "$BUDGET")" = "STOP" ]; then
      # Budget spent: stop restarting the provider, publish an explicit state,
      # and wait for the manual entry instead of spinning.
      if [ ! -f "$RUNDIR/degraded" ]; then
        s2_degraded_reason "$used" "$used" "$(cat "$RUNDIR/last-stage" 2>/dev/null || echo unknown)" > "$RUNDIR/degraded"
        setstatus "DEGRADED:$(cat "$RUNDIR/degraded")"
        echo "DEGRADED $(date) $(cat "$RUNDIR/degraded")"
      fi
      sleep 5
      continue
    fi
    if busy_shooting; then
      echo "defer: camera busy, not preempting (target=$target)"
      sleep 5
      continue
    fi
    RUN_ID=$(date +%Y%m%d-%H%M%S)-$$
    mkdir -p "$RUNS/$RUN_ID"
    echo "$target" > "$RUNDIR/last-target"
    setstatus "loading:$target:run=$RUN_ID"
    am force-stop com.android.camera >/dev/null 2>&1
    setprop ctl.stop cameraserver
    sleep 1
    target=$(pidof vendor.qti.camera.provider-service_64)
    if /system/bin/sh "$MODDIR/session.sh" "$target"; then
      reset_attempts
      last=$target
      setstatus "ready:$target:0.118"
      echo "READY $(date) provider=$target run=$RUN_ID"
    else
      bump
      echo "field" > "$RUNDIR/last-stage"
      setstatus "failed:$target:see-service.log"
      # A failed attempt leaves retained scripts in a dying provider; replace it
      # so the next attempt starts clean -- but only while budget remains.
      if [ "$(s2_policy "$(attempts)" "$BUDGET")" = "LOAD" ]; then
        setprop ctl.restart vendor.camera-provider
        sleep "$(s2_backoff "$(( $(attempts) - 1 ))")"
      fi
    fi
  fi
  sleep 3
done
