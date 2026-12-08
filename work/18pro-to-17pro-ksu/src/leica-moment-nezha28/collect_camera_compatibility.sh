#!/system/bin/sh
# Read-only camera adaptation bundle. Does not stop services or change partitions.
set -eu
case "${1:-}" in "") supplement=0;; --supplement) supplement=1;; *) echo "Usage: sh $0 [--supplement]"; exit 2;; esac
[ "$(id -u)" = 0 ] || { echo '请使用 root 执行'; exit 1; }
umask 077
stage=$(mktemp -d /data/local/tmp/leica-camera-collect.XXXXXX)
mounted=0
cleanup() {
  cd / || return
  if [ "$mounted" = 1 ]; then
    umount "$stage/odm" || { echo "卸载临时视图失败，请保留 $stage"; return; }
  fi
  rm -rf "$stage"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
mkdir "$stage/odm" "$stage/report"
mount --bind /odm "$stage/odm"
mounted=1
for key in ro.product.device ro.product.model ro.soc.model ro.mi.os.version.name ro.build.version.incremental ro.odm.build.version.incremental; do
  echo "$key=$(getprop "$key")"
done > "$stage/report/device.txt"
# Include only factory camera libraries/configuration, never photos or app data.
cd "$stage/odm"
: > "$stage/report/missing.txt"
printf 'collector=2\nsupplement=%s\n' "$supplement" > "$stage/report/collector.txt"
{
  [ "$supplement" = 1 ] || find lib64/camera etc/camera -type f
  for file in lib64/hw/camera.qcom.core.so lib64/hw/com.qti.chi.override.so lib64/libmicamera_adapter.so lib64/libmicamera_hal_policy.so lib64/libmialgoengine.so lib64/libmicamGlobalPool.so lib64/libcom.xiaomi.metadatautils.so lib64/libhwliqinterface2.so lib64/libSNPE.so lib64/libmismartae.so lib64/libaiassistae.so lib64/libcom.xiaomi.offcamadapter.so lib64/libmialgoengine_custom.so lib64/libcom.xiaomi.pluginutils.so lib64/libcom.xiaomi.debug.so lib64/com.xiaomi.camdfx.so lib64/libcom.xiaomi.cam.miexifmgr.so lib64/libc++_shared.so lib64/libmetatagwrapper.so lib64/libmetadataHelper.so lib64/libMiPhotoFilter.so lib64/libcom.xiaomi.dsac.so lib64/libanc_edof_checker.so lib64/libaispalgoprocessor.so lib64/libmage.so lib64/libmialgo_cls.so lib64/libmialgo_sd.so lib64/libmialgo_utils.so; do
    if [ -f "$file" ]; then echo "$file"; else echo "$file" >> "$stage/report/missing.txt"; fi
  done
} | sort -u > "$stage/report/files.txt"
while IFS= read -r file; do sha256sum "$file"; done < "$stage/report/files.txt" > "$stage/report/sha256.txt"
archive=/sdcard/Download/Leica-camera-adaptation-v2-$(date +%Y%m%d-%H%M%S)-$$.tar.gz
[ ! -e "$archive" ]
sed 's|^|odm/|' "$stage/report/files.txt" > "$stage/archive-list.txt"
printf 'report/device.txt\nreport/files.txt\nreport/sha256.txt\nreport/missing.txt\nreport/collector.txt\n' >> "$stage/archive-list.txt"
echo '正在采集原厂相机文件，可能需要几分钟，请等待完成提示。'
cd /
tar -czf "$archive.partial" -C "$stage" -T "$stage/archive-list.txt"
mv "$archive.partial" "$archive"
printf '采集完成：%s\n' "$archive"
