'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const crypto = require('node:crypto');
const source = __dirname;
const gate = fs.readFileSync(path.join(source, 'camera_gate_probe.js'), 'utf8');
assert.equal(crypto.createHash('sha256').update(gate).digest('hex'),
  'd4275be55845ff600cb3a302e9215f83ffbc30595f1e5f23ac5da17709b5710d');
const code = gate.split('function install() {')[0] + '\n' + fs.readFileSync(path.join(source, 'photo_identity_probe.js'), 'utf8');
const apkSha = 'd378b495e71f6fa416adf3513e6d56acee4c8309371ac837f0bc28c9a0f7fca7';

// Mock contract only: no ART, actual setter IFD budget, camera capture or saved-file guarantee.
function trial(options = {}) {
  const events = [], pending = [], readWrappers = [], writes = [];
  let originalCalls = 0, hashCalls = 0, reads = 0, originalReached = false;
  const fields = { Model: 'input-model', Make: 'input-make', XiaomiProduct: options.product ?? null,
    MakerNote: 'untouched-note', XMP: 'untouched-xmp', Tail: 'untouched-tail' };
  const appHandle = {};
  const exif = { $h: appHandle, $dispose() { this.$h = undefined; } };
  const owner = {}, exifClass = {};
  const method = { returnType: { className: options.badAbi === 'method' ? 'int' : 'void' }, implementation: null,
    call: (receiver, arg) => {
      assert.equal(receiver, owner); assert.equal(arg, exif); assert.ok(arg.$h);
      originalCalls++; originalReached = true;
      if (options.originalError) throw options.originalError;
      fields.Model = 'Xiaomi 17 Pro'; fields.Make = 'Xiaomi';
      if (fields.XiaomiProduct === null || fields.XiaomiProduct === '') fields.XiaomiProduct = 'Xiaomi 17 Pro';
      return undefined;
    } };
  owner.d = { overload: (...args) => { assert.deepEqual(args, ['vf.b']); return method; } };
  const read = { returnType: { className: options.badAbi === 'read' ? 'int' : 'java.lang.String' },
    call: (receiver, key) => {
      assert.equal(receiver, exif); assert.ok(receiver.$h); reads++;
      if (options.beforeReadFailure && !originalReached) throw new Error('observe failure');
      const value = fields[key];
      if (value === null || options.primitiveString) return value;
      const wrapper = { $h: {}, toString() { assert.ok(this.$h); return value; },
        $dispose() { assert.ok(this.$h); this.$h = undefined; } };
      readWrappers.push(wrapper); return wrapper;
    } };
  exifClass.f = { overload: (...args) => { assert.deepEqual(args, ['java.lang.String']); return read; } };
  const write = { returnType: { className: options.badAbi === 'write' ? 'boolean' : 'void' },
    call: (receiver, key, value) => {
      assert.equal(receiver, exif); assert.ok(receiver.$h); assert.ok(['Model', 'XiaomiProduct'].includes(key));
      assert.ok(value === null || typeof value === 'string'); writes.push({ key, value });
      if (value === 'Xiaomi 18 Pro' && key === options.throwWrite) throw new Error('write failure');
      if ((value === 'Xiaomi 18 Pro' && key === options.ignoreWrite) ||
          (options.rollbackFailure && value === 'Xiaomi 17 Pro')) return; // Silent IFD-budget rejection.
      fields[key] = value;
    } };
  exifClass.U = { overload: (...args) => { assert.deepEqual(args, ['java.lang.String', 'java.lang.String']); return write; } };
  const info = { packageName: { value: options.packageName || 'com.android.camera' },
    longVersionCode: { value: options.versionCode || '680019600' }, sourceDir: { value: '/only/source.apk' } };
  const classes = { 'android.app.ActivityThread': { currentActivityThread: () => ({ mBoundApplication:
    { value: options.bindingMissing ? null : { appInfo: { value: info } } } }) },
    'android.os.Build': { DEVICE: { value: options.device || 'pandora' } }, 'l7.d': owner, 'vf.b': exifClass };
  const context = vm.createContext({ send: event => {
    if (options.sendFailure && event.event === 'photo-identity-call') throw new Error('transport failure');
    events.push(event);
  }, rpc: { exports: {} }, Process: { id: 42 },
    File: { readAllBytes: file => {
      assert.equal(file, '/proc/self/cmdline');
      return Uint8Array.from(Buffer.from(options.cmdline ?? 'com.android.camera\0args\0')).buffer;
    } }, Java: { available: true, perform: callback => pending.push(callback), use: name => {
      // No Pe.h, O(), feature factory, Build.MODEL, Account, old photo or global property access.
      if (!(name in classes)) throw new Error('unexpected class ' + name); return classes[name];
    } } });
  vm.runInContext(code, context);
  context.sha256 = file => { assert.equal(file, '/only/source.apk'); hashCalls++; return options.badHash ? 'wrong' : apkSha; };
  pending.shift()();
  function call() {
    assert.ok(exif.$h); let result;
    try { result = method.implementation ? method.implementation(exif) : method.call(owner, exif); }
    finally { assert.ok(exif.$h); } // No input-wrapper ownership transfer or persistent Java reference.
    return result;
  }
  return { events, pending, context, fields, exif, method, writes, readWrappers, call,
    originalCalls: () => originalCalls, hashCalls: () => hashCalls, reads: () => reads };
}

