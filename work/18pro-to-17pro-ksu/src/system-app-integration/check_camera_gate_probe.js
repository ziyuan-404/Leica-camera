'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const code = fs.readFileSync(path.join(__dirname, 'camera_gate_probe.js'), 'utf8');
const sha = 'd378b495e71f6fa416adf3513e6d56acee4c8309371ac837f0bc28c9a0f7fca7';

// Local contract check; mocked Java does not test Frida/ART injection or its hash API.
function trial(change = {}) {
  const events = [], pending = [];
  const data = Object.assign({ packageName: 'com.android.camera', device: 'pandora',
    versionCode: '680019600', processName: 'com.android.camera', apkSha256: sha }, change);
  let originalCalls = 0;
  let hashCalls = 0;
  const gate = { call: () => { originalCalls++; return true; }, implementation: null };
  const info = Object.fromEntries(Object.entries({ packageName: data.packageName,
    longVersionCode: data.versionCode, sourceDir: '/data/app/example/base.apk' })
    .map(([name, value]) => [name, { value }]));
  const bound = change.bindingMissing ? null : { appInfo: { value: info } };
  const context = vm.createContext({ send: event => events.push(event),
    rpc: { exports: {} }, Process: { id: 123 },
    File: { readAllBytes: () => Uint8Array.from(Buffer.from(
      change.cmdline === undefined ? data.processName + '\0arguments\0' : change.cmdline
    )).buffer },
    Java: { available: true, perform: callback => pending.push(callback),
      classFactory: { loader: 'mock-App-ClassLoader' },
      use: name => {
        if (name === 'android.app.ActivityThread') return {
          currentActivityThread: () => ({ mBoundApplication: { value: bound } }) };
        if (name === 'android.os.Build') return { DEVICE: { value: data.device } };
        if (name === 'Pe.b') return { O: { overload: () => gate } };
        if (name === 'ze.b') return { class: { getDeclaredField: field => ({
          setAccessible: () => {}, get: () => ({
            a: true, b: { getClass: () => ({ getName: () => 'decoded.Common' }) }, c: 'pandora'
          })[field]
        }) } };
        throw new Error('unexpected mock class: ' + name);
      }
    }
  });
  vm.runInContext(code, context, { filename: 'camera_gate_probe.js' });
  context.sha256 = () => { hashCalls++; return data.apkSha256; };
  pending.shift()();
  return { events, pending, gate, context, originalCalls: () => originalCalls,
    hashCalls: () => hashCalls };
}

async function main() {
  const good = trial();
  assert.equal(good.events[0].event, 'gate-installed');
  assert.equal(good.gate.implementation(), false);
  assert.equal(good.originalCalls(), 1);
  assert.equal(good.hashCalls(), 1);
  assert.equal(good.events[1].event, 'first-gate-call');
  assert.equal(good.events[1].selected.className, 'decoded.Common');
  assert.equal(good.events[1].selected.fallback, 'true');
  const restored = good.context.rpc.exports.restore();
  good.pending.shift()();
  assert.equal((await restored).installed, false);
  assert.equal(good.gate.implementation, null);
  for (const change of [
    { packageName: 'other' }, { device: 'hongkong' }, { versionCode: '670002800' },
    { processName: 'com.android.camera:other' }, { apkSha256: 'wrong' },
    { bindingMissing: true }, { cmdline: 'com.android.camera' }, { cmdline: '\0' }
  ]) {
    const bad = trial(change);
    assert.equal(bad.events[0].event, 'rejected');
    assert.equal(bad.gate.implementation, null);
    assert.equal(bad.originalCalls(), 0);
    if (!('apkSha256' in change)) assert.equal(bad.hashCalls(), 0);
  }
  console.log('PASS: exact-target guards, one-gate behavior, feature record, restore');
}
main().catch(error => { console.error(error); process.exitCode = 1; });
