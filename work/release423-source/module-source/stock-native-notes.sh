#!/system/bin/sh
# The signed row fixes the ELF layout and the digest of every byte except the GNU Build ID.
camera_native_note_match() (
  native_file=$1
  native_path=$2
  native_notes=$3
  case "$native_path" in
    lib64/camera/components/com.qti.*) ;;
    *) return 1;;
  esac
  case "${native_path#lib64/camera/components/com.qti.}" in
    hwcfg.bps.so|hwcfg.ife.so|hwcfg.ipe.so|hwcfg.mctfe.so|hwcfg.ofe.so|node.eisv2.so|node.eisv3.so|node.fd.so|node.gme.so|node.muxer.so) ;;
    *) return 1;;
  esac
  [ -f "$native_file" ] && [ ! -L "$native_file" ] && [ -f "$native_notes" ] || return 1
  native_row=$(awk -v path="$native_path" '$5==path && NF==5 {print; count++} END {exit count!=1}' "$native_notes") || return 1
  read -r native_digest native_size native_offset native_length native_name <<EOF
$native_row
EOF
  [ "$native_name" = "$native_path" ] && [ "$native_length" = 16 ] || return 1
  case "$native_size" in ''|*[!0-9]*) return 1;; esac
  case "$native_offset" in ''|*[!0-9]*) return 1;; esac
  [ "$native_offset" -ge 16 ] && [ "$((native_offset + native_length))" -lt "$native_size" ] || return 1
  [ "$(wc -c < "$native_file" | tr -d '[:space:]')" = "$native_size" ] || return 1
  native_header=$(dd if="$native_file" bs=1 skip="$((native_offset - 16))" count=16 2>/dev/null | od -An -v -tx1 | tr -d '[:space:]')
  [ "$native_header" = 040000001000000003000000474e5500 ] || return 1
  native_actual=$(
    {
      head -c "$native_offset" "$native_file" &&
        head -c "$native_length" /dev/zero &&
        tail -c "+$((native_offset + native_length + 1))" "$native_file"
    } | sha256sum | cut -d' ' -f1
  )
  [ "$native_actual" = "$native_digest" ]
)
