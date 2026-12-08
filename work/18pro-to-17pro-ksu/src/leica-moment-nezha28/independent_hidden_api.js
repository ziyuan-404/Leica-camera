// Only this independently spawned process is affected; no system settings writes.
Java.performNow(() => {
  const runtime = Java.use('dalvik.system.VMRuntime');
  runtime.getRuntime().setHiddenApiExemptions(Java.array('java.lang.String', ['L']));
  send({event: 'independent-hidden-api-ready', pid: Process.id});
});
rpc.exports = {stop() { return {processLocal: true, clearedOnProcessExit: true}; }};
