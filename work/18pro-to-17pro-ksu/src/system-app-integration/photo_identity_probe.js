'use strict';

// Build with build_photo_identity_probe.py: unchanged gate helpers, no O() hook.
// Only the original appendModelMake(vf.b) call's EXIF object is modified.
const photoMarketname = 'Xiaomi 18 Pro';
let photoHook = null;
let photoRead = null;
let photoWrite = null;
let photoCalls = 0;
let photoAdapted = 0;
let photoFailures = 0;
let photoOriginalThrows = 0;

function photoString(exif, key) {
  const value = photoRead.call(exif, key);
  if (value === null) return null;
  try { return String(value); }
  finally { if (typeof value.$dispose === 'function') value.$dispose(); }
}

function photoFields(exif) {
  return { Model: photoString(exif, 'Model'), Make: photoString(exif, 'Make'),
    XiaomiProduct: photoString(exif, 'XiaomiProduct') };
}

function photoLogFields(fields) {
  if (fields === null) return null;
  return Object.fromEntries(Object.entries(fields).map(([key, value]) => [key,
    value === null || value === '' || ['Xiaomi', 'Redmi', 'Xiaomi 17 Pro', photoMarketname].includes(value)
      ? value : { redacted: true, length: value.length }]));
}

function photoLog(call, event) {
  if (call <= 20) {
    try { send(Object.assign({ event: 'photo-identity-call', pid: Process.id, call }, event)); }
    catch (_) { /* Diagnostic transport must not alter the original return/exception. */ }
  }
}

function installPhotoIdentity() {
  const thread = Java.use('android.app.ActivityThread').currentActivityThread();
  if (thread === null || thread.mBoundApplication.value === null)
    throw new Error('App binding unavailable; no identity hook installed');
  const info = thread.mBoundApplication.value.appInfo.value;
  const actual = { packageName: String(info.packageName.value), processName: processName(),
    device: String(Java.use('android.os.Build').DEVICE.value),
    versionCode: String(info.longVersionCode.value) };
  checkTarget(actual, false);
  actual.apkSha256 = sha256(String(info.sourceDir.value));
  checkTarget(actual);

  const owner = Java.use('l7.d');
  const exifClass = Java.use('vf.b');
  const method = owner.d.overload('vf.b');
  const read = exifClass.f.overload('java.lang.String');
  const write = exifClass.U.overload('java.lang.String', 'java.lang.String');
  if (method.returnType.className !== 'void' || read.returnType.className !== 'java.lang.String' ||
      write.returnType.className !== 'void') throw new Error('EXIF read/write ABI mismatch');
  photoRead = read;
  photoWrite = write;
  method.implementation = function (exif) {
    const call = ++photoCalls;
    let before = null;
    try { before = photoFields(exif); } catch (_) { /* Keep the original call even if observation fails. */ }
    let result;
    try { result = method.call(owner, exif); }
    catch (error) {
      photoOriginalThrows++;
      photoLog(call, { outcome: 'original-threw', before: photoLogFields(before) });
      throw error; // Same original exception; no adaptation follows.
    }
    if (before === null) {
      photoFailures++;
      photoLog(call, { outcome: 'observation-failed', before: null });
      return result;
    }

    let original = null;
    let after = null;
    const replaceProduct = before.XiaomiProduct === null || before.XiaomiProduct === '';
    try {
      original = photoFields(exif);
      photoWrite.call(exif, 'Model', photoMarketname);
      if (replaceProduct) photoWrite.call(exif, 'XiaomiProduct', photoMarketname);
      after = photoFields(exif);
      if (after.Model !== photoMarketname || after.Make !== original.Make ||
          after.XiaomiProduct !== (replaceProduct ? photoMarketname : original.XiaomiProduct))
        throw new Error('EXIF readback mismatch'); // U() can reject an IFD budget without throwing.
      photoAdapted++;
      photoLog(call, { outcome: 'adapted-in-memory', productPolicy: replaceProduct ? 'filled' : 'preserved',
        before: photoLogFields(before), original: photoLogFields(original), after: photoLogFields(after) });
    } catch (_) {
      photoFailures++;
      let rollbackVerified = false;
      if (original !== null) {
        // ponytail: two original setters have no transaction; best-effort restore + exact readback.
        try {
          photoWrite.call(exif, 'Model', original.Model);
          if (replaceProduct) photoWrite.call(exif, 'XiaomiProduct', original.XiaomiProduct);
          after = photoFields(exif);
          rollbackVerified = after.Model === original.Model && after.Make === original.Make &&
            after.XiaomiProduct === original.XiaomiProduct;
        } catch (_) { after = null; }
      }
      photoLog(call, { outcome: 'adaptation-failed', rollbackVerified,
        before: photoLogFields(before), original: photoLogFields(original), after: photoLogFields(after) });
    }
    return result; // Preserve original void return even if the optional adaptation failed.
  };
  photoHook = method;
  installed = true;
  send({ event: 'photo-identity-installed', pid: Process.id, target: actual,
    model: photoMarketname, productPolicy: 'fill only when empty before original', logLimit: 20,
    scope: 'appendModelMake argument only; output file persistence and V2 data not verified' });
}

rpc.exports = {
  status: () => ({ installed, calls: photoCalls, adapted: photoAdapted, failures: photoFailures,
    originalThrows: photoOriginalThrows, pid: Process.id }),
  restore: () => new Promise((resolve, reject) => Java.perform(() => {
    try {
      if (photoHook !== null) photoHook.implementation = null;
      installed = false;
      resolve({ installed, calls: photoCalls, pid: Process.id });
    } catch (error) { reject(error); }
  }))
};

if (typeof Java === 'undefined' || !Java.available) {
  send({ event: 'photo-identity-rejected', reason: 'Frida Java bridge / ART unavailable' });
} else {
  Java.perform(() => {
    try { installPhotoIdentity(); }
    catch (error) { send({ event: 'photo-identity-rejected', reason: String(error) }); }
  });
}
