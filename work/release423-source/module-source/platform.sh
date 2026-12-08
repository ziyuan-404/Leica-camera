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
  view=$MODDIR/.stock-odm-view
  mkdir -p "$view" || return 1
  if ! mount --bind /odm "$view" 2>> "$ABI_REPORT"; then
    echo 'FAIL: stock-view mount' >> "$ABI_REPORT"
    rmdir "$view"; return 1
  fi
  result=0
  PROFILE_DIR=$MODDIR
  CAMERA_PROFILE=pandora
  if [ -d "$MODDIR/profiles" ]; then
    # Select by the actual core fingerprint; a product-name spoof is irrelevant.
    CAMERA_CORE_SHA=$(sha256sum "$view/lib64/hw/camera.qcom.core.so" 2>/dev/null | cut -d' ' -f1)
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
      umount "$view" 2>> "$ABI_REPORT" || ABI_REASON=stock-view
      rmdir "$view" 2>> "$ABI_REPORT" || true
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
    elif ! (cd "$directory" && sha256sum -c "$manifest") >> "$ABI_REPORT" 2>&1; then
      native_notes=$PROFILE_DIR/stock-native-notes.sha256
      note_check=0
      if [ "$group" = native ] && [ -s "$native_notes" ] && [ -r "$MODDIR/stock-native-notes.sh" ]; then
        . "$MODDIR/stock-native-notes.sh"
        note_check=1
      fi
      while read -r expected file; do
        actual=$(sha256sum "$directory/$file" 2>/dev/null | cut -d' ' -f1)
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
  if ! umount "$view" 2>> "$ABI_REPORT"; then ABI_REASON=stock-view; result=1; fi
  if ! rmdir "$view" 2>> "$ABI_REPORT"; then ABI_REASON=stock-view; result=1; fi
  [ "$result" != 0 ] || ABI_REASON=compatible
  echo "RESULT: $ABI_REASON" >> "$ABI_REPORT"
  return "$result"
}
