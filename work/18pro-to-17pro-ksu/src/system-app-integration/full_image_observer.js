'use strict';

// Compose with the existing gate helper prefix; never execute its installer.
// ponytail: four image boundaries and one request readback, 128 events each.
const fullHooks = [];
const fullCounts = {};
function fullRecord(stage, phase, args, result) {
  try {
    const request = stage === 'hal' || stage === 'submit';
    const data = args[0];
    const name = String(request ? data.getMetadataValueOf('imageName') : data.getPictureName());
    if (!/^IMG_\d{8}_\d{6}\.(jpg|HEIC)$/.test(name)) return;
    fullCounts[stage] = (fullCounts[stage] || 0) + 1;
    if (fullCounts[stage] > 128) return;
    send({event: 'full-boundary', stage, phase, name, frame: String(data.getFrameNumber()),
      pid: Process.id, atMs: Date.now(),
      taskNull: stage === 'task' && phase === 'return' ? result === null : undefined,
      isHeifCapture: request ? Boolean(data.isHeifCapture()) : undefined,
      images: request ? String(data.getImages()).slice(0, 512) : undefined});
  } catch (_) { /* Observation cannot change the original call. */ }
}
function fullDelegate(method, receiver, args, stage) {
  fullRecord(stage, 'enter', args);
  let result;
  try { result = method.call(receiver, ...args); }
  catch (error) { fullRecord(stage, 'throw', args); throw error; }
  fullRecord(stage, 'return', args, result);
  return result;
}
function fullRestore() {
  for (const method of fullHooks.splice(0).reverse()) method.implementation = null;
  installed = false;
}
function fullRequestDelegate(method, receiver, args) {
  const result = method.call(receiver, ...args);
  let key = null;
  try {
    key = String(args[1].b());
    if (!['com.xiaomi.mivi2.render', 'com.xiaomi.mivi2.renderType',
      'com.xiaomi.sessionparams.stylizationType'].includes(key)) return result;
    fullCounts[key] = (fullCounts[key] || 0) + 1;
    if (fullCounts[key] > 128) return result;
    const nativeKey = args[1].a();
    let actual = null;
    let typedKey = null;
    try {
      typedKey = Java.cast(nativeKey, Java.use('android.hardware.camera2.CaptureRequest$Key'));
      actual = args[0].get(typedKey);
      const details = {event: 'request-readback', key, pid: Process.id, atMs: Date.now(), present: actual !== null};
      if (key !== 'com.xiaomi.mivi2.render') details.value = actual === null ? null : String(actual);
      else if (actual !== null) {
        details.type = String(actual.getClass().getName());
        if (details.type !== '[B') throw new Error('render byte[] ABI mismatch');
        details.length = Number(Java.use('java.lang.reflect.Array').getLength(actual));
        const Arrays = Java.use('java.util.Arrays');
        details.equalsRequested = Arrays.equals.overload('[B', '[B').call(Arrays, actual, args[2]);
      }
      send(details);
    } finally {
      if (actual !== null) actual.$dispose();
      if (typedKey !== null) typedKey.$dispose();
      nativeKey.$dispose();
    }
  } catch (_) { /* Readback failures must not change the setter result. */ }
  return result;
}
function installFullObserver() {
  const thread = Java.use('android.app.ActivityThread').currentActivityThread();
  const info = thread.mBoundApplication.value.appInfo.value;
  const target = {packageName: String(info.packageName.value), processName: processName(),
    device: String(Java.use('android.os.Build').DEVICE.value), versionCode: String(info.longVersionCode.value)};
  checkTarget(target, false);
  target.apkSha256 = sha256(String(info.sourceDir.value));
  checkTarget(target);
  const base = 'com.xiaomi.camera.mivi.';
  const bean = base + 'qcom.bean.';
  const specs = [
    [base + 'AidlBGServiceClient', 'onHalCallback', [bean + 'RequestData'], 'java.lang.String', 'hal'],
    [base + 'qcom.ImageReceiverExecutor', 'submitToList', [bean + 'RequestData', 'java.lang.String'], 'void', 'submit'],
    [base + 'qcom.ImageReceiverExecutor', 'getParallelTaskData', [bean + 'ResultImageData', 'boolean', 'java.lang.String'], 'Sh.t', 'task'],
    [base + 'qcom.MIVICaptureManagerQcomImpl', 'notifyFinish', [bean + 'ResultOutputData', 'java.lang.String'], 'void', 'finish'],
    ['ia.E0', 'm', ['android.hardware.camera2.CaptureRequest$Builder', 'ia.D0', 'java.lang.Object', 'int'], 'void', 'request']
  ];
  try {
    for (const [cls, name, types, returned, stage] of specs) {
      const method = Java.use(cls)[name].overload(...types);
      if (method.returnType.className !== returned || method.implementation !== null)
        throw new Error('ABI or existing hook rejected: ' + cls + '.' + name);
      method.implementation = function (...args) {
        return stage === 'request' ? fullRequestDelegate(method, this, args) : fullDelegate(method, this, args, stage);
      };
      fullHooks.push(method);
    }
    installed = true;
    send({event: 'full-observer-installed', target, hooks: fullHooks.length});
  } catch (error) { fullRestore(); throw error; }
}
rpc.exports = {
  status: () => ({installed, counts: fullCounts, hooks: fullHooks.length}),
  restore: () => new Promise((resolve, reject) => Java.perform(() => {
    try { fullRestore(); resolve({installed}); } catch (error) { reject(error); }
  }))
};
if (typeof Java === 'undefined' || !Java.available) send({event: 'full-observer-rejected', reason: 'ART unavailable'});
else Java.perform(() => {
  try { installFullObserver(); } catch (error) { send({event: 'full-observer-rejected', reason: String(error)}); }
});
