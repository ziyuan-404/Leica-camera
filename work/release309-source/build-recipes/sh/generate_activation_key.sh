#!/bin/sh
# 作者：酷安kobbin。密钥可在签发后10分钟内首次激活；激活后无需重复输入。
set -eu
umask 077
task_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
key_dir=$task_dir/.leica-signing
private=$key_dir/private.pem
public=$key_dir/public.der
if [ "${1:-}" = --init ]; then
  mkdir -p "$key_dir"
  chmod 700 "$key_dir"
  if [ ! -f "$private" ]; then
    openssl ecparam -name prime256v1 -genkey -noout -out "$private"
    chmod 600 "$private"
  fi
  openssl pkey -in "$private" -pubout -outform DER -out "$public"
  echo '签发密钥已初始化。请备份sh/.leica-signing，私钥不得发给用户或放进ZIP。'
  exit 0
fi
[ "$#" = 0 ] || { echo '用法：sh generate_activation_key.sh' >&2; exit 2; }
[ -f "$private" ] && [ -f "$public" ] || {
  echo '缺少原签发私钥，请恢复sh/.leica-signing备份；不要为旧ZIP重新生成私钥。' >&2
  exit 1
}
issued=$(date +%s)
expires=$((issued + 600))
nonce=$(openssl rand -hex 16)
signature=$(printf 'LC1|%s|%s|%s' "$issued" "$expires" "$nonce" |
  openssl dgst -sha256 -sign "$private" |
  openssl base64 -A | tr '+/' '-_' | tr -d '=')
printf 'LC1.%s.%s.%s.%s\n' "$issued" "$expires" "$nonce" "$signature"
echo '以上激活码10分钟内有效。有效期只限制首次激活，不限制已激活设备的使用期限。' >&2
