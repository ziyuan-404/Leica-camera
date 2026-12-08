#!/system/bin/sh
# 作者：酷安kobbin。相机限定诊断，熄屏后自动导出；不上传、不读取照片。
set -eu
MODDIR=${0%/*}
. "$MODDIR/root-runtime.sh"
RUNDIR=/data/adb/leica-camera-runtime
mkdir -p "$RUNDIR"
umask 077
# Called under the existing diagnostics export lock; replace stale files each time.
export_abi_report() {
 {
  echo 'schema=leica-abi-diagnostic/v1'
  echo 'source=device-export; collection does not imply ABI success'
  date -u '+collectedUTC=%Y-%m-%dT%H:%M:%SZ'
  sed -n '/^version=/p;/^versionCode=/p' "$MODDIR/module.prop"
  for key in ro.product.device ro.build.version.incremental sys.leica_camera.guard sys.leica_camera.runtime; do
   echo "$key=$(getprop "$key")"
  done
  if [ -f "$RUNDIR/status" ]; then cat "$RUNDIR/status"; else echo 'moduleStatus=missing'; fi
 } > "$folder/abi-context.txt" 2>&1
 if logcat -b all -d -v threadtime -t 800 -s LeicaABI:V LeicaScopeAudit:I LeicaToneRoute:I '*:S' > "$folder/abi-events.log" 2> "$folder/abi-logcat-error.txt"; then
  if [ ! -s "$folder/abi-events.log" ]; then echo 'No retained ABI tag events; not evidence of successful initialization.' > "$folder/abi-events.log"; fi
 else
  echo 'ABI logcat collection failed; see abi-logcat-error.txt.' > "$folder/abi-events.log"
 fi
}

# Camera-only recent logcat: retain the crashed provider after automatic recovery.
export_camera_process_logs() {
 boot=$(cat /proc/sys/kernel/random/boot_id)
 current=$provider
 case "$current" in ''|*[!0-9]*) current=;; esac
 last_boot= last_pid= previous_pid=
 if [ -f "$RUNDIR/diagnostics-provider-state" ]; then
  read -r last_boot last_pid previous_pid < "$RUNDIR/diagnostics-provider-state" || true
 fi
 if [ "$last_boot" != "$boot" ]; then last_pid=; previous_pid=; fi
 case "$last_pid" in ''|*[!0-9]*) last_pid=;; esac
 case "$previous_pid" in ''|*[!0-9]*) previous_pid=;; esac
 if [ -n "$current" ] && [ "$current" != "$last_pid" ]; then
  previous_pid=$last_pid
  last_pid=$current
 fi
 printf '%s %s %s\n' "$boot" "${last_pid:-none}" "${previous_pid:-none}" > "$RUNDIR/diagnostics-provider-state"
 {
  echo "snapshot=$(date) boot=$boot current=${current:-none} last=${last_pid:-none} previous=${previous_pid:-none}"
  echo 'Camera process logs only; 2MiB per file; unavailable/rotated logd history cannot be recovered.'
 } > "$folder/camera-process-log-status.txt"
 if [ -n "$last_pid" ]; then
  logcat -b all -d -v threadtime --pid="$last_pid" 2> "$folder/provider-current-error.txt" | tail -c 2097152 > "$folder/provider-current.log" || true
 else
  : > "$folder/provider-current.log"
 fi
 retained=
 if [ -f "$folder/provider-previous.pid" ]; then
  read -r retained < "$folder/provider-previous.pid" || true
 fi
 if [ "$retained" != "$boot:$previous_pid" ]; then
  : > "$folder/provider-previous.log"
  : > "$folder/provider-previous-error.txt"
  if [ -n "$previous_pid" ]; then
   logcat -b all -d -v threadtime --pid="$previous_pid" 2> "$folder/provider-previous-error.txt" | tail -c 2097152 > "$folder/provider-previous.log" || true
  fi
  printf '%s\n' "$boot:$previous_pid" > "$folder/provider-previous.pid"
 fi
 app_pid=$(pidof com.android.camera 2>/dev/null || true)
 case "$app_pid" in ''|*[!0-9]*) : > "$folder/camera-app-recent.log";; *)
  logcat -b all -d -v threadtime --pid="$app_pid" 2> "$folder/camera-app-recent-error.txt" | tail -c 2097152 > "$folder/camera-app-recent.log" || true;;
 esac
}

export_report() {
 folder=$RUNDIR/diagnostic-report
 mkdir -p "$folder"
 # Only this exporter's copies; missing sources must not leave old evidence.
 rm -f "$folder/module.prop" "$folder/compatibility.log" "$folder/status" "$folder/service-recent.log" "$folder/load-results.log" "$folder/provider-maps.txt" "$folder/failure-last.txt" "$folder"/camera-events.log*
 [ ! -f "$RUNDIR/failure-last.txt" ] || cp "$RUNDIR/failure-last.txt" "$folder/"
 for path in "$MODDIR/editor-state.log" "$MODDIR/editor-install.log" "$RUNDIR/gallery-status"; do
  rm -f "$folder/${path##*/}"
  [ ! -f "$path" ] || cp "$path" "$folder/${path##*/}"
 done
 # Export only the known boolean capability entries, never the whole Gallery
 # preferences (which may contain account, URI or photo information).
 {
  echo 'GALLERY_DIAGNOSTICS_SCHEMA=2'
  echo "SNAPSHOT_TIME $(date) boot_id=$(cat /proc/sys/kernel/random/boot_id) uptime=$(cut -d' ' -f1 /proc/uptime)"
  echo 'Scope fields in editor-state.log are startup observations; hook events below are runtime evidence'
  for pkg in com.miui.gallery com.miui.mediaeditor; do
   echo "PROCESS:$pkg pid=$(pidof "$pkg" 2>/dev/null || true)"
  done
  cache=/data/user/0/com.miui.gallery/shared_prefs/media_editor_capabilities.xml
  if [ -f "$cache" ]; then
   echo "GALLERY_CAPABILITIES_CACHE=present bytes_mtime=$(stat -c '%s %Y' "$cache" 2>/dev/null || echo unavailable)"
   for key in is_legend_available is_xm_legend_available; do
    capability=$(sed -nE "s/.*<boolean name=\"$key\" value=\"(true|false)\".*/$key=\1/p" "$cache")
    [ -n "$capability" ] || capability="$key=missing_or_invalid"
    printf '%s\n' "$capability"
   done
  else
   echo 'GALLERY_CAPABILITIES_CACHE=absent'
  fi
  # logcat -f buffers small writes (16 KiB observed). Persist a bounded,
  # deduplicated tag snapshot every export instead of waiting for that flush.
  {
   [ ! -f "$RUNDIR/gallery-entry-events.log" ] || cat "$RUNDIR/gallery-entry-events.log"
   for path in "$RUNDIR/camera-events.log.2" "$RUNDIR/camera-events.log.1" "$RUNDIR/camera-events.log"; do
    [ ! -f "$path" ] || sed -n '/LeicaGalleryEntry/p;/GALLERY_ENTRY_REJECTED/p' "$path"
   done
   # Do not use -t: logd's global tail can omit low-volume entry events.
   logcat -b main -d -v threadtime -s LeicaGalleryEntry:I '*:S' 2>/dev/null || true
  } | grep -E 'LeicaGalleryEntry.*(editor_load_seen|identity_rejected|provider_hook_|method_is_|legend_activity_resume|rate_limit)|GALLERY_ENTRY_REJECTED editor identity' | awk '!seen[$0]++' | tail -n 160 > "$RUNDIR/gallery-entry-events.tmp"
  mv -f "$RUNDIR/gallery-entry-events.tmp" "$RUNDIR/gallery-entry-events.log"
  cat "$RUNDIR/gallery-entry-events.log"
 } > "$folder/gallery-entry-diagnostics.txt"
 {
  echo 'Only latest inserted camera rows within 30 minutes; tokens are SHA256(filename)[0:12], no paths or pixels'
  for adapter in "$MODDIR"/Leica-camera-*.apk; do
   [ -f "$adapter" ] || continue
   CLASSPATH="$adapter" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P --gallery "$MODDIR" || echo 'GALLERY_METADATA_HELPER_FAILED'
   break
  done
 } > "$folder/gallery-photo-classification.txt"
 for name in camera-preload.log camera-install-pending.log; do
  rm -f "$folder/$name"
  [ ! -f "$MODDIR/$name" ] || cp "$MODDIR/$name" "$folder/$name"
 done
 {
  echo "ROOT_RUNTIME framework=$ROOT_FRAMEWORK busybox=$ROOT_BUSYBOX"
  for path in "$MODDIR"/*.sh "$MODDIR"/Leica-camera-*.apk; do
   [ ! -f "$path" ] || sha256sum "$path"
  done
  (cd "$MODDIR" && awk '$2 ~ /\.sh$/ || $2 ~ /^Leica-camera-/ {print}' runtime.sha256 | sha256sum -c - 2>&1 | sed -n '/FAILED/p') || true
 } > "$folder/runtime-integrity.txt"
 for path in "$MODDIR/module.prop" "$MODDIR/compatibility.log" "$RUNDIR/status"; do
  [ ! -f "$path" ] || cp "$path" "$folder/${path##*/}"
 done
 if [ -f "$RUNDIR/service.log" ]; then
  tail -c 524288 "$RUNDIR/service.log" > "$folder/service-recent.log"
  grep -E 'START|READY|LOADER_|__leica_failed__|SESSION_FAILED|AGENT_CHECK|AGENT_READONLY|CAMERA_SOCKET_CONTEXT|Error|failed|Timeout|Alarm clock|unsupported' "$folder/service-recent.log" | tail -n 800 > "$folder/load-results.log" || true
 fi
 for path in "$RUNDIR"/camera-events.log*; do
  [ ! -f "$path" ] || cp "$path" "$folder/${path##*/}"
 done
 # Compact metadata-only color report; older rotation first, current last.
 { echo '偏色诊断：新拍M9/M3的1倍、2倍、5倍，再复现一次增强；复现后在模块页点击“操作”刷新诊断包，再发送诊断包及增强前后原图。'
   echo '高倍率失效：分别拍M3的10倍、19.9倍、20倍，并发送最终原图。unsupported:camera-abi表示底层尚未适配，本包不会注入算法。'
   echo '字段为空表示原请求未提供；无M3 RAW记录不等于没有拍摄。'
   for path in "$folder/camera-events.log.2" "$folder/camera-events.log.1" "$folder/camera-events.log"; do
     [ ! -f "$path" ] || sed -n '/COLOR_/p;/raw-cfa-/p' "$path"
   done | tail -n 500
 } > "$folder/color-diagnostics.txt"
 for name in server1.log server2.log; do
  rm -f "$folder/$name"
  [ ! -f "$RUNDIR/$name" ] || tail -c 65536 "$RUNDIR/$name" > "$folder/$name"
 done
 {
  echo "REPORT_TIME $(date)"
  uname -a
  cat /proc/sys/kernel/random/boot_id /proc/uptime
  for key in ro.product.device ro.product.model ro.soc.model ro.mi.os.version.name ro.build.version.incremental sys.boot_completed sys.user.0.ce_available sys.leica_camera.guard sys.leica_camera.runtime sys.leica_camera.heartbeat; do echo "$key=$(getprop "$key")"; done
  getenforce
  id
  ls -Zd /data/vendor/lcaec /data/vendor/lcpref /data/vendor/lcawb /data/vendor/lc "$MODDIR" 2>/dev/null || true
  ps -AZ | sed -n '/vendor.qti.camera.provider-service_64/p;/frida-server/p' || true
  ps -A -o PID,PPID,ARGS | sed -n '/leica_camera_nezha28\/service.sh/p;/leica_camera_nezha28\/session.sh/p;/vendor.qti.camera.provider-service_64/p' || true
  for pkg in com.android.camera com.kobbin.leicaflavor com.miui.gallery com.miui.mediaeditor com.sukisu.ultra me.weishu.kernelsu com.rifsxd.ksunext com.bmax.apatch; do
   echo "PACKAGE:$pkg"
   pm path "$pkg" </dev/null 2>/dev/null | cat || true
   dumpsys package "$pkg" </dev/null 2>/dev/null | sed -n '/versionCode=/p;/versionName=/p'
  done
 } > "$folder/device-and-app.txt"
 dmesg | awk '/camera-provider|frida|avc:.*hal_camera|avc:.*ksu|avc:.*apd/ {print}' | tail -n 160 > "$folder/kernel-camera-errors.log" 2>/dev/null || true
 provider=$(pidof vendor.qti.camera.provider-service_64 || true)
 {
  echo "THREAD_SNAPSHOT $(date) boot_id=$(cat /proc/sys/kernel/random/boot_id) provider=$provider"
  case "$provider" in ''|*[!0-9]*) ;; *)
   count=0
   for thread in /proc/"$provider"/task/*; do
    [ "$count" -lt 64 ] || break
    count=$((count + 1))
    echo "THREAD ${thread##*/}"
    cat "$thread/comm" "$thread/wchan" 2>/dev/null || true
    echo
   done;;
  esac
 } > "$folder/provider-threads.txt"
 case "$provider" in ''|*[!0-9]*) echo 'provider未运行' > "$folder/provider-maps.txt";; *) cat /proc/$provider/maps > "$folder/provider-maps.txt" 2>/dev/null || true;; esac
 # Keep native and Java crash blocks for exact camera-owned processes only.
 logcat -b crash -d -v threadtime 2> "$folder/crash-logcat-error.txt" | awk '
 function emit() {if (camera) printf "%s", block; block=""; camera=0; hascmd=0}
 /\*\*\* \*\*\* \*\*\*|AndroidRuntime: FATAL EXCEPTION:/ {emit()}
 /Cmdline: / {if (hascmd) emit(); hascmd=1; camera=($0 ~ /Cmdline: ((\/(odm|vendor)\/bin\/hw\/)?vendor\.qti\.camera\.provider-service_64|com\.android\.camera|(\/system\/bin\/)?cameraserver)([[:space:]]|$)/)}
 /AndroidRuntime: Process: / {camera=($0 ~ /AndroidRuntime: Process: com\.android\.camera, PID: [0-9]+([[:space:]]|$)/)}
 {block=block $0 "\n"}
 END {emit()}' | tail -c 524288 > "$folder/crash-recent.log" || true
 # Keep two text tombstones per camera component; provider cannot crowd out app.
 mkdir -p "$folder/camera-tombstones"
 rm -f "$folder"/camera-tombstones/tombstone_*
 count=0; provider_count=0; app_count=0; server_count=0
 for path in $(ls -1t /data/tombstones/tombstone_* 2>/dev/null); do
  case "$path" in *.pb) continue;; esac
  [ -f "$path" ] || continue
  component=$(head -c 16384 "$path" | awk '
   /^Cmdline: / {
    if ($0 ~ /^Cmdline: (\/(odm|vendor)\/bin\/hw\/)?vendor\.qti\.camera\.provider-service_64([[:space:]]|$)/) print "provider";
    else if ($0 ~ /^Cmdline: com\.android\.camera([[:space:]]|$)/) print "app";
    else if ($0 ~ /^Cmdline: (\/system\/bin\/)?cameraserver([[:space:]]|$)/) print "server";
    exit
   }
   />>> / {
    if ($0 ~ />>> (\/(odm|vendor)\/bin\/hw\/)?vendor\.qti\.camera\.provider-service_64 <<</) print "provider";
    else if ($0 ~ />>> com\.android\.camera <<</) print "app";
    else if ($0 ~ />>> (\/system\/bin\/)?cameraserver <<</) print "server";
    exit
   }')
  case "$component" in
   provider) [ "$provider_count" -lt 2 ] || continue; provider_count=$((provider_count + 1));;
   app) [ "$app_count" -lt 2 ] || continue; app_count=$((app_count + 1));;
   server) [ "$server_count" -lt 2 ] || continue; server_count=$((server_count + 1));;
   *) continue;;
  esac
  head -c 524288 "$path" > "$folder/camera-tombstones/${path##*/}"
  count=$((count + 1))
  [ "$count" -lt 6 ] || break
 done
 echo "cameraTextTombstones=$count; provider=$provider_count; app=$app_count; server=$server_count; maximumPerComponent=2; bytesPerFile=524288; mayIncludeEarlierBoots=true" > "$folder/camera-tombstones/status.txt"
 # logcat -f can retain short sessions in its userspace buffer until much later.
 logcat -b all -d -v threadtime -s LeicaFlavor:I LeicaToneRoute:I LeicaGammaAudit:I LeicaNativeEvents:I LeicaColorDiag:I LeicaGalleryEntry:I '*:S' 2> "$folder/camera-events-snapshot-error.txt" | tail -c 1048576 > "$folder/camera-events-snapshot.log" || true
 export_camera_process_logs
 export_abi_report
 target=/sdcard/Download/Leica-camera-diagnostics-latest.tar.gz
 mkdir -p /sdcard/Download
 tar -czf "$RUNDIR/diagnostic-export.tmp" -C "$RUNDIR" diagnostic-report
 cp "$RUNDIR/diagnostic-export.tmp" "$target.tmp"
 chmod 644 "$target.tmp"
 mv -f "$target.tmp" "$target"
 mv -f "$RUNDIR/diagnostic-export.tmp" "$RUNDIR/diagnostic-export.tar.gz"
}
screen_is_off() {
 [ "$("$ROOT_BUSYBOX" timeout 2 /system/bin/cmd deviceidle get screen 2>/dev/null)" = false ]
}

