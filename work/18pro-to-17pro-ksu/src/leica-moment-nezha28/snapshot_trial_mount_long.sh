#!/system/bin/sh
set -eu
base=/data/vendor/camera/leica-moment-nezha28
stage=$base/snapshot-v20
owned_libs() { awk -v layer="$stage/layer:/odm/lib64" '$5=="/odm/lib64" && index($0,"lowerdir=" layer) {f=1} END {exit !f}' /proc/1/mountinfo; }
owned_layer() { awk -v dst="$stage/layer" '$5==dst && / - tmpfs nezha28-v20 / {f=1} END {exit !f}' /proc/1/mountinfo; }
owned_config() { awk '$4=="/vendor/camera/leica-moment-nezha28/preview-config" && $5=="/odm/etc/camera" {f=1} END {exit !f}' /proc/1/mountinfo; }
restore() {
 am force-stop com.android.camera
 if owned_config; then umount /odm/etc/camera || umount -l /odm/etc/camera; fi
 if owned_libs; then umount /odm/lib64 || umount -l /odm/lib64; fi
 if owned_layer; then umount "$stage/layer" || umount -l "$stage/layer"; fi
 setprop ctl.restart vendor.camera-provider
 echo SNAPSHOT_RESTORED
}
[ "$(sha256sum /odm/lib64/hw/com.qti.chi.override.so | cut -d' ' -f1)" = 122b9659047a20272c90141e13b47eb973d66364c332c83e736645b89a767eda ]
[ "$(sha256sum "$stage/upper/hw/com.qti.chi.override.so" | cut -d' ' -f1)" = c34b98c3e3477912a1d3facf9d8ee670afe897d29e189e3694bfbe40089a3161 ]
[ "$(sha256sum "$stage/upper/libmialgo_monopan.so" | cut -d' ' -f1)" = bc3fc1dc6797f1bef73fc4686ed11004f5a05d26dc04690b5c4fd91fcf38ce45 ]
trap restore EXIT HUP INT TERM
am force-stop com.android.camera
# Read-only layers add only staged files; all other libraries remain from the phone.
# F2FS casefold-capable lower layers are rejected by this kernel. Use bounded tmpfs.
mkdir -p "$stage/layer"
mount -t tmpfs -o size=96m,mode=755 nezha28-v20 "$stage/layer"
cp -R "$stage/upper/"* "$stage/layer/"
chcon -R u:object_r:vendor_file:s0 "$stage/layer"
mount -t overlay overlay -o "ro,lowerdir=$stage/layer:/odm/lib64" /odm/lib64
mount --bind "$base/preview-config" /odm/etc/camera
owned_libs && owned_config
echo SNAPSHOT_MOUNTED
setprop ctl.restart vendor.camera-provider
sleep 1200
