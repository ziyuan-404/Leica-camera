'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const gateCode = fs.readFileSync(path.join(__dirname, 'camera_gate_probe.js'), 'utf8');
const marker = "if (typeof Java === 'undefined' || !Java.available) {";
assert.equal(gateCode.split(marker).length, 2);
const code = gateCode.split(marker)[0] + '\n' + fs.readFileSync(path.join(__dirname, 'camera_feature_probe.js'), 'utf8');
const hk = '쿤쿨쿪쾩쿪쿮쾩쿣쿢쿱쿮쿤쿢쾩쿏쿨쿩쿠쿬쿨쿩쿠';
const commonName = 'ꐵꐹꐻꑸꐻꐿꑸꐲꐳꐠꐿꐵꐳꑸꐵꐹꐻꐻꐹꐸꑸꐕꐹꐻꐻꐹꐸ';
const apkHash = 'd378b495e71f6fa416adf3513e6d56acee4c8309371ac837f0bc28c9a0f7fca7';

// Contract mock only: this cannot prove ART hooking, inlining, camera HAL or images.
function trial(options = {}) {
  const events = [], pending = [], handles = {};
  const cache = { a: options.fallback ?? null, b: options.cache ?? null, c: null };
  let gateWrites = 0, hashCalls = 0, peLazyReads = 0, bootReads = 0, identityCalls = 0;
  const bridgeDisposed = [];
  const classes = {};
  function method(owner, name, type, value) {
    const handle = { returnType: { className: type }, implementation: null,
      call: () => typeof value === 'function' ? value() : value };
    handles[name] = handle;
    owner[name] = Object.assign(function () {
      const value = handle.implementation ? handle.implementation.call(this) : handle.call(this);
      if (['h', 'X0', 'd1'].includes(name) && handle.implementation && value !== null) {
        // Actual bridge turns object return into JNI, then owns/disposes retval.
        // The app/another Java call obtains a separate wrapper of that jobject.
        const appView = name === 'h' ? wrapper(value.$h) : tableView(value.$h);
        value.$dispose(); bridgeDisposed.push(value);
        return appView;
      }
      return value;
    }, { overload: () => handle });
  }
  const common = {}, Hongkong = {};
  for (const [name, value] of Object.entries({ n3: true, o3: true, t1: true, c3: true, b3: true }))
    method(common, name, 'boolean', value);
  for (const [name, value] of Object.entries({ Z0: 'tele', Q0: 'old-exposure', u0: '4:8192x6144',
    v0: '4:8192x6144', x0: '4:8192x6144', y0: '4:8192x6144' }))
    method(Hongkong, name, options.badAbi && name === 'Q0' ? 'int' : 'java.lang.String', value);
  method(Hongkong, 'v', 'int', 0xa50001);
  function wrapper(handle = {}) {
    return Object.assign({ $h: handle,
      $dispose() { this.$h = undefined; },
      equals() { throw new Error('equals overload must not be used for wrapper identity'); },
      $isSameObject(other) {
        identityCalls++; assert.ok(this.$h && other.$h); return this.$h === other.$h;
      }, getClass: () => ({ getName: () => hk }) }, common, Hongkong);
  }
  Hongkong.$new = () => wrapper();
  // SparseArray.get exposes Object wrappers. Arrays intentionally have no JS
  // length/index API: production must use reflection and cast each boxed Float.
  function tableView(handle) {
    assert.ok(handle);
    const view = { $h: handle, $dispose() { this.$h = undefined; },
      getClass: () => ({ getName: () => handle.className || ({ sparse: 'android.util.SparseArray',
        array: '[Ljava.lang.Float;', float: 'java.lang.Float' })[handle.kind] }) };
    if (handle.kind === 'float') view.floatValue = () => { assert.ok(view.$h); return handle.value; };
    if (handle.kind === 'sparse') Object.assign(view, {
      get: key => { assert.ok(view.$h); return handle.entries.has(key) ? tableView(handle.entries.get(key)) : null; },
      put: (key, value) => { assert.ok(view.$h && value.$h); handle.entries.set(key, value.$h); },
      clone: () => { assert.ok(view.$h); return tableView({ kind: 'sparse', entries: new Map(handle.entries) }); }
    });
    return view;
  }
  const floatArray = values => tableView({ kind: 'array', elements: values.map(value =>
    ({ kind: 'float', value: Math.fround(value) })) });
  const sparse = entries => tableView({ kind: 'sparse', entries: new Map(entries.map(([key, value]) => [key, value.$h])) });
  method(Hongkong, 'X0', options.badZoomAbi === 'X0' ? 'int' : 'android.util.SparseArray', () => {
    if (options.nullZoom) return null;
    const photo = floatArray(options.photoZoom || [0.7, 1, 2, 3.2, 6.4]);
    if (options.badZoomArray) photo.$h.className = '[I';
    const table = sparse([[163, photo], [167, floatArray([0.7, 1, 3.2])],
      [175, floatArray([0.7, 1, 3.2])], [231, floatArray([0.7, 1, 2, 3.2, 6.4])],
      [999, floatArray([99])]]);
    return table;
  });
  method(Hongkong, 'd1', options.badZoomAbi === 'd1' ? 'int' : 'android.util.SparseArray', () => {
    if (options.nullZoom) return null;
    const shared = sparse([[0, floatArray(options.sliderZoom || [0.7, 1, 2, 3.2, 5, 10, 30, 60, 120])],
      [99, floatArray([77])]]);
    const table = sparse([[163, shared], [168, shared], [167, sparse([[0, floatArray([0.7, 1, 3.2, 5, 10, 32])]])]]);
    return table;
  });
  const Ze = { class: { getDeclaredField: name => ({ setAccessible() {},
    get: () => cache[name], set: (_, value) => { cache[name] = value; } }) } };
  method(Ze, 'h', commonName, null);
  const info = { packageName: { value: 'com.android.camera' }, longVersionCode: { value: '680019600' },
    sourceDir: { value: '/test/source.apk' } };
  Object.assign(classes, { [hk]: Hongkong, [commonName]: common, 'ze.b': Ze,
    // Simulate the observed early null and a field/method name collision.
    // Any Pe.a access is forbidden, including trying Frida's _c alias.
    'Pe.a': { c() { throw new Error('method c is not field c'); }, _c: { value: null } },
    'Pe.b': { O: { overload: () => { gateWrites++; throw new Error('O must not be accessed'); } } },
    'android.app.ActivityThread': { currentActivityThread: () => ({ mBoundApplication: { value:
      { appInfo: { value: info } } } }) },
    'android.os.Build': { DEVICE: { value: options.device || 'pandora' } },
    'android.os.SystemProperties': { getInt: (key, fallback) => {
      assert.equal(key, 'ro.boot.camera.config'); assert.equal(fallback, 1);
      bootReads++; return options.bootConfig ?? fallback;
    } },
    'java.lang.String': { $new: value => value }, 'java.lang.Boolean': { FALSE: { value: false } },
    'android.util.SparseArray': {},
    'java.lang.Float': { class: 'mock Float.class',
      valueOf: value => tableView({ kind: 'float', value: Math.fround(value) }) },
    'java.lang.reflect.Array': {
      getLength: array => { assert.equal(array.$h.kind, 'array'); return array.$h.elements.length; },
      get: (array, index) => { assert.equal(array.$h.kind, 'array'); return tableView(array.$h.elements[index]); },
      newInstance: (cls, length) => { assert.equal(cls, classes['java.lang.Float'].class);
        return tableView({ kind: 'array', elements: new Array(length) }); },
      set: (array, index, value) => { assert.equal(array.$h.kind, 'array'); assert.ok(value.$h);
        assert.equal(value.$h.kind, 'float'); array.$h.elements[index] = value.$h; }
    },
    'java.security.MessageDigest': { getInstance: () => ({ update() {}, digest: () => {
      hashCalls++;
      return Array.from(Buffer.from(options.badHash ? '00'.repeat(32) : apkHash, 'hex'));
    } }) }, 'java.io.FileInputStream': { $new: () => ({ read: () => -1, close() {} }) }
  });
  const context = vm.createContext({ send: event => events.push(event), rpc: { exports: {} },
    Process: { id: 42 }, File: { readAllBytes: () => Uint8Array.from(Buffer.from(options.cmdline ?? 'com.android.camera\0x\0')).buffer },
    Java: { available: true, classFactory: { loader: 'mock-App' },
      perform: callback => options.immediate ? callback() : pending.push(callback),
      enumerateLoadedClassesSync: () => options.holderLoaded ? ['Pe.b$b'] : [],
      retain: value => wrapper(value.$h), array: (type, values) => {
        if (type !== 'java.lang.Float') return values;
        const facade = Array.from(values, value => tableView(value.$h));
        facade.$w = tableView({ kind: 'array', elements: Array.from(values, value => value.$h) });
        facade.$dispose = () => { facade.forEach(value => value.$dispose()); facade.$w.$dispose(); };
        return facade; // actual object-array facade has no .$h for Object parameters
      },
      cast: (value, cls) => {
        assert.ok(value.$h);
        assert.equal(value.$h.kind, cls === classes['java.lang.Float'] ? 'float' : 'sparse');
        return tableView(value.$h);
      },
      use: name => {
        if (name === 'Pe.a') { peLazyReads++; throw new Error('early Pe.a lazy must not be accessed'); }
        if (!(name in classes)) throw new Error('unexpected mock class: ' + name); return classes[name];
      }
    }
  });
  vm.runInContext(code, context, { filename: 'combined-camera-feature-probe.js' });
  if (!options.immediate) pending.shift()();
  return { context, events, pending, handles, cache, Hongkong, Ze,
    gateWrites: () => gateWrites, hashCalls: () => hashCalls,
    peLazyReads: () => peLazyReads, bootReads: () => bootReads,
    wrapper, bridgeDisposed, identityCalls: () => identityCalls };
}

