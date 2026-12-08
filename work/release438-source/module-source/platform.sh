#!/system/bin/sh
# Installation eligibility is independent of the camera ABI compatibility check.
xiaomi_os_supported() {
  maker=$(getprop ro.product.manufacturer | tr '[:upper:]' '[:lower:]')
  brand=$(getprop ro.product.brand | tr '[:upper:]' '[:lower:]')
  case "$maker:$brand" in xiaomi:*|*:xiaomi|*:redmi|*:poco) ;; *) return 1;; esac
  os=$(getprop ro.mi.os.version.name)
  [ -n "$os" ] || os=$(getprop ro.build.version.incremental)
  case "$os" in OS[0-9]*) major=${os#OS}; major=${major%%.*};; *) return 1;; esac
  case "$major" in ''|*[!0-9]*) return 1;; esac
  [ "$major" -ge 4 ]
}

camera_byron_requested() {
  [ "$(getprop ro.product.device)" = byron ]
}

camera_byron_stock_supported() {
  camera_byron_requested || return 1
  [ "$(getprop ro.build.version.incremental)" = OS4.0.5.0.XAFCNXM ] || return 1
  local core path camera
  core=$(camera_sha256sum /odm/lib64/hw/camera.qcom.core.so) || return 1
  [ "${core%% *}" = f42dad31b5293e15ac1a804d5f457ffe1070c67bc612275c01df35731d2df8f3 ] || return 1
  path=$(CLASSPATH="$1" /system/bin/app_process /system/bin com.kobbin.leicaflavor.P --camera-path "$MODDIR") || return 1
  case "$path" in
    /product/priv-app/MiuiCamera/MiuiCamera.apk|/system/product/priv-app/MiuiCamera/MiuiCamera.apk|/data/app/*/base.apk) ;;
    *) return 1 ;;
  esac
  camera=$(camera_sha256sum "$path") || return 1
  [ "${camera%% *}" = a4177bd7bbb2bf57730d6911838fb8332ee5bec6d042e8671a6202378285eded ]
}

camera_abi_supported() {
  # Keep failure evidence: mount errors are not ABI mismatches.
  ABI_REASON=stock-view
  CAMERA_CORE_SHA=
  ABI_REPORT=$MODDIR/compatibility.log
  : > "$ABI_REPORT" || return 1
  chmod 600 "$ABI_REPORT"
  for key in ro.product.device ro.soc.model ro.mi.os.version.name ro.build.version.incremental ro.odm.build.version.incremental; do
    echo "$key=$(getprop "$key")" >> "$ABI_REPORT"
  done
  {
    echo "CONTEXT: root=${ROOT_FRAMEWORK:-unknown} busybox=${ROOT_BUSYBOX:-unknown} ashStandalone=${ASH_STANDALONE:-unset}"
    echo "CONTEXT: shell=$(readlink /proc/$$/exe 2>/dev/null || echo unknown)"
    for tool in mkdir mount umount rmdir sha256sum; do
      printf 'TOOL_LOOKUP %s: ' "$tool"
      command -V "$tool" 2>&1 || true
    done
  } >> "$ABI_REPORT"
  echo 'STAGE: stock-view mkdir' >> "$ABI_REPORT"
  if ! view=$(mktemp -d "$MODDIR/.stock-odm-view.XXXXXX" 2>> "$ABI_REPORT"); then
    echo 'FAIL: stock-view mkdir' >> "$ABI_REPORT"
    echo 'FAIL: stock-view mkdir; see compatibility.log' >&2
    echo "RESULT: $ABI_REASON" >> "$ABI_REPORT"
    return 1
  fi
  echo 'STAGE: stock-view mount' >> "$ABI_REPORT"
  if ! mount --bind /odm "$view" 2>> "$ABI_REPORT"; then
    echo 'FAIL: stock-view mount' >> "$ABI_REPORT"
    if ! rmdir "$view" 2>> "$ABI_REPORT"; then
      echo 'FAIL: stock-view cleanup-rmdir after mount failure' >> "$ABI_REPORT"
    fi
    echo "RESULT: $ABI_REASON" >> "$ABI_REPORT"
    return 1
  fi
  result=0
  PROFILE_DIR=$MODDIR
  CAMERA_PROFILE=pandora
  if [ -d "$MODDIR/profiles" ]; then
    # Select by the actual core fingerprint; a product-name spoof is irrelevant.
    CAMERA_CORE_SHA=$(camera_sha256sum "$view/lib64/hw/camera.qcom.core.so" 2>/dev/null | cut -d' ' -f1)
    echo "CORE SHA256: ${CAMERA_CORE_SHA:-missing}" >> "$ABI_REPORT"
    PROFILE_DIR=
    for candidate in "$MODDIR"/profiles/*; do
      [ -f "$candidate/core.sha256" ] || continue
      [ -n "$CAMERA_CORE_SHA" ] && [ "$(cat "$candidate/core.sha256")" = "$CAMERA_CORE_SHA" ] || continue
      [ -z "$PROFILE_DIR" ] || { result=1; break; }
      PROFILE_DIR=$candidate
      CAMERA_PROFILE=${candidate##*/}
    done
    if [ -z "$PROFILE_DIR" ] || [ "$result" != 0 ]; then
      echo "FAIL: unverified or ambiguous camera core ${CAMERA_CORE_SHA:-missing}" >> "$ABI_REPORT"
      ABI_REASON=camera-abi
      if ! umount "$view" 2>> "$ABI_REPORT"; then
        ABI_REASON=stock-view
        echo 'FAIL: stock-view cleanup-umount after core rejection' >> "$ABI_REPORT"
      fi
      if ! rmdir "$view" 2>> "$ABI_REPORT"; then
        echo 'FAIL: stock-view cleanup-rmdir after core rejection' >> "$ABI_REPORT"
      fi
      echo "RESULT: $ABI_REASON" >> "$ABI_REPORT"
      return 1
    fi
    echo "PROFILE: $CAMERA_PROFILE" >> "$ABI_REPORT"
  fi
  for group in native config; do
    directory=$view
    [ "$group" != config ] || directory=$view/etc/camera
    manifest=$PROFILE_DIR/stock-$group.sha256
    echo "CHECK: $group" >> "$ABI_REPORT"
    if [ ! -s "$manifest" ]; then
      echo "FAIL: missing stock $group manifest" >> "$ABI_REPORT"
      ABI_REASON=camera-abi; result=1
    elif ! (cd "$directory" && camera_sha256sum -c "$manifest") >> "$ABI_REPORT" 2>&1; then
      native_notes=$PROFILE_DIR/stock-native-notes.sha256
      note_check=0
      if [ "$group" = native ] && [ -s "$native_notes" ] && [ -r "$MODDIR/stock-native-notes.sh" ]; then
        . "$MODDIR/stock-native-notes.sh"
        note_check=1
      fi
      while read -r expected file; do
        actual=$(camera_sha256sum "$directory/$file" 2>/dev/null | cut -d' ' -f1)
        [ -n "$actual" ] && [ "$actual" = "$expected" ] && continue
        if [ "$note_check" = 1 ] && camera_native_note_match "$directory/$file" "$file" "$native_notes"; then
          echo "MATCH: GNU Build ID only $file actual=$actual" >> "$ABI_REPORT"
          continue
        fi
        echo "DIFF $group $file expected=$expected actual=${actual:-missing}" >> "$ABI_REPORT"
        ABI_REASON=camera-abi; result=1
      done < "$manifest"
    fi
  done
  if ! umount "$view" 2>> "$ABI_REPORT"; then
    echo 'FAIL: stock-view cleanup-umount' >> "$ABI_REPORT"
    ABI_REASON=stock-view; result=1
  fi
  if ! rmdir "$view" 2>> "$ABI_REPORT"; then
    echo 'FAIL: stock-view cleanup-rmdir' >> "$ABI_REPORT"
    ABI_REASON=stock-view; result=1
  fi
  [ "$result" != 0 ] || ABI_REASON=compatible
  echo "RESULT: $ABI_REASON" >> "$ABI_REPORT"
  return "$result"
}
