#!/system/bin/sh
# Preserve the original signed APK; only its preloaded view is replaced at boot.
CAMERA_SHA=0a107a3467f42428958b90b90dba792961b03e760d883c6b1ce28b7c6a527dc2

camera_owned_jobs() {
  owned_processes=$(/system/bin/ps -A -o PID,ARGS) || return 1
  printf '%s\n' "$owned_processes" | awk '
    $2=="sh" && ($3=="/data/adb/modules/leica_camera_nezha28/service.sh" || $3=="/data/adb/modules/leica_camera_nezha28/session.sh") {print $1}
    $2=="busybox" && $3=="sh" && ($4=="/data/adb/modules/leica_camera_nezha28/service.sh" || $4=="/data/adb/modules/leica_camera_nezha28/session.sh") {print $1}'
}
camera_quiesce_previous() {
  jobs=$(camera_owned_jobs) || return 1
  for job in $jobs; do
    case "$(tr '\000' ' ' < /proc/$job/cmdline 2>/dev/null)" in
      *' /data/adb/modules/leica_camera_nezha28/service.sh '*|*' /data/adb/modules/leica_camera_nezha28/session.sh '*) kill -TERM "$job" 2>/dev/null || true;;
    esac
  done
  for pause in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
    jobs=$(camera_owned_jobs) || return 1
    [ -n "$jobs" ] || break
    sleep 1
  done
  [ -z "$jobs" ] || { echo 'UPGRADE_OLD_SESSION_STILL_ACTIVE'; return 1; }
  for package in com.android.camera com.miui.mediaeditor com.kobbin.leicaflavor; do
    am force-stop --user 0 "$package" </dev/null >/dev/null 2>&1 || return 1
  done
  setprop sys.leica_camera.runtime pending
  setprop sys.leica_camera.heartbeat 0
  echo 'UPGRADE_OLD_SESSION_STOPPED; restart after install'
}

camera_preload_path_valid() {
  case "$1" in *..*|*[[:space:]]*) return 1;; esac
  case "$1" in
    /product/priv-app/*/*.apk|/system/priv-app/*/*.apk|/system_ext/priv-app/*/*.apk) return 0;;
    *) return 1;;
  esac
}

camera_preload_core_matches() {
  local expected=$1 actual=$2 candidate matches=0
  [ -n "$actual" ] || return 1
  [ -z "$expected" ] || [ "$actual" = "$expected" ] || return 1
  for candidate in "$MODDIR"/profiles/*/core.sha256; do
    [ -f "$candidate" ] && [ "$(cat "$candidate")" = "$actual" ] || continue
    matches=$((matches + 1))
  done
  [ "$matches" = 1 ]
}

camera_preload_firmware_id() {
  local system_fp system_version odm_fp odm_version
  system_fp=$(getprop ro.system.build.fingerprint)
  system_version=$(getprop ro.system.build.version.incremental)
  if [ -z "$system_fp$system_version" ]; then
    system_fp=$(getprop ro.build.fingerprint)
    system_version=$(getprop ro.build.version.incremental)
  fi
  odm_fp=$(getprop ro.odm.build.fingerprint)
  odm_version=$(getprop ro.odm.build.version.incremental)
  [ -n "$system_fp$system_version" ] && [ -n "$odm_fp$odm_version" ] || return 1
  printf '%s|%s|%s|%s\n' "$system_fp" "$system_version" "$odm_fp" "$odm_version"
}

camera_clear_preload_cache() {
  # PackageManager can reuse the OTA APK's parsed version after a bind mount.
  # Only the preloaded camera's regenerable parser records, never app data.
  cache_root=${1:-/data/system/package_cache}
  camera_preload_path_valid "$target" || return 1
  name=${target%/*}
  name=${name##*/}
  case "$name" in ''|*[!a-zA-Z0-9_.-]*) return 1;; esac
  [ ! -L "$cache_root" ] || return 1
  for directory in "$cache_root"/*; do
    [ -d "$directory" ] && [ ! -L "$directory" ] || continue
    for entry in "$directory/$name"-*; do
      [ -f "$entry" ] && [ ! -L "$entry" ] || continue
      rm -f "$entry" || return 1
      echo "CAMERA_PRELOAD_CACHE_REMOVED ${entry##*/}"
    done
  done
}

