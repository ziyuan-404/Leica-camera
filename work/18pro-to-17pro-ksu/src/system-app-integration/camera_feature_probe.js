'use strict';

// Load with build_camera_feature_probe.py: gate helper prefix + this file.
// This last install() declaration replaces the gate probe installer by hoisting;
// it reuses checkTarget/sha256/processName and never installs the O() override.
// ponytail: bounded startup trial, not the full 110-override Pandora capability map.
const sourceHongkong = '쿤쿨쿪쾩쿪쿮쾩쿣쿢쿱쿮쿤쿢쾩쿏쿨쿩쿠쿬쿨쿩쿠';
const sourceCommon = 'ꐵꐹꐻꑸꐻꐿꑸꐲꐳꐠꐿꐵꐳꑸꐵꐹꐻꐻꐹꐸꑸꐕꐹꐻꐻꐹꐸ';
const pandoraExposure = '167:125000:30000000000;180:125000:125000000;164:125000:125000000;169:125000:30000000000';
let cameraFeature = null;
let featureBootConfig = null;
let featureFactoryEntered = false;
let featureFactoryCalls = 0;
const featureHooks = [];
const featureGetterCalls = {};

function isCameraFeature(candidate) {
  if (cameraFeature === null || candidate === null) return false;
  // Frida's wrapper API performs JNI IsSameObject, across local/global refs.
  // Java equals() overload inference rejected the retained wrapper on device.
  if (typeof candidate.$isSameObject !== 'function' || candidate.$h == null || cameraFeature.$h == null)
    throw new Error('Frida JNI object identity API / live handles unavailable');
  return candidate.$isSameObject(cameraFeature);
}

function configField(name) {
  const field = Java.use('ze.b').class.getDeclaredField(name);
  field.setAccessible(true);
  return field;
}

function assertColdFeature() {
  // Reading Pe.b$b.a would initialize its holder and create final Pe.b.e.
  // Reject any already loaded holder conservatively, even if uninitialized.
  if (Java.enumerateLoadedClassesSync().includes('Pe.b$b'))
    throw new Error('late feature injection rejected: Pe.b$b already loaded');
  if (configField('b').get(null) !== null || configField('a').get(null) !== null)
    throw new Error('late feature injection rejected: feature/fallback cache already set');
}

function clearFeatureHooks() {
  for (const method of featureHooks.splice(0).reverse()) method.implementation = null;
  installed = false;
}

function zoomValues(array) {
  if (array === null || String(array.getClass().getName()) !== '[Ljava.lang.Float;')
    throw new Error('zoom array ABI mismatch');
  const ReflectArray = Java.use('java.lang.reflect.Array');
  const Float = Java.use('java.lang.Float');
  return Array.from({ length: ReflectArray.getLength(array) }, (_, index) => {
    const value = ReflectArray.get(array, index);
    const boxed = Java.cast(value, Float);
    try { return Number(boxed.floatValue()); }
    finally { boxed.$dispose(); value.$dispose(); }
  });
}

function sameZoomValues(actual, expected) {
  return actual.length === expected.length &&
    actual.every((value, index) => Math.abs(value - expected[index]) < 0.00001);
}

function putZoomValues(table, key, values) {
  const Float = Java.use('java.lang.Float');
  const ReflectArray = Java.use('java.lang.reflect.Array');
  // newInstance returns an Object wrapper accepted by SparseArray.put(Object).
  // Java.array's JS array facade instead exposes its JNI wrapper through .$w.
  const array = ReflectArray.newInstance(Float.class, values.length);
  try {
    values.forEach((value, index) => {
      const boxed = Float.valueOf(value);
      try { ReflectArray.set(array, index, boxed); }
      finally { boxed.$dispose(); }
    });
    table.put(key, array);
  } finally { array.$dispose(); }
}

