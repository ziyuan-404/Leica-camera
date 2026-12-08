'use strict';
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
const events = [];
const methods = [];
let failSend = false;
let badAbi = false;
const context = {installed: false, checkTarget: actual => {assert.equal(actual.packageName, 'com.android.camera');},
  processName: () => 'com.android.camera', sha256: () => 'mock',
  Process: {id: 123}, rpc: {exports: {}}, send: event => { if (failSend) throw Error('send'); events.push(event); },
  Java: {available: true, perform: fn => fn(), cast: value => value, use: cls => {
    if (cls === 'android.app.ActivityThread') return {currentActivityThread: () => ({mBoundApplication: {value: {appInfo: {value: {
      packageName: {value: 'com.android.camera'}, longVersionCode: {value: '680019600'}, sourceDir: {value: '/mock.apk'}
    }}}}})};
    if (cls === 'android.os.Build') return {DEVICE: {value: 'pandora'}};
    return new Proxy({}, {get: (_, name) => ({overload: () => {
    const method = {implementation: null, returnType: {className: badAbi ? 'bad' :
      ({onHalCallback: 'java.lang.String', getParallelTaskData: 'Sh.t'})[name] || 'void'}};
    methods.push(method); return method;
  }})}); }}};
vm.createContext(context);
vm.runInContext(fs.readFileSync(__dirname + '/full_image_observer.js', 'utf8'), context);
assert.equal(context.rpc.exports.status().hooks, 5);
const data = {getMetadataValueOf: () => 'IMG_20261006_123456.jpg',
  getPictureName: () => 'IMG_20261006_123456.jpg', getFrameNumber: () => 99,
  isHeifCapture: () => false, getImages: () => '[format=256]'};
let calls = 0;
const result = {};
const original = {call: () => { calls++; return result; }};
assert.strictEqual(context.fullDelegate(original, {}, [data], 'hal'), result);
assert.equal(calls, 1);
failSend = true;
assert.strictEqual(context.fullDelegate(original, {}, [data], 'hal'), result);
assert.equal(calls, 2);
assert.strictEqual(context.fullRequestDelegate(original, {}, [{}, {b: () => 'other'}]), result);
assert.equal(calls, 3);
assert.strictEqual(context.fullRequestDelegate(original, {}, [{get: () => {throw Error('readback');}},
  {b: () => 'com.xiaomi.mivi2.renderType', a: () => ({$dispose() {}})}]), result);
assert.equal(calls, 4);
failSend = false;
context.fullRequestDelegate(original, {}, [{get: () => ({toString: () => '512', $dispose() {}})},
  {b: () => 'com.xiaomi.mivi2.renderType', a: () => ({$dispose() {}})}]);
assert(events.some(e => e.event === 'request-readback' && e.present && e.value === '512'));
assert.equal(calls, 5);
context.fullRequestDelegate(original, {}, [{get: () => ({toString: () => '2', $dispose() {}})},
  {b: () => 'com.xiaomi.sessionparams.stylizationType', a: () => ({$dispose() {}})}]);
assert(events.some(e => e.key === 'com.xiaomi.sessionparams.stylizationType' && e.value === '2'));
context.fullRecord('hal', 'enter', [{...data, getMetadataValueOf: () => 'IMG_20261006_123456.HEIC'}]);
assert(events.some(e => e.name?.endsWith('.HEIC') && e.isHeifCapture === false && e.images === '[format=256]'));
for (const name of ['IMG_20261006_123456.jpg', 'IMG_20261006_123456.HEIC',
  'IMG_20261008_123456.jpg', 'IMG_20261008_123456.HEIC']) {
  const named = {...data, getMetadataValueOf: () => name, getPictureName: () => name};
  for (const stage of ['hal', 'task']) {
    const before = events.length;
    context.fullRecord(stage, 'enter', [named]);
    assert.equal(events.length, before + 1, 'normal filename rejected: ' + name + '/' + stage);
    assert.equal(events[events.length - 1].name, name);
  }
}
for (const name of ['IMG_2026100_123456.jpg', 'IMG_202610088_123456.jpg',
  'IMG_20261008_12345.jpg', 'IMG_20261008_1234567.jpg', 'IMG_2026100a_123456.jpg',
  'IMG_20261008_12345a.jpg', '/IMG_20261008_123456.jpg', '../IMG_20261008_123456.jpg',
  'IMG_20261008_123456.jpg/other', 'prefixIMG_20261008_123456.jpg',
  'IMG_20261008_123456.jpg.bak', 'IMG_20261008_123456.JPG', 'IMG_20261008_123456.heic',
  'IMG_20261008_123456.jpeg', 'IMG_20261008_123456.png', 'IMG_20261008_123456',
  'IMG_20261008__123456.jpg', 'IMG_20261008_123456.jpg ', 'IMG_20261008_123456.HEIC\0']) {
  const named = {...data, getMetadataValueOf: () => name, getPictureName: () => name};
  const before = events.length;
  for (const stage of ['hal', 'task']) context.fullRecord(stage, 'enter', [named]);
  assert.equal(events.length, before, 'invalid filename accepted: ' + JSON.stringify(name));
}
failSend = false;
const error = Error('original');
assert.throws(() => context.fullDelegate({call: () => {throw error;}}, {}, [data], 'task'), e => e === error);
assert.throws(() => context.fullRequestDelegate({call: () => {throw error;}}, {}, []), e => e === error);
context.fullDelegate({call: () => null}, {}, [data], 'task');
assert(events.some(e => e.stage === 'task' && e.phase === 'return' && e.taskNull));
const count = events.length;
context.fullRecord('hal', 'enter', [{getMetadataValueOf: () => 'private.jpg'}]);
assert.equal(events.length, count);
for (let i = 0; i < 200; i++) context.fullRecord('finish', 'return', [data]);
assert.equal(events.filter(e => e.stage === 'finish').length, 128);
context.fullRestore();
assert(methods.every(m => m.implementation === null));
assert.equal(context.rpc.exports.status().hooks, 0);
badAbi = true;
assert.throws(() => context.installFullObserver(), /ABI/);
assert.equal(context.rpc.exports.status().hooks, 0);
console.log('PASS: original once, return/exception preserved, logging failure isolated, filename/limit guards, restore and ABI rejection');