camera_prepare_preload() {
  local previous_target=${1:-} previous_sha=${2:-} factory target view factory_sha marker firmware
  # Prefer the hidden factory package, not a newer /data/app update.
  factory=$(dumpsys package com.android.camera | awk '
    /Hidden system packages:/ {hidden=1}
    hidden && !found && /codePath=/ {sub(/.*codePath=/, ""); print; found=1}')
  if [ -z "$factory" ]; then
    factory=$(pm path com.android.camera | sed -n 's/^package://p' | head -1)
    factory=${factory%/*.apk}
  fi
  set -- "$factory"/*.apk
  [ "$#" = 1 ] && [ -f "$1" ] || return 1
  target=$(readlink -f "$1") || return 1
  camera_preload_path_valid "$target" || return 1
  view=$(mktemp -d "$MODDIR/.stock-camera-view.XXXXXX") || return 1
  # A non-recursive parent bind exposes the partition file below an old APK bind.
  mount --bind "${target%/*}" "$view" || { rmdir "$view"; return 1; }
  factory_sha=$(camera_sha256sum "$view/${target##*/}" | cut -d' ' -f1)
  umount "$view" || return 1
  rmdir "$view" || return 1
  [ "${#factory_sha}" = 64 ] || return 1
  if [ "$target" = "$previous_target" ] && [ "$factory_sha" = "$previous_sha" ]; then return 1; fi
  firmware=$(camera_preload_firmware_id) || return 1
  marker="$MODDIR/camera-preload.conf.tmp.$$"
  if ! (umask 077; printf '%s\n%s\n%s\n%s\n' "$target" "$factory_sha" "${CAMERA_CORE_SHA:-}" "$firmware" > "$marker") ||
     ! mv -f "$marker" "$MODDIR/camera-preload.conf"; then
    rm -f "$marker"
    return 1
  fi
}

camera_refresh_preload() {
  local installed_core installed_firmware current_firmware expected_target expected_factory
  [ "$ABI_REASON" = compatible ] && [ -n "$CAMERA_CORE_SHA" ] || return 1
  installed_core=$(sed -n '3p' "$MODDIR/camera-preload.conf") || return 1
  [ "$installed_core" = "$CAMERA_CORE_SHA" ] || return 1
  if grep -Fxq 'CAMERA_PRELOAD_FIRMWARE_CHANGED' "$MODDIR/camera-preload.log"; then
    installed_firmware=$(sed -n '4p' "$MODDIR/camera-preload.conf") || return 1
    current_firmware=$(camera_preload_firmware_id) || return 1
    [ -n "$installed_firmware" ] && [ "$installed_firmware" != "$current_firmware" ] || return 1
    camera_prepare_preload
    return
  fi
  grep -Fxq 'CAMERA_PRELOAD_FACTORY_CHANGED' "$MODDIR/camera-preload.log" || return 1
  expected_target=$(sed -n '1p' "$MODDIR/camera-preload.conf") || return 1
  expected_factory=$(sed -n '2p' "$MODDIR/camera-preload.conf") || return 1
  [ "${#expected_factory}" = 64 ] || return 1
  camera_prepare_preload "$expected_target" "$expected_factory"
}

install_apk() {
  APK_INSTALL_OUTPUT=
  staging=/data/local/tmp/leica-camera-ksu-install.apk
  cp "$1" "$staging" || return 1
  chmod 644 "$staging" || return 1
  chcon u:object_r:shell_data_file:s0 "$staging" || return 1
  APK_INSTALL_OUTPUT=$(/system/bin/pm install -r -d --user 0 "$staging" 2>&1)
  result=$?
  printf '%s\n' "$APK_INSTALL_OUTPUT"
  rm -f "$staging"
  return "$result"
}

camera_install_original() {
  [ "$(camera_sha256sum "$MODDIR/original-camera.apk" | cut -d' ' -f1)" = "$CAMERA_SHA" ] || return 1
  install_apk "$MODDIR/original-camera.apk" && return 0
  case "$APK_INSTALL_OUTPUT" in
    *INSTALL_FAILED_VERSION_DOWNGRADE*)
      [ -f "$MODDIR/camera-preload.conf" ] || return 1
      printf '%s\n' "$APK_INSTALL_OUTPUT" > "$MODDIR/camera-install-pending.log"
      return 2;;
    *) return 1;;
  esac
}

camera_current_ready() {
  local path
  set -- "$MODDIR"/Leica-camera-*.apk
  [ "$#" = 1 ] && [ -f "$1" ] || return 1
  path=$(CLASSPATH="$1" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P --camera-path "$MODDIR") || return 1
  case "$path" in /data/app/*/com.android.camera-*/base.apk|/data/app/com.android.camera-*/base.apk) ;;
    *) camera_preload_path_valid "$path" || return 1;; esac
  [ -f "$path" ] && [ "$(camera_sha256sum "$path" | cut -d' ' -f1)" = "$CAMERA_SHA" ]
}

camera_finish_install() {
  if ! camera_current_ready; then
    [ -f "$MODDIR/camera-preload.conf" ] || return 1
    target=$(sed -n '1p' "$MODDIR/camera-preload.conf")
    camera_preload_path_valid "$target" || return 1
    [ "$(camera_sha256sum "$target" | cut -d' ' -f1)" = "$CAMERA_SHA" ] || return 1
    install_apk "$MODDIR/original-camera.apk" || return 1
    camera_current_ready || return 1
  fi
  rm -f "$MODDIR/camera-install-pending.log"
  touch "$MODDIR/app-installed"
  echo 'CAMERA_INSTALL_READY original signed APK; startup/settings update check disabled by adapter'
}