const zoomNumbers = array => Array.from(array.$h.elements, value => value.value);
const near = (actual, expected) => {
  assert.equal(actual.length, expected.length);
  actual.forEach((value, index) => assert.ok(Math.abs(value - expected[index]) < 0.00001));
};

async function main() {
  for (const immediate of [false, true]) {
    const good = trial({ immediate });
    assert.equal(good.events[0].event, 'feature-installed');
    assert.equal(good.gateWrites(), 0);
    assert.equal(good.hashCalls(), 1);
    const selected = good.Ze.h();
    assert.notEqual(good.cache.b, selected);
    assert.equal(good.cache.b.$isSameObject(selected), true);
    assert.equal(good.bridgeDisposed.length, 1);
    assert.equal(good.bridgeDisposed[0].$h, undefined);
    assert.ok(good.cache.b.$h); // long-lived retained wrapper is never returned
    assert.equal(good.cache.a, false);
    assert.equal(good.cache.c, 'pandora');
    assert.equal(good.peLazyReads(), 0);
    assert.equal(good.bootReads(), 1);
    assert.equal(good.Ze.h().$isSameObject(selected), true);
    assert.equal(selected.Z0(), 'ultra_tele');
    assert.equal(selected.n3(), false);
    assert.equal(selected.t1(), true);
    assert.equal(selected.u0(), '');
    const other = good.Hongkong.$new();
    assert.equal(other.Z0(), 'tele');
    assert.equal(other.n3(), true);
    const anotherView = good.wrapper(selected.$h);
    assert.notEqual(anotherView, selected);
    assert.equal(anotherView.Z0(), 'ultra_tele');
    assert.equal(anotherView.n3(), false);
    good.cache.b = anotherView;
    assert.equal(good.Ze.h().$isSameObject(selected), true); // reflection may return another wrapper
    assert.equal(good.bridgeDisposed.length, 3);
    assert.ok(good.cache.b.$h);
    assert.ok(good.identityCalls() >= 4);
    const anchor = good.events.find(event => event.event === 'first-feature-factory');
    assert.equal(anchor.anchors.mainPixel, '4:8192x6144');
    assert.equal(anchor.anchors.ddfCode, 0xa50001);
    assert.equal(anchor.selected.fallback, 'false');
    assert.equal(anchor.realBootConfig, 1);
    const firstTable = selected.X0(), secondTable = selected.X0();
    assert.notEqual(firstTable.$h, secondTable.$h);
    near(zoomNumbers(firstTable.get(163)), [0.7, 1, 2, 5, 10]);
    near(zoomNumbers(firstTable.get(167)), [0.7, 1, 5]);
    near(zoomNumbers(firstTable.get(175)), [0.7, 1, 3.2]);
    near(zoomNumbers(firstTable.get(231)), [0.7, 1, 2, 3.2, 6.4]);
    near(zoomNumbers(firstTable.get(999)), [99]);
    assert.deepEqual(Array.from(firstTable.$h.entries.keys()), [163, 167, 175, 231, 999]);
    assert.ok(firstTable.$h && secondTable.$h);
    assert.equal(good.bridgeDisposed.at(-1).$h, undefined);
    near(zoomNumbers(other.X0().get(163)), [0.7, 1, 2, 3.2, 6.4]);
    const slider = selected.d1(), photoInner = slider.get(163), otherInner = slider.get(168);
    assert.notEqual(photoInner.$h, otherInner.$h); // original shares 163/168; only 163 is cloned
    near(zoomNumbers(photoInner.get(0)), [0.7, 1, 2, 5, 10, 30, 60, 120]);
    near(zoomNumbers(otherInner.get(0)), [0.7, 1, 2, 3.2, 5, 10, 30, 60, 120]);
    near(zoomNumbers(photoInner.get(99)), [77]);
    near(zoomNumbers(slider.get(167).get(0)), [0.7, 1, 3.2, 5, 10, 32]);
    assert.equal(zoomNumbers(photoInner.get(0)).filter(value => value === 5).length, 1);
    assert.deepEqual(Array.from(slider.$h.entries.keys()), [163, 168, 167]);
    assert.notEqual(slider.$h, selected.d1().$h);
    assert.notEqual(other.d1().get(163).$h, other.d1().get(168).$h); // separate calls are fresh
    const untouchedSlider = other.d1();
    assert.equal(untouchedSlider.get(163).$h, untouchedSlider.get(168).$h);
    near(zoomNumbers(untouchedSlider.get(163).get(0)), [0.7, 1, 2, 3.2, 5, 10, 30, 60, 120]);
    const restore = good.context.rpc.exports.restore();
    if (!immediate) good.pending.shift()();
    await assert.rejects(restore, /final Pe.b.e/);
  }
  for (const options of [{ holderLoaded: true }, { cache: {} }, { fallback: true },
    { badHash: true }, { badAbi: true }, { badZoomAbi: 'X0' }, { badZoomAbi: 'd1' }, { device: 'hongkong' },
    { cmdline: '\0com.android.camera' }, { cmdline: 'com.android.camera' },
    { cmdline: 'com.android.camera:remote\0' }, { cmdline: 'x'.repeat(257) + '\0' }]) {
    const bad = trial(options);
    assert.equal(bad.events[0].event, 'feature-rejected');
    assert.equal(bad.cache.b, options.cache || null);
    assert.equal(bad.gateWrites(), 0);
    assert.ok(Object.values(bad.handles).every(method => method.implementation === null));
  }
  for (const [bootConfig, name] of [[0, 'pandora_pro'], [2, 'pandora_pre'],
    [1, 'pandora'], [3, 'pandora'], [-1, 'pandora']]) {
    const boot = trial({ bootConfig });
    boot.Ze.h();
    assert.equal(boot.cache.c, name);
    assert.equal(boot.bootReads(), 1);
    assert.equal(boot.peLazyReads(), 0);
    assert.equal(boot.events.find(e => e.event === 'first-feature-factory').realBootConfig, bootConfig);
  }
  const race = trial();
  race.cache.b = race.Hongkong.$new();
  assert.throws(() => race.Ze.h(), /factory race/);
  const failedFactory = trial({ bootConfig: 'invalid' });
  assert.throws(() => failedFactory.Ze.h(), /invalid boot config/);
  assert.equal(failedFactory.context.rpc.exports.status().featureFactoryCalls, 0);
  assert.equal(failedFactory.context.rpc.exports.status().featureFactoryEntered, true);
  const failedRestore = failedFactory.context.rpc.exports.restore();
  failedFactory.pending.shift()();
  await assert.rejects(failedRestore, /final Pe.b.e/);
  const unavailable = trial();
  unavailable.Ze.h();
  const missingApi = unavailable.wrapper();
  missingApi.$isSameObject = undefined;
  assert.throws(() => missingApi.Z0(), /identity API/);
  const disposed = unavailable.wrapper();
  disposed.$h = undefined;
  assert.throws(() => disposed.Z0(), /live handles unavailable/);
  for (const photoZoom of [[0.7, 1, 2, 5, 10], [0.7, 1, 2, 3.2, 6.4, 20]]) {
    const unknown = trial({ photoZoom });
    near(zoomNumbers(unknown.Ze.h().X0().get(163)), photoZoom);
  }
  const unknownSlider = trial({ sliderZoom: [0.7, 1, 2, 3.2, 5, 10, 30, 60, 120, 200] });
  const table = unknownSlider.Ze.h().d1();
  assert.equal(table.get(163).$h, table.get(168).$h);
  near(zoomNumbers(table.get(163).get(0)), [0.7, 1, 2, 3.2, 5, 10, 30, 60, 120, 200]);
  const badArray = trial({ badZoomArray: true });
  assert.throws(() => badArray.Ze.h().X0(), /zoom array ABI mismatch/);
  const nullTable = trial({ nullZoom: true });
  const nullSelected = nullTable.Ze.h();
  assert.equal(nullSelected.X0(), null);
  assert.equal(nullSelected.d1(), null);
  const untouched = trial();
  const restore = untouched.context.rpc.exports.restore();
  untouched.pending.shift()();
  assert.equal((await restore).installed, false);
  assert.ok(Object.values(untouched.handles).every(method => method.implementation === null));
  console.log('PASS: cold factory/cache, hash, no O hook, retained factory clone, JNI identity, ABI/race/late/restore guards; fresh X0 163/167 only, d1 163/key0 with shared168 clone, one5, other modes/metadata preserved, distinct receiver, unknown shapes unchanged, reflection Float[] ABI, disposable fresh return, null table, no HAL/Y0 override');
}
main().catch(error => { console.error(error); process.exitCode = 1; });
