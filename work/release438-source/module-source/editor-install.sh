#!/system/bin/sh
# Only the verified official editor; preserve Gallery, photos, grants and quotas.
EDITOR_SHA_EXPECTED=2d69d3d7c736d4fa7425ec6802d7c198148d257e286360c7a7a5839668c8a86e
editor_pm() {
  # Binder cannot write an adb_data_file log FD; capture its output through a pipe.
  pm_result=0
  pm_output=$(/system/bin/pm "$@" </dev/null 2>&1) || pm_result=$?
  printf '%s\n' "$pm_output"
  return "$pm_result"
}
editor_rollback() {
  state=$(editor_query) || state=
  if [ "$(printf '%s\n' "$state" | sed -n 's/^EDITOR_SHA=//p')" != "$old_sha" ]; then
    if [ "$part" = 1 ]; then
      editor_pm install -r --user 0 "$rollback/0.apk" || true
    else
      editor_pm install-multiple -r --user 0 "$rollback"/*.apk || true
    fi
    state=$(editor_query) || state=
  fi
  printf '%s\n' "$state" > "$MODDIR/editor-state.log"
  if [ "$(printf '%s\n' "$state" | sed -n 's/^EDITOR_SHA=//p')" = "$old_sha" ]; then
    rm -rf "$rollback"; echo 'GALLERY_EDITOR_ROLLBACK_OK'
    if [ "$preserve_scope" = 1 ]; then editor_restore_scope || echo 'GALLERY_EDITOR_SCOPE_RESTORE_FAILED'; fi
  else
    echo "GALLERY_EDITOR_ROLLBACK_FAILED backup=$rollback"
  fi
}
editor_query() {
  for editor_adapter in "$MODDIR"/Leica-camera-*.apk; do
    [ -f "$editor_adapter" ] || continue
    CLASSPATH="$editor_adapter" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P --editor "$MODDIR"
    return $?
  done
  return 1
}
editor_restore_scope() {
  for editor_adapter in "$MODDIR"/Leica-camera-*.apk; do
    [ -f "$editor_adapter" ] || continue
    CLASSPATH="$editor_adapter" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P --restore-editor-scope "$MODDIR"
    return $?
  done
  return 1
}
editor_prepare() (
  [ -x "${ROOT_BUSYBOX:-}" ] || . "$MODDIR/root-runtime.sh" || exit 1
  mkdir -p /data/adb/leica-camera-runtime || exit 1
  exec 8> /data/adb/leica-camera-runtime/editor-install.lock
  # mksh marks persistent descriptors close-on-exec; explicitly pass this lock.
  "$ROOT_BUSYBOX" flock 8 8>&8 || exit 1
  editor_result=0
  editor_prepare_locked > "$MODDIR/editor-install.log" 2>&1 || editor_result=$?
  cat "$MODDIR/editor-install.log"
  exit "$editor_result"
)
gallery_refresh_capabilities() {
  gallery_cache=/data/user/0/com.miui.gallery/shared_prefs/media_editor_capabilities.xml
  # Health was verified first; stop Gallery even when its XML cache is absent.
  am force-stop --user 0 com.miui.gallery </dev/null >/dev/null 2>&1 || return 1
  if [ -f "$gallery_cache" ]; then
    if [ ! -f "$MODDIR/gallery-capabilities-before.xml" ]; then
      cp -p "$gallery_cache" "$MODDIR/gallery-capabilities-before.xml" || return 1
    fi
  fi
  rm -f "$gallery_cache" "$gallery_cache.bak" || return 1
  echo 'GALLERY_CAPABILITIES_REFRESHED'
}
editor_prepare_locked() {
  state=$(editor_query) || { echo 'GALLERY_EDITOR_QUERY_FAILED'; return 1; }
  printf '%s\n' "$state" > "$MODDIR/editor-state.log"
  editor_sha=$(printf '%s\n' "$state" | sed -n 's/^EDITOR_SHA=//p')
  editor_version=$(printf '%s\n' "$state" | sed -n 's/^EDITOR_VERSION=//p')
  preserve_scope=0
  case "$state" in *LSPOSED_EDITOR_SCOPE=true*) preserve_scope=1;; esac
  if [ "$editor_sha" != "$EDITOR_SHA_EXPECTED" ]; then
    case "$editor_version" in ''|*[!0-9]*) echo 'GALLERY_EDITOR_VERSION_UNKNOWN'; return 1;; esac
    [ "$(sha256sum "$MODDIR/original-editor.apk" | cut -d' ' -f1)" = "$EDITOR_SHA_EXPECTED" ] || return 1
    old_sha=$editor_sha
    rollback=
    downgraded=0
    if [ "$editor_version" -gt 210994314 ]; then
      rollback=/data/local/tmp/leica-editor-rollback
      case "$state" in *EDITOR_SIGNER=c9009d01ebf9f5d0302bc71b2fe9aa9a47a432bba17308a3111b75d7b2149025*) ;; *) echo 'GALLERY_EDITOR_SIGNER_NOT_OFFICIAL'; return 1;; esac
      [ ! -e "$rollback" ] || { echo 'GALLERY_EDITOR_ROLLBACK_PENDING'; return 1; }
      editor_parts=$(printf '%s\n' "$state" | sed -n 's/^EDITOR_PART=//p')
      [ -n "$editor_parts" ] || return 1
      mkdir -m 755 "$rollback" || return 1
      chcon u:object_r:shell_data_file:s0 "$rollback" || { rmdir "$rollback"; return 1; }
      part=0
      backup_result=0
      while IFS= read -r original_part; do
        case "$original_part" in /data/app/*.apk|/product/*.apk|/system/*.apk|/system_ext/*.apk|/vendor/*.apk|/odm/*.apk) ;; *) backup_result=1; break;; esac
        cp "$original_part" "$rollback/$part.apk" && chmod 644 "$rollback/$part.apk" && chcon u:object_r:shell_data_file:s0 "$rollback/$part.apk" || { backup_result=1; break; }
        part=$((part + 1))
      done <<EOF
$editor_parts
EOF
      if [ "$backup_result" != 0 ] || [ "$(sha256sum "$rollback/0.apk" | cut -d' ' -f1)" != "$editor_sha" ]; then
        rm -rf "$rollback"; echo 'GALLERY_EDITOR_BACKUP_FAILED'; return 1
      fi
    fi
    # Keep PackageManager's data/UID/keystore; never clear or activate the editor.
    staging=/data/local/tmp/leica-editor-ksu-install.apk
    if ! cp "$MODDIR/original-editor.apk" "$staging" || ! chmod 644 "$staging" || ! chcon u:object_r:shell_data_file:s0 "$staging"; then
      rm -f "$staging"; [ ! -d "$rollback" ] || rm -rf "$rollback"; return 1
    fi
    if [ "$editor_version" -gt 210994314 ]; then
      am force-stop --user 0 com.miui.mediaeditor </dev/null >/dev/null 2>&1 || { rm -f "$staging"; rm -rf "$rollback"; return 1; }
      echo "GALLERY_EDITOR_HIGHER_VERSION_REINSTALL old=$editor_version data=keep"
      echo "$preserve_scope" > "$MODDIR/editor-scope-preserve"
      if ! editor_pm uninstall -k --user 0 com.miui.mediaeditor; then
        rm -f "$staging"; echo 'GALLERY_EDITOR_UNINSTALL_FAILED'; editor_rollback; return 1
      fi
      downgraded=1
    fi
    result=0
    if [ "$downgraded" = 1 ]; then
      editor_pm install -r -d --user 0 "$staging" || result=$?
    else
      editor_pm install -r --user 0 "$staging" || result=$?
    fi
    rm -f "$staging"
    state=$(editor_query) || result=1
    editor_sha=$(printf '%s\n' "$state" | sed -n 's/^EDITOR_SHA=//p')
    if [ "$result" != 0 ] || [ "$editor_sha" != "$EDITOR_SHA_EXPECTED" ]; then
      echo 'GALLERY_EDITOR_INSTALL_FAILED'
      if [ "$downgraded" = 1 ]; then editor_rollback; fi
      return 1
    fi
    printf '%s\n' "$state" > "$MODDIR/editor-state.log"
    [ "$downgraded" != 1 ] || rm -rf "$rollback"
    if [ "$downgraded" = 1 ] && [ "$preserve_scope" = 1 ]; then
      case "$state" in *LSPOSED_EDITOR_SCOPE=false*)
        editor_restore_scope || return 3
        state=$(editor_query) || return 3
        printf '%s\n' "$state" > "$MODDIR/editor-state.log";;
      esac
    fi
    touch "$MODDIR/editor-installed"
  fi
  if [ -f "$MODDIR/editor-scope-reboot" ]; then
    if [ "$(cat "$MODDIR/editor-scope-reboot")" = "$(cat /proc/sys/kernel/random/boot_id)" ]; then
      echo 'GALLERY_EDITOR_SCOPE_RESTORED_REBOOT_REQUIRED'; return 3
    fi
    rm -f "$MODDIR/editor-scope-reboot"
  fi
  echo 'GALLERY_EDITOR_APK_READY original signed editor; grants and quotas preserved'
  printf '%s\n' "$state" | sed -n '/^LSPOSED_/p'
  case "$state" in *LSPOSED_MODULE_ENABLED=0*|*LSPOSED_MODULE_ENABLED=-1*|*LSPOSED_EDITOR_SCOPE=false*) echo 'GALLERY_SCOPE_NOT_ENABLED'; return 2;; esac
  case "$state" in *LSPOSED_SCOPE_QUERY_UNAVAILABLE=*) echo 'GALLERY_SCOPE_CHECK_PENDING'; return 3;; esac
  echo 'GALLERY_EDITOR_PACKAGE_READY signed editor and required scope verified; boot service owns provider readiness'
}