async function main() {
  for (const product of [null, '', 'Xiaomi 18 Pro', 'Xiaomi 17 Pro', 'private-personal-value']) {
    for (const primitiveString of [false, true]) {
      const t = trial({ product, primitiveString });
      assert.equal(t.events[0].event, 'photo-identity-installed');
      assert.equal(t.call(), undefined); assert.equal(t.originalCalls(), 1); assert.equal(t.hashCalls(), 1);
      assert.equal(t.fields.Model, 'Xiaomi 18 Pro'); assert.equal(t.fields.Make, 'Xiaomi');
      assert.equal(t.fields.XiaomiProduct, product === null || product === '' ? 'Xiaomi 18 Pro' : product);
      assert.equal(t.fields.MakerNote, 'untouched-note'); assert.equal(t.fields.XMP, 'untouched-xmp');
      assert.equal(t.fields.Tail, 'untouched-tail'); assert.ok(t.readWrappers.every(value => value.$h === undefined));
      assert.equal(t.events.at(-1).outcome, 'adapted-in-memory');
      assert.ok(!JSON.stringify(t.events).includes('private-personal-value'));
      const restoring = t.context.rpc.exports.restore(); t.pending.shift()();
      assert.equal((await restoring).installed, false); assert.equal(t.method.implementation, null);
      assert.equal(t.fields.Model, 'Xiaomi 18 Pro'); // Restore unhooks, never retroactively rewrites fields/files.
      t.exif.$dispose(); assert.equal(t.exif.$h, undefined);
    }
  }
  const e = new Error('original exception');
  for (const sendFailure of [false, true]) {
    const t = trial({ originalError: e, sendFailure });
    assert.throws(t.call, error => error === e); assert.equal(t.originalCalls(), 1);
    assert.equal(t.writes.length, 0); assert.equal(t.context.rpc.exports.status().originalThrows, 1);
  }
  const observe = trial({ beforeReadFailure: true }); observe.call();
  assert.equal(observe.originalCalls(), 1); assert.equal(observe.writes.length, 0);
  assert.equal(observe.fields.Model, 'Xiaomi 17 Pro'); assert.equal(observe.events.at(-1).outcome, 'observation-failed');
  for (const options of [{ throwWrite: 'Model' }, { throwWrite: 'XiaomiProduct' },
    { ignoreWrite: 'Model' }, { ignoreWrite: 'XiaomiProduct' }]) {
    const t = trial(options); assert.equal(t.call(), undefined); assert.equal(t.originalCalls(), 1);
    assert.equal(t.fields.Model, 'Xiaomi 17 Pro'); assert.equal(t.fields.XiaomiProduct, 'Xiaomi 17 Pro');
    assert.equal(t.events.at(-1).outcome, 'adaptation-failed'); assert.equal(t.events.at(-1).rollbackVerified, true);
    assert.equal(t.context.rpc.exports.status().adapted, 0);
  }
  const partial = trial({ ignoreWrite: 'XiaomiProduct', rollbackFailure: true }); partial.call();
  assert.equal(partial.events.at(-1).outcome, 'adaptation-failed');
  assert.equal(partial.events.at(-1).rollbackVerified, false); assert.equal(partial.context.rpc.exports.status().adapted, 0);
  const logging = trial({ sendFailure: true }); assert.equal(logging.call(), undefined);
  assert.equal(logging.context.rpc.exports.status().adapted, 1);
  const limit = trial(); for (let i = 0; i < 25; i++) limit.call();
  assert.equal(limit.events.filter(event => event.event === 'photo-identity-call').length, 20);
  assert.equal(limit.originalCalls(), 25);
  for (const options of [{ packageName: 'other' }, { device: 'hongkong' }, { versionCode: '1' },
    { cmdline: 'com.android.camera:other\0' }, { cmdline: 'com.android.camera' }, { cmdline: '\0' },
    { badHash: true }, { bindingMissing: true }, { badAbi: 'method' }, { badAbi: 'read' }, { badAbi: 'write' }]) {
    const t = trial(options); assert.equal(t.events[0].event, 'photo-identity-rejected');
    assert.equal(t.method.implementation, null); assert.equal(t.originalCalls(), 0); assert.equal(t.writes.length, 0);
  }
  console.log('PASS: exact guards/NUL, original once/exception, EXIF policy/readback/rollback, strings/disposal, 20 redacted logs, restore');
}
main().catch(error => { console.error(error); process.exitCode = 1; });
