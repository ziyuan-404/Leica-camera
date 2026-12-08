#!/system/bin/sh
# Preserve the original signed APK; only its preloaded view is replaced at boot.
CAMERA_SHA=a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0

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
  view=$MODDIR/.stock-camera-view
  mkdir -p "$view" || return 1
  # A non-recursive parent bind exposes the partition file below an old APK bind.
  mount --bind "${target%/*}" "$view" || { rmdir "$view"; return 1; }
  factory_sha=$(sha256sum "$view/${target##*/}" | cut -d' ' -f1)
  umount "$view" || return 1
  rmdir "$view" || return 1
  [ "${#factory_sha}" = 64 ] || return 1
  printf '%s\n%s\n' "$target" "$factory_sha" > "$MODDIR/camera-preload.conf"
  chmod 600 "$MODDIR/camera-preload.conf"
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
  [ "$(sha256sum "$MODDIR/original-camera.apk" | cut -d' ' -f1)" = "$CAMERA_SHA" ] || return 1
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
  # KSU boot services can install APKs but receive empty PackageManager path replies.
  # Use the same installed-artifact enumeration as the signed adapter guard.
  for candidate in /data/app/*/com.android.camera-*/base.apk /data/app/com.android.camera-*/base.apk; do
    [ -f "$candidate" ] || continue
    [ "$(sha256sum "$candidate" | cut -d' ' -f1)" = "$CAMERA_SHA" ] || return 1
  done
  [ ! -f "$MODDIR/camera-install-pending.log" ]
}

camera_finish_install() {
  [ -f "$MODDIR/camera-preload.conf" ] || return 1
  target=$(sed -n '1p' "$MODDIR/camera-preload.conf")
  camera_preload_path_valid "$target" || return 1
  [ "$(sha256sum "$target" | cut -d' ' -f1)" = "$CAMERA_SHA" ] || return 1
  if ! camera_current_ready; then
    install_apk "$MODDIR/original-camera.apk" || return 1
    rm -f "$MODDIR/camera-install-pending.log"
    camera_current_ready || return 1
  fi
  rm -f "$MODDIR/camera-install-pending.log"
  touch "$MODDIR/app-installed"
  echo 'CAMERA_INSTALL_READY original signed APK; startup/settings update check disabled by adapter'
}
