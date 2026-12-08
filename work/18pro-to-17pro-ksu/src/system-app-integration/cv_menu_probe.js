'use strict';

// Compose with the gate helper prefix, after the guarded Hongkong cold startup.
// UI routing only: retain native items, selection/mutex/session flow and HAL caps.
let cvMenuHook = null;
function useNativeCvMenu(original, mode, values) {
  return original || ([163, 167].includes(mode) && values.length === 2 &&
    values[0] === '0' && values[1] === '1');
}
function installCvMenu() {
  const thread = Java.use('android.app.ActivityThread').currentActivityThread();
  if (thread === null || thread.mBoundApplication.value === null) throw new Error('App binding unavailable');
  const info = thread.mBoundApplication.value.appInfo.value;
  const actual = { packageName: String(info.packageName.value), processName: processName(),
    device: String(Java.use('android.os.Build').DEVICE.value), versionCode: String(info.longVersionCode.value) };
  checkTarget(actual, false);
  actual.apkSha256 = sha256(String(info.sourceDir.value));
  checkTarget(actual);
  const selected = selectedFeature();
  if (selected.fallback !== 'false' || selected.className !==
      '쿤쿨쿪쾩쿪쿮쾩쿣쿢쿱쿮쿤쿢쾩쿏쿨쿩쿠쿬쿨쿩쿠')
    throw new Error('Hongkong feature startup required');
  const owner = Java.use('r2.m');
  const modeField = Java.use('com.android.camera.data.data.c').class.getDeclaredField('mCurrentMode');
  modeField.setAccessible(true);
  const itemClass = Java.use('com.android.camera.data.data.d');
  const method = owner.w.overload();
  if (method.returnType.className !== 'boolean' || method.implementation !== null)
    throw new Error('menu ABI/ownership mismatch');
  method.implementation = function () {
    const original = method.call(this);
    if (original) return original;
    // ponytail: inspect only the exact two-item photo/pro list; unknown lists keep native routing.
    let items = null;
    try {
      const mode = Number(modeField.getInt(this));
      if (![163, 167].includes(mode)) return original;
      items = this.getItems();
      if (items === null || Number(items.size()) !== 2) return original;
      const values = [];
      for (let i = 0; i < 2; i++) {
        const raw = items.get(i);
        const item = Java.cast(raw, itemClass);
        try { values.push(String(item.r.value)); }
        finally { item.$dispose(); raw.$dispose(); }
      }
      return useNativeCvMenu(original, mode, values);
    } catch (_) { return original; }
    finally { if (items !== null) items.$dispose(); }
  };
  cvMenuHook = method;
  installed = true;
  send({ event: 'cv-menu-installed', target: actual,
    boundary: 'native popup for existing 0/1 photo/pro items; no Original item or HAL capability override' });
}
rpc.exports = {
  status: () => ({ installed, pid: Process.id }),
  restore: () => new Promise((resolve, reject) => Java.perform(() => {
    try {
      if (cvMenuHook !== null) cvMenuHook.implementation = null;
      cvMenuHook = null; installed = false; resolve({ installed });
    } catch (error) { reject(error); }
  }))
};
if (typeof Java === 'undefined' || !Java.available) send({ event: 'cv-menu-rejected', reason: 'ART unavailable' });
else Java.perform(() => { try { installCvMenu(); } catch (error) { send({ event: 'cv-menu-rejected', reason: String(error) }); } });