function adaptZoomTable(name, table) {
  if (table === null) return table;
  if (name === 'X0') {
    for (const [mode, original, target] of [
      [163, [0.7, 1, 2, 3.2, 6.4], [0.7, 1, 2, 5, 10]],
      [167, [0.7, 1, 3.2], [0.7, 1, 5]]
    ]) {
      const entry = table.get(mode);
      if (entry !== null) {
        try {
          if (sameZoomValues(zoomValues(entry), original)) putZoomValues(table, mode, target);
        } finally { entry.$dispose(); }
      }
    }
  } else {
    const entry = table.get(163);
    if (entry !== null) {
      const inner = Java.cast(entry, Java.use('android.util.SparseArray'));
      const values = inner.get(0);
      try {
        if (values !== null && sameZoomValues(zoomValues(values), [0.7, 1, 2, 3.2, 5, 10, 30, 60, 120])) {
          // Original d1 shares this inner with mode168; clone before replacing key0.
          const cloned = inner.clone();
          const copy = Java.cast(cloned, Java.use('android.util.SparseArray'));
          try {
            putZoomValues(copy, 0, zoomValues(values).filter(value => Math.abs(value - 3.2) >= 0.00001));
            table.put(163, copy);
          } finally { copy.$dispose(); cloned.$dispose(); }
        }
      } finally { if (values !== null) values.$dispose(); inner.$dispose(); entry.$dispose(); }
    }
  }
  return table;
}

