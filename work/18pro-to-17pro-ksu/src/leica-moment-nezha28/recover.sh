#!/system/bin/sh
# Manual recovery entry (S2).  Clears DEGRADED and the attempt budget so the
# controller will load again, then asks for a fresh provider to load into.
#
#   su -c 'sh /data/adb/modules/leica_camera_nezha28/recover.sh'
#
# Deliberately does not touch photos, camera app data, /data/vendor/camera or SELinux.
R=/data/adb/leica-camera-runtime
M=/data/adb/modules/leica_camera_nezha28
echo "before: status=$(cat $R/status 2>/dev/null) attempts=$(cat $R/attempts 2>/dev/null) degraded=$(cat $R/degraded 2>/dev/null)"
echo 0 > "$R/attempts"
rm -f "$R/degraded"
echo "resumed:manual" > "$R/status"
# The controller loop acts on a provider PID change, so request one.
setprop ctl.restart vendor.camera-provider
echo "after:  status=$(cat $R/status 2>/dev/null) attempts=$(cat $R/attempts 2>/dev/null)"
echo "watch:  su -c 'cat $R/status'   log: $R/service.log"
