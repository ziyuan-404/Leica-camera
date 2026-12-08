#!/system/bin/sh
STOCK_CAMERA_SHA=4637b77d5b365260f8089318179206d42d0ba842fb08109f203f1ea9d3908f63
STOCK_EDITOR_SHA=ea1cd5c1dd7a8fcbefe8512c1cc4bf8d214ce8ae8900798e5c3ebf1c7488e34c

stock_root_runtime() {
  adb_root=/data/adb
  ROOT_BUSYBOX=
  for framework in ${APATCH:+ap} ${KSU:+ksu} ksu ap magisk; do
    candidate=$adb_root/$framework/bin/busybox
    [ "$framework" != magisk ] || candidate=$adb_root/magisk/busybox
    [ -x "$candidate" ] || continue
    ROOT_BUSYBOX=$candidate
    ROOT_FRAMEWORK=$framework
    export ROOT_BUSYBOX ROOT_FRAMEWORK ASH_STANDALONE=1
    return 0
  done
  echo 'ROOT_RUNTIME_MISSING: compatible BusyBox required' >&2
  return 1
}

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

stock_nezha_device_supported() {
  [ "$(getprop ro.product.device)" = nezha ]
}

stock_package_sha() {
  stock_paths=$(/system/bin/pm path "$1" 2>/dev/null) || return 1
  [ -n "$stock_paths" ] || return 1
  stock_base=
  while IFS= read -r stock_line; do
    case "$stock_line" in package:*) stock_path=${stock_line#package:};; *) return 1;; esac
    [ -f "$stock_path" ] && [ ! -L "$stock_path" ] || return 1
    [ -n "$stock_base" ] || stock_base=$stock_path
  done <<EOF
$stock_paths
EOF
  [ -n "$stock_base" ] || return 1
  stock_hash=$("$ROOT_BUSYBOX" sha256sum "$stock_base") || return 1
  stock_hash=${stock_hash%% *}
  case "$stock_hash" in ''|*[!0-9a-f]*) return 1;; esac
  [ "${#stock_hash}" -eq 64 ] || return 1
  printf '%s\n' "$stock_hash"
}

stock_editor_policy_sha() {
  stock_policy=$MODDIR/stock-editor.sha256
  [ -f "$stock_policy" ] && [ ! -L "$stock_policy" ] || return 1
  stock_policy_sha=$(cat "$stock_policy") || return 1
  case "$stock_policy_sha" in ''|*[!0-9a-f]*) return 1;; esac
  [ "${#stock_policy_sha}" -eq 64 ] || return 1
  [ "$stock_policy_sha" = "$STOCK_EDITOR_SHA" ] || return 1
  printf '%s\n' "$stock_policy_sha"
}