function install() {
  const started = Date.now();
  const thread = Java.use('android.app.ActivityThread').currentActivityThread();
  if (thread === null || thread.mBoundApplication.value === null)
    throw new Error('App binding unavailable; no feature changed');
  const info = thread.mBoundApplication.value.appInfo.value;
  const actual = { packageName: String(info.packageName.value), processName: processName(),
    device: String(Java.use('android.os.Build').DEVICE.value),
    versionCode: String(info.longVersionCode.value) };
  checkTarget(actual, false);
  actual.apkSha256 = sha256(String(info.sourceDir.value));
  checkTarget(actual);
  assertColdFeature();

  try {
    const Hongkong = Java.use(sourceHongkong);
    const Common = Java.use(sourceCommon);
    const specs = [
      [Hongkong, 'Z0', 'java.lang.String', 'ultra_tele'],
      [Hongkong, 'Q0', 'java.lang.String', pandoraExposure],
      [Hongkong, 'u0', 'java.lang.String', ''],
      [Hongkong, 'v0', 'java.lang.String', '4:8192x6144'],
      [Hongkong, 'x0', 'java.lang.String', '4:8192x6144'],
      [Hongkong, 'y0', 'java.lang.String', '4:8192x6144'],
      [Common, 'n3', 'boolean', false],
      [Common, 'o3', 'boolean', false],
      [Common, 't1', 'boolean', true]
    ];
    for (const [owner, name, type, value] of specs) {
      const method = owner[name].overload();
      if (method.returnType.className !== type) throw new Error('getter ABI mismatch: ' + name);
      method.implementation = function () {
        if (!isCameraFeature(this)) return method.call(this);
        featureGetterCalls[name] = (featureGetterCalls[name] || 0) + 1;
        if (featureGetterCalls[name] === 1) send({ event: 'feature-getter', pid: Process.id,
          getter: name, original: String(method.call(this)), returned: value });
        return value;
      };
      featureHooks.push(method);
    }
    for (const name of ['X0', 'd1']) {
      const method = Hongkong[name].overload();
      if (method.returnType.className !== 'android.util.SparseArray')
        throw new Error('zoom getter ABI mismatch: ' + name);
      method.implementation = function () {
        // Exact original DEX uses fresh outer tables on every call; keep no wrapper cache.
        const table = method.call(this);
        if (!isCameraFeature(this)) return table;
        featureGetterCalls[name] = (featureGetterCalls[name] || 0) + 1;
        return adaptZoomTable(name, table); // fresh disposable retval, never cameraFeature
      };
      featureHooks.push(method);
    }
    const factory = Java.use('ze.b').h.overload();
    if (factory.returnType.className !== sourceCommon) throw new Error('factory ABI mismatch');
    // Re-check after loading classes, before altering the factory or any cache.
    assertColdFeature();
    factory.implementation = function () {
      // Even a failed first call may publish cache/Pe.b.e before returning.
      featureFactoryEntered = true;
      const existing = configField('b').get(null);
      if (existing !== null && !isCameraFeature(existing))
        throw new Error('factory race: original config appeared; cold restart required');
      if (cameraFeature === null) {
        // Pe.a.c is assigned at the end of <clinit>; reading its lazy here
        // re-enters app initialization. For guarded Pandora the source map has
        // no special Qe.g, so A3.z -> default Qe.g -> Qe.i is exactly this rule.
        const device = String(Java.use('android.os.Build').DEVICE.value);
        if (device !== actual.device) throw new Error('real device changed: ' + device);
        featureBootConfig = Number(Java.use('android.os.SystemProperties')
          .getInt('ro.boot.camera.config', 1));
        if (!Number.isInteger(featureBootConfig)) throw new Error('invalid boot config');
        const name = device + (featureBootConfig === 0 ? '_pro' : featureBootConfig === 2 ? '_pre' : '');
        if (!['pandora', 'pandora_pro', 'pandora_pre'].includes(name))
          throw new Error('unexpected real feature name: ' + name);
        cameraFeature = Java.retain(Hongkong.$new());
        configField('c').set(null, Java.use('java.lang.String').$new(name));
        configField('a').set(null, Java.use('java.lang.Boolean').FALSE.value);
        configField('b').set(null, cameraFeature);
      }
      featureFactoryCalls++;
      if (featureFactoryCalls === 1) send({ event: 'first-feature-factory', pid: Process.id,
        selected: selectedFeature(), retainedDevice: actual.device,
        realBootConfig: featureBootConfig, nameRule: 'Pandora default Qe.g/Qe.i; no Pe.a lazy access',
        anchors: { teleRole: String(cameraFeature.Z0()), exposure: String(cameraFeature.Q0()),
          mainPixel: String(cameraFeature.v0()), role20Pixel: String(cameraFeature.u0()),
          customPixel: Boolean(cameraFeature.n3()), customPixelTitle: Boolean(cameraFeature.o3()),
          photoPixel: Boolean(cameraFeature.t1()), ddfCode: Number(cameraFeature.v()),
          legendGate: Boolean(cameraFeature.c3()), legendAuxGate: Boolean(cameraFeature.b3()) },
        boundary: '50MP and mode163/167 zoom tables; real HAL lens/caps/output sizes not overridden or verified' });
      // Frida owns/disposes object retval wrappers after converting to JNI.
      // Give it a disposable clone; preserve our long-lived identity wrapper.
      return Java.retain(cameraFeature);
    };
    featureHooks.push(factory);
    installed = true;
    send({ event: 'feature-installed', pid: Process.id, target: actual,
      setupMs: Date.now() - started, loader: String(Java.classFactory.loader),
      getters: specs.map(spec => spec[1]).concat(['X0', 'd1']), standalone175Forced: false });
  } catch (error) {
    clearFeatureHooks();
    throw error;
  }
}

rpc.exports = {
  status: () => ({ installed, featureFactoryCalls, getterCalls: featureGetterCalls,
    featureFactoryEntered, selectedClass: cameraFeature === null ? null : sourceHongkong, pid: Process.id }),
  restore: () => new Promise((resolve, reject) => Java.perform(() => {
    try {
      if (featureFactoryEntered)
        throw new Error('config may be held in final Pe.b.e; force-stop/restart required');
      clearFeatureHooks();
      resolve({ installed, featureFactoryCalls, pid: Process.id });
    } catch (error) { reject(error); }
  }))
};

if (typeof Java === 'undefined' || !Java.available) {
  send({ event: 'feature-rejected', reason: 'Frida Java bridge / ART unavailable' });
} else {
  Java.perform(() => {
    try { install(); }
    catch (error) { send({ event: 'feature-rejected', reason: String(error) }); }
  });
}
