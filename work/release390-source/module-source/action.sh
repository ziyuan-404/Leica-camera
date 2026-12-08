#!/system/bin/sh
# Export diagnosis; explicitly request recovery only when the budget is exhausted.
MODDIR=${0%/*}
report=/sdcard/Download/Leica-camera-compatibility.txt
umask 077
if [ ! -f "$MODDIR/compatibility.log" ]; then
  echo '暂无兼容性报告，请安装新版并重启后重试。'
  exit 1
fi
cp "$MODDIR/compatibility.log" "$report" || exit 1
echo "已导出：$report"
echo '请提供此文件；同 CPU 不代表相机库与传感器调校相同。'

/system/bin/sh "$MODDIR/diagnostics.sh" export
. "$MODDIR/editor-install.sh"
if editor_prepare; then
  echo '相册编辑器签名与作用域检查通过；Provider 存活状态以开机服务记录为准。'
else
  echo 'pending:action-editor-check' > /data/adb/leica-camera-runtime/gallery-status
  echo '请在 LSPosed 勾选 com.miui.mediaeditor（相册编辑器）；若仍无二瞬，请提供新版诊断。'
fi

if [ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ]; then
  case "$(getprop sys.leica_camera.runtime)" in
    degraded)
      touch /data/adb/leica-camera-runtime/recover-request
      echo '已请求恢复徕卡一瞬，请等待相机重新加载。';;
    stopped)
      nohup /system/bin/sh "$MODDIR/service.sh" </dev/null >/dev/null 2>&1 &
      echo '已请求重新启动相机服务，请等待初始化完成。';;
  esac
fi
