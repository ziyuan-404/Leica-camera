'use strict';

// Diagnostic only. Load into the spawned original Camera through a Java-enabled Frida CLI.
// It changes one gate, retains Build.DEVICE and records the real selected feature.
const expected = Object.freeze({
  packageName: 'com.android.camera', device: 'pandora', versionCode: '680019600',
  apkSha256: 'd378b495e71f6fa416adf3513e6d56acee4c8309371ac837f0bc28c9a0f7fca7'
});
let gate = null;
let calls = 0;
let installed = false;

function checkTarget(actual, verifyHash = true) {
  for (const key of Object.keys(expected)) {
    if (key === 'apkSha256' && !verifyHash) continue;
    if (actual[key] !== expected[key]) throw new Error('target mismatch: ' + key);
  }
  if (actual.processName !== expected.packageName) throw new Error('not Camera main process');
}

function sha256(path) {
  const digest = Java.use('java.security.MessageDigest').getInstance('SHA-256');
  const stream = Java.use('java.io.FileInputStream').$new(path);
  const buffer = Java.array('byte', new Array(65536).fill(0));
  try {
    let n;
    while ((n = stream.read(buffer)) !== -1) {
      if (n > 0) digest.update(buffer, 0, n);
    }
  } finally { stream.close(); }
  return Array.from(digest.digest(), n => ((n & 255).toString(16)).padStart(2, '0')).join('');
}

function selectedFeature() {
  const cls = Java.use('ze.b').class;
  const read = name => {
    const field = cls.getDeclaredField(name);
    field.setAccessible(true);
    return field.get(null);
  };
  const feature = read('b');
  return {
    className: feature === null ? null : feature.getClass().getName().toString(),
    fallback: String(read('a')), deviceFeatureName: String(read('c'))
  };
}

function processName() {
  const bytes = new Uint8Array(File.readAllBytes('/proc/self/cmdline'));
  const end = bytes.indexOf(0);
  if (end < 1 || end > 256) throw new Error('invalid process cmdline');
  return String.fromCharCode(...bytes.subarray(0, end));
}

function install() {
  const started = Date.now();
  const thread = Java.use('android.app.ActivityThread').currentActivityThread();
  if (thread === null || thread.mBoundApplication.value === null)
    throw new Error('App binding unavailable; no gate changed');
  const info = thread.mBoundApplication.value.appInfo.value;
  const actual = {
    packageName: String(info.packageName.value),
    processName: processName(),
    device: String(Java.use('android.os.Build').DEVICE.value),
    versionCode: String(info.longVersionCode.value)
  };
  checkTarget(actual, false);
  actual.apkSha256 = sha256(String(info.sourceDir.value));
  checkTarget(actual);
  const owner = Java.use('Pe.b');
  gate = owner.O.overload();
  gate.implementation = function () {
    const original = gate.call(owner);
    calls++;
    if (calls === 1) {
      let selected;
      try { selected = selectedFeature(); }
      catch (error) { selected = { error: String(error) }; }
      send({ event: 'first-gate-call', pid: Process.id, original: Boolean(original),
             returned: false, selected });
    }
    return false;
  };
  installed = true;
  send({ event: 'gate-installed', pid: Process.id, target: actual,
         setupMs: Date.now() - started, loader: String(Java.classFactory.loader) });
}

rpc.exports = {
  status: () => ({ installed, calls, pid: Process.id }),
  restore: () => new Promise((resolve, reject) => {
    Java.perform(() => {
      try {
        if (gate !== null) gate.implementation = null;
        installed = false;
        resolve({ installed, calls, pid: Process.id });
      } catch (error) { reject(error); }
    });
  })
};

if (typeof Java === 'undefined' || !Java.available) {
  send({ event: 'rejected', reason: 'Frida Java bridge / ART unavailable' });
} else {
  Java.perform(() => {
    try { install(); }
    catch (error) { send({ event: 'rejected', reason: String(error) }); }
  });
}
