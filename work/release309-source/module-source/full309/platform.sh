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
    core_hash=$(sha256sum "$view/lib64/hw/camera.qcom.core.so" 2>/dev/null | cut -d' ' -f1)
    PROFILE_DIR=
    for candidate in "$MODDIR"/profiles/*; do
      [ -f "$candidate/core.sha256" ] || continue
      [ "$(cat "$candidate/core.sha256")" = "$core_hash" ] || continue
      [ -z "$PROFILE_DIR" ] || { result=1; break; }
      PROFILE_DIR=$candidate
      CAMERA_PROFILE=${candidate##*/}
    done
    if [ -z "$PROFILE_DIR" ] || [ "$result" != 0 ]; then
      echo "FAIL: unverified or ambiguous camera core $core_hash" >> "$ABI_REPORT"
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
    echo "CHECK: $group" >> "$ABI_REPORT"
    if ! (cd "$directory" && sha256sum -c "$PROFILE_DIR/stock-$group.sha256") >> "$ABI_REPORT" 2>&1; then
      ABI_REASON=camera-abi
      result=1
      # Actual hashes distinguish missing files from different library builds.
      while read -r expected file; do
        actual=$(sha256sum "$directory/$file" 2>/dev/null | cut -d' ' -f1)
        [ "$actual" = "$expected" ] || echo "DIFF $group $file expected=$expected actual=${actual:-missing}" >> "$ABI_REPORT"
      done < "$PROFILE_DIR/stock-$group.sha256"
    fi
  done
  if ! umount "$view" 2>> "$ABI_REPORT"; then ABI_REASON=stock-view; result=1; fi
  rmdir "$view" 2>> "$ABI_REPORT" || result=1
  [ "$result" != 0 ] || ABI_REASON=compatible
  echo "RESULT: $ABI_REASON" >> "$ABI_REPORT"
  return "$result"
}
