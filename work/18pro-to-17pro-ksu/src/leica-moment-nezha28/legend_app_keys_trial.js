'use strict';
// App-side characteristic cache compatibility; request values stay untouched.
const legendTag = 2177564695;
const legendName = 'com.xiaomi.sessionparams.legendMode';
function appendTag(values, tag) {
 const signed = tag | 0;
 const result = Array.from(values, value => value | 0);
 if (!result.includes(signed)) result.push(signed);
 return result;
}
const original = [1, -2117402601];
if (JSON.stringify(appendTag([1], legendTag)) !== '[1,-2117402601]' ||
    JSON.stringify(appendTag(original, legendTag)) !== '[1,-2117402601]' ||
    JSON.stringify(appendTag([1, legendTag], legendTag)) !== '[1,-2117402601]' ||
    JSON.stringify(original) !== '[1,-2117402601]' ||
    appendTag(original, legendTag) === original) throw new Error('Tag append check');
function appendName(names, name) { return names.includes(name) ? names.slice() : names.concat(name); }
const originalNames = ['other'];
if (appendName(originalNames, legendName).length !== 2 ||
    appendName([legendName], legendName).length !== 1 ||
    originalNames.length !== 1) throw new Error('Key name append check');
if (appendTag([1, 7], legendTag).sort((a, b) => a - b)[0] !== -2117402601) throw new Error('Signed tag sort check');

