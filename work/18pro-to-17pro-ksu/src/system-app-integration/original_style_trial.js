'use strict';

// Experimental eligibility trial, not evidence that the Original algorithm works.
// Compose with the gate helper prefix; attach after the Hongkong cold feature probe.
const originalHooks = [];
const originalScopes = new Map();
let originalEvents = 0;
function originalEligible(mode, facing, variant) {
  return [163, 167].includes(mode) && facing === 0 && variant === 0;
}
function originalEvent(details) {
  try { if (originalEvents++ < 64) send({event: 'original-trial', pid: Process.id, ...details}); }
  catch (_) { /* Diagnostics cannot change the original flow. */ }
}
function originalScoped(key, scope, callback) {
  const previous = originalScopes.get(key);
  originalScopes.set(key, scope);
  try { return callback(); }
  finally {
    if (previous === undefined) originalScopes.delete(key);
    else originalScopes.set(key, previous);
  }
}
function originalRestore() {
  for (const method of originalHooks.splice(0).reverse()) method.implementation = null;
  originalScopes.clear(); installed = false;
}
function installOriginalTrial() {
  const thread = Java.use('android.app.ActivityThread').currentActivityThread();
  if (thread === null || thread.mBoundApplication.value === null) throw new Error('App binding unavailable');
  const info = thread.mBoundApplication.value.appInfo.value;
  const actual = {packageName: String(info.packageName.value), processName: processName(),
    device: String(Java.use('android.os.Build').DEVICE.value), versionCode: String(info.longVersionCode.value)};
  checkTarget(actual, false); actual.apkSha256 = sha256(String(info.sourceDir.value)); checkTarget(actual);
  const feature = selectedFeature();
  if (feature.fallback !== 'false' || feature.className !==
      '쿤쿨쿪쾩쿪쿮쾩쿣쿢쿱쿮쿤쿢쾩쿏쿨쿩쿠쿬쿨쿩쿠') throw new Error('Hongkong cold feature required');
  const build = Java.use('r2.m').u.overload('com.android.camera.data.data.D');
  const eligible = Java.use('l9.i').E2.overload('l9.h');
  if (build.returnType.className !== 'void' || eligible.returnType.className !== 'boolean' ||
      build.implementation !== null || eligible.implementation !== null) throw new Error('ABI/ownership mismatch');
  try {
    eligible.implementation = function (caps) {
      const actualSupport = eligible.call(this, caps);
      const scope = originalScopes.get(Process.getCurrentThreadId());
      const override = scope !== undefined && scope.caps !== null && caps !== null &&
        scope.caps.$isSameObject(caps) && originalEligible(scope.mode, scope.facing, scope.variant);
      if (override) originalEvent({mode: scope.mode, actualSupport, eligibilityReturned: true});
      return actualSupport || override;
    };
    originalHooks.push(eligible);
    build.implementation = function (data) {
      const scope = {mode: Number(data.a.value), facing: Number(data.b.value),
        variant: Number(data.d.value), caps: data.c.value};
      return originalScoped(Process.getCurrentThreadId(), scope, () => build.call(this, data));
    };
    originalHooks.push(build); installed = true;
    originalEvent({installed, target: actual,
      boundary: 'Only rear photo/pro list eligibility; actual HAL mask unchanged, Original rendering unverified'});
  } catch (error) { originalRestore(); throw error; }
}
rpc.exports = {
  status: () => ({installed, hooks: originalHooks.length, scopes: originalScopes.size}),
  restore: () => new Promise((resolve, reject) => Java.perform(() => {
    try { originalRestore(); resolve({installed}); } catch (error) { reject(error); }
  }))
};
if (typeof Java === 'undefined' || !Java.available) originalEvent({rejected: 'ART unavailable'});
else Java.perform(() => { try { installOriginalTrial(); } catch (error) { originalEvent({rejected: String(error)}); } });