if [ "${1:-}" = idle-snapshot ]; then
 # Recheck after taking the lock in case the screen woke between checks.
 if screen_is_off; then export_report; else exit 1; fi
 exit 0
fi
if [ "${1:-}" = snapshot ]; then export_report; echo '已导出：/sdcard/Download/Leica-camera-diagnostics-latest.tar.gz'; exit 0; fi
if [ "${1:-}" = export ]; then exec "$ROOT_BUSYBOX" flock "$RUNDIR/diagnostics-export.lock" /system/bin/sh "$0" snapshot; fi
if [ "${1:-}" != locked ]; then
 exec "$ROOT_BUSYBOX" flock -n "$RUNDIR/diagnostics.lock" /system/bin/sh "$0" locked
fi
logcat -b all -v threadtime -f "$RUNDIR/camera-events.log" -r 1024 -n 2 -s LeicaFlavor:I LeicaToneRoute:I LeicaGammaAudit:I LeicaNativeEvents:I LeicaColorDiag:I LeicaGalleryEntry:I '*:S' &
logger=$!
trap 'kill "$logger" 2>/dev/null || true' EXIT
trap 'exit 0' HUP INT TERM
archive=$RUNDIR/diagnostic-export.tar.gz
pending=1
idle=0
while [ -d "$MODDIR" ] && [ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ]; do
 if ! kill -0 "$logger" 2>/dev/null; then
  logcat -b all -v threadtime -f "$RUNDIR/camera-events.log" -r 1024 -n 2 -s LeicaFlavor:I LeicaToneRoute:I LeicaGammaAudit:I LeicaNativeEvents:I LeicaColorDiag:I LeicaGalleryEntry:I '*:S' &
  logger=$!
 fi
 if screen_is_off; then
  if [ "$idle" = 1 ] && { [ "$pending" = 1 ] || [ "$RUNDIR/status" -nt "$archive" ] ||
      [ "$RUNDIR/service.log" -nt "$archive" ] || [ "$RUNDIR/camera-events.log" -nt "$archive" ]; }; then
   if nice -n 10 ionice -t -c 3 "$ROOT_BUSYBOX" flock -n "$RUNDIR/diagnostics-export.lock" \
       /system/bin/sh "$0" idle-snapshot >/dev/null; then pending=0; fi
  fi
  idle=1
 else
  idle=0
  pending=1
 fi
 sleep 20
done
