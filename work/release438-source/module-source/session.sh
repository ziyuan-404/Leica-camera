#!/system/bin/sh
set -eu
MODDIR=${0%/*}
RUNDIR=/data/adb/leica-camera-runtime
PROFILE_DIR=${2:-$MODDIR}
case "$PROFILE_DIR" in "$MODDIR"|"$MODDIR/profiles/pandora"|"$MODDIR/profiles/pandora-os4020"|"$MODDIR/profiles/pudding"|"$MODDIR/profiles/popsicle"|"$MODDIR/profiles/pudding-os4020"|"$MODDIR/profiles/popsicle-os4020"|"$MODDIR/profiles/popsicle-os40040"|"$MODDIR/profiles/pudding-os4040"|"$MODDIR/profiles/myron-os4040"|"$MODDIR/profiles/myron-os4050"|"$MODDIR/profiles/songyuan-os4040"|"$MODDIR/profiles/pandora-os4050"|"$MODDIR/profiles/pandora-os4060"|"$MODDIR/profiles/pandora-os4080"|"$MODDIR/profiles/popsicle-os4050"|"$MODDIR/profiles/pudding-os4050"|"$MODDIR/profiles/pudding-os4060"|"$MODDIR/profiles/popsicle-os4060"|"$MODDIR/profiles/popsicle-os4080"|"$MODDIR/profiles/myron-os4060") ;; *) exit 1;; esac
SCRIPTDIR=$PROFILE_DIR/scripts
m10r_profile=
case "${PROFILE_DIR##*/}" in
  pudding-os4050|pudding-os4060|popsicle-os4050|popsicle-os4060|popsicle-os4080|myron-os4050|myron-os4060)
    m10r_profile=${PROFILE_DIR##*/};;
esac
m10r_ready_count=0
m10r_bridge_log=
RAW_CFA_SCRIPT=$SCRIPTDIR/raw-cfa.js
[ -f "$RAW_CFA_SCRIPT" ] || RAW_CFA_SCRIPT=$MODDIR/scripts/raw-cfa.js
agent=; agent_original_label=; first=; second=; target_start=; heartbeat_job=
stage=starting
cleanup() {
  if [ -n "$m10r_bridge_log" ]; then
    rm -f "$m10r_bridge_log" || true
    m10r_bridge_log=
  fi
  if [ -n "$heartbeat_job" ]; then
    kill "$heartbeat_job" 2>/dev/null || true
    wait "$heartbeat_job" 2>/dev/null || true
    heartbeat_job=
  fi
  [ -z "$agent" ] || [ -z "$agent_original_label" ] || chcon "$agent_original_label" "$agent" || true
  for pid in "$second" "$first"; do
    [ -n "$pid" ] || continue
    if [ "$(readlink /proc/"$pid"/exe 2>/dev/null)" = "$MODDIR/bin/frida-server" ]; then
      kill -TERM "$pid" || true
      for pause in $(seq 1 30); do
        [ "$(readlink /proc/"$pid"/exe 2>/dev/null)" = "$MODDIR/bin/frida-server" ] || break
        sleep 0.1
      done
      [ "$(readlink /proc/"$pid"/exe 2>/dev/null)" != "$MODDIR/bin/frida-server" ] || kill -KILL "$pid" || true
    fi
  done
  # A failed attach may leave the provider stopped after its owned tracer exits.
  if [ -n "${target:-}" ] && [ -n "$target_start" ] && [ -f "/proc/$target/stat" ]; then
    current_start=$(awk '{print $22}' "/proc/$target/stat")
    tracer=$(awk '/^TracerPid:/ {print $2}' "/proc/$target/status")
    if [ "$current_start" = "$target_start" ] && [ "$tracer" = 0 ]; then
      kill -CONT "$target" 2>/dev/null || true
    fi
  fi
  agent=; first=; second=
}
finish() {
  result=$?
  # Reporting must never interrupt owned-process cleanup.
  set +e
  if [ "$result" != 0 ]; then
    echo "SESSION_FAILED stage=$stage result=$result target=${target:-unknown}"
    echo "failed:${target:-unknown}:$stage:$result" > "$RUNDIR/status"
    # Preserve the failing provider before the service restarts it.
    {
      echo "FAILURE_TIME $(date) stage=$stage result=$result target=${target:-unknown} boot_id=$(cat /proc/sys/kernel/random/boot_id)"
      for key in sys.boot_completed sys.user.0.ce_available sys.leica_camera.guard; do echo "$key=$(getprop "$key")"; done
      echo "camera=$(pidof com.android.camera || true) cameraserver=$(pidof cameraserver || true) provider=$(pidof vendor.qti.camera.provider-service_64 || true)"
      if [ -n "${target:-}" ] && [ -d "/proc/$target" ]; then
        cat "/proc/$target/status" "/proc/$target/wchan" || true
        echo 'ATTACH_MAPS'
        awk '/frida|libc\.so|linker64|libc\+\+|camera.provider/ {print}' "/proc/$target/maps" || true
        echo "MOUNT_NAMESPACE target=$(readlink /proc/$target/ns/mnt) server=$(readlink /proc/${first:-0}/ns/mnt)"
        count=0
        for thread in /proc/"$target"/task/*; do
          [ "$count" -lt 64 ] || break
          count=$((count + 1))
          echo "THREAD ${thread##*/}"
          cat "$thread/comm" "$thread/wchan" || true
        done
        logcat -b all -d -v threadtime --pid="$target" -t 200 '*:W' || true
      fi
      echo 'KERNEL_CAMERA_ERRORS'
      dmesg | awk '/camera-provider|frida|avc:.*hal_camera|avc:.*ksu|avc:.*apd/ {print}' | tail -n 160
    } > "$RUNDIR/failure-last.txt" 2>&1
  fi
  cleanup
  exit "$result"
}
trap finish EXIT
trap 'exit 1' HUP INT TERM
camera_dump() {
  # One authoritative read of camera service state. Consume the entire Binder
  # dump: closing its shared FD early sends SIGPIPE to the HAL mid-write.
  /system/bin/dumpsys media.camera </dev/null 2>/dev/null | awk '
    /^Number of normal camera devices: [1-9][0-9]*$/ {normal=1}
    /^    Device [0-9]+ maps to "0"$/ {back=1}
    /^Active Camera Clients:/ {active=1; next}
    active && /^Allowed user IDs:/ {active=0}
    active {clients=clients $0}
    END {
      gsub(/[[:space:]]/, "", clients)
      printf "enumerated=%d clients=%s\n", (normal && back), (clients == "" ? "unknown" : clients)
    }'
}
camera_op_running() {
  # Cheap signal: CameraService holds the CAMERA app op while a client is open.
  cmd appops get --user 0 com.android.camera CAMERA </dev/null 2>/dev/null | grep -q '(running)'
}
stop_camera() {
  # Verify teardown instead of assuming a successful am reply closed preview.
  # Binder cannot transfer adb_data_file log descriptors to system_server.
  if am force-stop --user 0 com.android.camera </dev/null >/dev/null 2>&1; then :; else
    command_result=$?
    echo "CAMERA_STOP_COMMAND_FAILED result=$command_result"
    return "$command_result"
  fi
  # Poll the cheap app-op state, then confirm with one full camera service dump.
  # HyperOS may keep/restart an idle app PID after force-stop; the provider
  # callback installation requires released clients, not a nonexistent PID.
  quiet=0; state=
  for pause in $(seq 1 150); do
    camera_pid=$(pidof com.android.camera || true)
    if camera_op_running; then
      quiet=0
    else
      quiet=$((quiet + 1))
    fi
    if [ "$quiet" -ge 3 ]; then
      state=$(camera_dump)
      case "$state" in
        *' clients=[]') echo "CAMERA_PREVIEW_STOPPED idle_pid=${camera_pid:-none} polls=$pause"; return 0;;
      esac
      quiet=0
      # A first-use activity or HyperOS FastRestart can reopen this package
      # after the initial stop. Retry only our client, never another camera app.
      case "$state" in
        *'ClientPackageName:com.android.camera,'*)
          am force-stop --user 0 com.android.camera </dev/null >/dev/null 2>&1 || return 1;;
      esac
    fi
    sleep 0.2
  done
  echo "CAMERA_PREVIEW_STOP_FAILED pid=$camera_pid state=$state"
  return 1
}
wait_camera_service() {
  # CameraApp caches an empty list if HyperOS FastRestart beats HAL registration.
  # Wait cheaply for the service, confirm enumeration with one full dump, then
  # make sure cameraserver did not restart underneath that dump.
  for pause in $(seq 1 150); do
    server=$(pidof cameraserver || true)
    if [ -n "$server" ] && service check media.camera 2>/dev/null | grep -q ': found'; then
      case "$(camera_dump)" in
        enumerated=1*)
          sleep 0.3
          if [ "$(pidof cameraserver || true)" = "$server" ]; then
            echo "CAMERA_SERVICE_ENUMERATED polls=$pause"
            return 0
          fi;;
      esac
    fi
    sleep 0.2
  done
  echo CAMERA_SERVICE_ENUMERATION_TIMEOUT
  return 1
}
camera_health_check() {
  # Final whole-runtime gate before the service reports ready.
  [ "$(pidof vendor.qti.camera.provider-service_64 || true)" = "$target" ] || { echo 'HEALTH_PROVIDER_CHANGED'; return 1; }
  [ -n "$(pidof cameraserver || true)" ] || { echo 'HEALTH_CAMERASERVER_MISSING'; return 1; }
  case "$(camera_dump)" in
    enumerated=1*) ;;
    *) echo 'HEALTH_CAMERA_NOT_ENUMERATED'; return 1;;
  esac
  [ "$(getenforce)" = Enforcing ] || { echo 'HEALTH_SELINUX_NOT_ENFORCING'; return 1; }
  [ "$(sha256sum /sys/fs/selinux/policy | cut -d' ' -f1)" = "$oldpolicy" ] || { echo 'HEALTH_POLICY_CHANGED'; return 1; }
  echo 'CAMERA_HEALTH_OK'
}
recover_rear_face_service() {
  case "$1" in ''|*[!0-9]*) return 0;; esac
  [ "$(getprop ro.vendor.miface.is_support_back_auth)" = true ] || return 0
  local face_service
  for face_service in odm.miface vendor.miface; do
    [ "$(getprop "init.svc.$face_service")" = running ] || continue
    [ "$(getprop "init.svc_debug_pid.$face_service")" = "$1" ] || continue
    if setprop ctl.restart "$face_service"; then
      echo "REAR_FACE_RESTART_REQUESTED service=$face_service old_pid=$1 provider=$target"
    else
      echo "REAR_FACE_RESTART_FAILED service=$face_service old_pid=$1 provider=$target"
    fi
    return 0
  done
}
load_one() {
  "$MODDIR/bin/leica-loader" 127.0.0.1:39860 "$target" "$SCRIPTDIR/$1.js" retain
}
load_m10r_bridge() {
  if [ -z "$m10r_profile" ]; then
    load_one "$1"
    return
  fi
  m10r_bridge_log=$(mktemp "$RUNDIR/m10r-bridge.XXXXXX")
  m10r_bridge_result=0
  load_one "$1" > "$m10r_bridge_log" || m10r_bridge_result=$?
  cat "$m10r_bridge_log"
  if [ "$m10r_bridge_result" = 0 ] && grep -Fqx \
      "{\"type\":\"send\",\"payload\":{\"event\":\"m10r-$2-bridge-ready\",\"pid\":$target}}" "$m10r_bridge_log"; then
    m10r_ready_count=$((m10r_ready_count + 1))
  fi
  rm -f "$m10r_bridge_log"
  m10r_bridge_log=
  return "$m10r_bridge_result"
}
restore_session() {
  target=$1
  [ -z "$m10r_profile" ] || setprop sys.leica_camera.m10r_ready '' || true
  target_start=$(awk '{print $22}' "/proc/$target/stat")
  # Avoid attaching during startup, shutdown or an unrelated ptrace session.
  stable=0
  for pause in $(seq 1 20); do
    [ "$(pidof vendor.qti.camera.provider-service_64 || true)" = "$target" ] || return 1
    state=$(awk '/^State:/ {print $2}' "/proc/$target/status")
    tracer=$(awk '/^TracerPid:/ {print $2}' "/proc/$target/status")
    case "$state:$tracer" in S:0|R:0) stable=$((stable + 1));; *) stable=0;; esac
    [ "$stable" -ge 2 ] && break
    sleep 0.5
  done
  [ "$stable" -ge 2 ] || { echo 'PROVIDER_NOT_ATTACHABLE'; return 1; }
  (
    trap 'exit 0' HUP INT TERM
    while :; do
      setprop sys.leica_camera.heartbeat "$(cut -d. -f1 /proc/uptime)" || true
      sleep 3
    done
  ) & heartbeat_job=$!
  # Attach by PID only; never preload zygote or leave inherited launch hooks.
  oldpolicy=$(sha256sum /sys/fs/selinux/policy | cut -d' ' -f1)
  LD_PRELOAD="$MODDIR/bin/leica-socket-label.so" "$MODDIR/bin/frida-server" --disable-preload --listen=127.0.0.1:39860 > "$RUNDIR/server1.log" 2>&1 & first=$!
  LD_PRELOAD="$MODDIR/bin/leica-socket-label.so" "$MODDIR/bin/frida-server" --disable-preload --listen=127.0.0.1:39861 > "$RUNDIR/server2.log" 2>&1 & second=$!
  for pause in $(seq 1 30); do
    grep -q '^CAMERA_SOCKET_CONTEXT_READY' "$RUNDIR/server1.log" 2>/dev/null &&
      grep -q '^CAMERA_SOCKET_CONTEXT_READY' "$RUNDIR/server2.log" 2>/dev/null && break
    sleep 0.1
  done
  for log in "$RUNDIR/server1.log" "$RUNDIR/server2.log"; do
    grep -q '^CAMERA_SOCKET_CONTEXT_READY peer=u:r:hal_camera_default:s0 policyUnchanged=1$' "$log" || { echo 'CAMERA_SOCKET_CONTEXT_UNAVAILABLE'; return 1; }
  done
  stage=prime
  "$MODDIR/bin/leica-loader" 127.0.0.1:39860 "$second" "$MODDIR/scripts/prime.js" temporary
  stage=agent-check
  fd=$(ls -l /proc/"$first"/fd | awk '/\/memfd:frida-agent-64.so \(deleted\)/ {print $(NF-3)}')
  case "$fd" in ''|*[!0-9]*) echo 'Invalid agent fd'; return 1;; esac
  agent=/proc/$first/fd/$fd
  agent_size=$(stat -Lc %s "$agent")
  agent_label=$(stat -Lc %C "$agent")
  echo "AGENT_CHECK fd=$fd size=$agent_size label=$agent_label expectedSize=24950448 expectedLabel=tmpfs-or-frida_memfd"
  [ "$agent_size" = 24950448 ]
  case "$agent_label" in u:object_r:tmpfs:s0|u:object_r:frida_memfd:s0) agent_original_label=$agent_label;; *) return 1;; esac
  sed "s/AGENT_FD/$fd/g" "$MODDIR/scripts/readonly.js" > "$RUNDIR/readonly.js"
  stage=readonly
  "$MODDIR/bin/leica-loader" 127.0.0.1:39861 "$first" "$RUNDIR/readonly.js" temporary
  flags=$(awk '/flags:/ {print $2}' /proc/"$first"/fdinfo/"$fd")
  echo "AGENT_READONLY flags=$flags"
  [ $((0$flags & 3)) = 0 ]
  chcon u:object_r:vendor_file:s0 "$agent"
  [ "$(pidof vendor.qti.camera.provider-service_64)" = "$target" ]
  stage=native
  load_m10r_bridge native native
  # The running daemon can retain an empty camera list across cameraserver restarts.
  rear_face_pid=$(pidof mifaced || true)
  setprop ctl.start cameraserver
  stage=camera-service-ready
  echo "loading:$target:camera-service" > "$RUNDIR/status"
  wait_camera_service
  recover_rear_face_service "$rear_face_pid"
  # Discard only our stale background process after the list is available.
  am force-stop --user 0 com.android.camera </dev/null >/dev/null 2>&1
  stage=camera-warmup
  am start -W --user 0 --display 0 -a android.media.action.STILL_IMAGE_CAMERA --ez leica_runtime_warmup true </dev/null >/dev/null 2>&1
  sleep 1.5
  stage=awb-loader
  load_one awb-loader
  echo "waiting-camera:$target:open-camera-and-complete-first-guide" > "$RUNDIR/status"
  stage=awb-ready
  # The read-only gate stays resident; preview teardown belongs to this shell.
  "$MODDIR/bin/leica-loader" 127.0.0.1:39860 "$target" "$MODDIR/scripts/awb-ready.js" retain
  # CHI is now initialized. Install source callbacks after preview teardown.
  stage=preview-stop-before-awb
  stop_camera
  sleep 1.5
  stage=aec-loader
  load_one aec-loader
  stage=preview-stop-before-aec
  stop_camera
  # Allow camera teardown and its module callbacks to finish before AEC hooks.
  sleep 1.5
  stage=field
  load_one field
  stage=awb-live
  echo "loading:$target:awb-native-install" > "$RUNDIR/status"
  load_m10r_bridge awb-live awb
  echo "loading:$target" > "$RUNDIR/status"
  if [ "$PROFILE_DIR" = "$MODDIR/profiles/pandora" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/pandora-os4020" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/popsicle" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/pudding-os4020" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/popsicle-os4020" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/popsicle-os40040" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/pudding-os4040" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/myron-os4040" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/myron-os4050" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/songyuan-os4040" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/pandora-os4050" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/pandora-os4060" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/pandora-os4080" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/popsicle-os4050" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/pudding-os4050" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/pudding-os4060" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/popsicle-os4060" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/popsicle-os4080" ] || [ "$PROFILE_DIR" = "$MODDIR/profiles/myron-os4060" ]; then
    stage=raw-cfa
    "$MODDIR/bin/leica-loader" 127.0.0.1:39860 "$target" "$RAW_CFA_SCRIPT" retain
  fi
  # Diagnostic failure must not break an otherwise usable camera session.
  "$MODDIR/bin/leica-loader" 127.0.0.1:39860 "$target" "$MODDIR/scripts/color-diagnostics.js" retain || echo COLOR_DIAGNOSTICS_UNAVAILABLE
  stage=tele-awb
  load_one tele-awb
  stage=health
  camera_health_check
  cleanup
  if [ -n "$m10r_profile" ] && [ "$m10r_ready_count" -eq 2 ]; then
    setprop sys.leica_camera.m10r_ready "$m10r_profile:$target" || true
  fi
}
restore_session "$1"