const methods = [];
let calls = 0, changed = 0, sessionCalls = 0, sessionChanged = 0;
let active = true, cacheSeen = 0, cachePatched = 0, cacheErrors = 0;
let cacheField = null, cacheMapField = null, cacheMapClass = null;
const cacheEdits = [];
function supportCache(instance) { return Java.cast(cacheMapField.get(instance), cacheMapClass); }
const seen = new Set();
Java.perform(() => {
 const app = Java.use('android.app.ActivityThread').currentApplication();
 if (app === null) throw new Error('Camera application unavailable');
 const version = app.getPackageManager().getPackageInfo('com.android.camera', 0).getLongVersionCode().toString();
 if (version !== '660005705') throw new Error('Unexpected Camera version ' + version);
 const names = new Set(['android.request.availableSessionKeys', 'android.request.availableRequestKeys']);
 const characteristics = Java.use('android.hardware.camera2.CameraCharacteristics');
 const reflectArray = Java.use('java.lang.reflect.Array');
 function readInts(value) {
  const length = reflectArray.getLength(value), values = [];
  if (length < 0 || length > 4096) throw new Error('Characteristic tag array bound');
  for (let i = 0; i < length; i++) values.push(reflectArray.getInt(value, i));
  return values;
 }
 const method = characteristics.get.overload('android.hardware.camera2.CameraCharacteristics$Key');
 methods.push(method);
 method.implementation = function (key) {
  const value = method.call(this, key);
  const name = String(key.getName());
  if (!names.has(name)) return value;
  calls++;
  if (value === null) {
   if (!seen.has(name + ':null')) { seen.add(name + ':null'); send({event:'legend-app-keys-null', name}); }
   return value;
  }
  const before = readInts(value);
  const after = appendTag(before, legendTag);
  if (after.length === before.length) return value;
  changed++;
  if (!seen.has(name)) { seen.add(name); send({event:'legend-app-keys-added', name, oldCount:before.length, newCount:after.length, tag:legendTag, signedTag:legendTag | 0}); }
  return Java.array('int', after);
 };
 const requestKey = Java.use('android.hardware.camera2.CaptureRequest$Key');
 const byteClass = Java.use('java.lang.Byte').class;
 const arrayList = Java.use('java.util.ArrayList');
 const sessionMethod = characteristics.getAvailableSessionKeys.overload();
 methods.push(sessionMethod);
 sessionMethod.implementation = function () {
  const value = sessionMethod.call(this);
  sessionCalls++;
  if (value === null) return value;
  const count = value.size(), keyNames = [];
  if (count < 0 || count > 4096) throw new Error('Session key list bound');
  for (let i = 0; i < count; i++) keyNames.push(String(Java.cast(value.get(i), requestKey).getName()));
  if (appendName(keyNames, legendName).length === count) return value;
  const result = arrayList.$new(value);
  result.add(requestKey.$new(legendName, byteClass));
  sessionChanged++;
  if (!seen.has('sessionList')) { seen.add('sessionList'); send({event:'legend-app-session-key-added', name:legendName, oldCount:count, newCount:result.size()}); }
  return result;
 };
 // Nezha.28 j9.e: final i:[I from REQUEST_AVAILABLE_SESSION_KEYS (ctor 2207),
 // w0 uses signed Arrays.binarySearch and caches its result in j by key name.
 const capabilities = Java.use('j9.e');
 cacheField = capabilities.class.getDeclaredField('i');
 if (String(cacheField.getType().getName()) !== '[I') throw new Error('Unexpected session cache field type');
 cacheField.setAccessible(true);
 cacheMapField = capabilities.class.getDeclaredField('j');
 if (String(cacheMapField.getType().getName()) !== 'java.util.concurrent.ConcurrentHashMap') throw new Error('Unexpected support cache field type');
 cacheMapField.setAccessible(true);
 cacheMapClass = Java.use('java.util.concurrent.ConcurrentHashMap');
 const arrays = Java.use('java.util.Arrays');
 Java.choose('j9.e', {
  onMatch(instance) {
   if (!active) return;
   cacheSeen++;
   try {
    const originalArray = cacheField.get(instance);
    if (originalArray === null) return;
    const before = readInts(originalArray), after = appendTag(before, legendTag);
    const cache = supportCache(instance);
    const hadCached = cache.containsKey(legendName), prior = hadCached ? cache.get(legendName) : null;
    if (after.length === before.length && !hadCached) return;
    const edit = {instance:Java.retain(instance), originalArray:Java.retain(originalArray),
                  hadCached, prior:prior === null ? null : Java.retain(prior)};
    cacheEdits.push(edit);
    if (after.length !== before.length) {
     const replacement = Java.array('int', after);
     arrays.sort.overload('[I').call(arrays, replacement);
     cacheField.set(instance, replacement);
    }
    // Invalidate only this key's previously cached support result.
    if (hadCached) cache.remove(legendName);
    cachePatched++;
    send({event:'legend-app-session-cache-added', name:legendName, oldCount:before.length,
          newCount:after.length, signedTag:legendTag | 0, invalidatedCached:hadCached,
          priorCached:prior === null ? null : String(prior)});
   } catch (error) {cacheErrors++; send({event:'legend-app-session-cache-error', error:String(error)});}
  },
  onComplete() {send({event:'legend-app-session-cache-complete', cacheSeen, cachePatched, cacheErrors});}
 });
 send({event:'legend-app-keys-ready', version, tag:legendTag, signedTag:legendTag | 0});
});
rpc.exports = {stop() {
 active = false;
 const restoreErrors = [];
 Java.performNow(() => {
  for (const method of methods) method.implementation = null;
  methods.length = 0;
  for (const edit of cacheEdits) {
   try {
    cacheField.set(edit.instance, edit.originalArray);
    const cache = supportCache(edit.instance);
    if (edit.hadCached) cache.put(legendName, edit.prior); else cache.remove(legendName);
   } catch (error) {restoreErrors.push(String(error));}
   edit.instance.$dispose(); edit.originalArray.$dispose();
   if (edit.prior !== null) edit.prior.$dispose();
  }
  cacheEdits.length = 0;
 });
 return {calls, changed, sessionCalls, sessionChanged, cacheSeen, cachePatched, cacheErrors,
         restored:restoreErrors.length === 0, restoreErrors};
}};
