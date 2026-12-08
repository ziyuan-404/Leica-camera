'use strict';
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const [oldScript, fixedScript, oldCore, newCore, output] = process.argv.slice(2);
assert(output, 'Expected two scripts, two real core files and output');
const baseline = fs.readFileSync(oldScript, 'utf8'), fixed = fs.readFileSync(fixedScript, 'utf8');
const oldHeader = fs.readFileSync(oldCore).subarray(0, 0x1000);
const newHeader = fs.readFileSync(newCore).subarray(0, 0x1000);
function line(source, prefix) {
  const found = source.split('\n').filter(l => l.startsWith(prefix));
  assert.strictEqual(found.length, 1, prefix);
  return found[0];
}
function snippet(source) {
  return [line(source, 'const coreIds='), 'const actualDevice=actualDeviceInput;',
    line(source, 'if(!Object.prototype.hasOwnProperty.call(coreIds,actualDevice))'),
    line(source, 'const core=Process.enumerateModules().find('),
    line(source, 'need(core&&Memory.scanSync('), line(source, 'function need(')].join('\n');
}
// Execute the production guard statements; the scan shim reads actual OTA ELF header bytes.
function run(source, header, device = 'myron', present = true, path = '/odm/lib64/hw/camera.qcom.core.so') {
  const context = {actualDeviceInput: device,
    Process: {enumerateModules: () => present ? [{path, base: header}] : []},
    Memory: {scanSync(base, size, pattern) {
      assert.strictEqual(base, header); assert.strictEqual(size, 0x1000);
      assert(/^[a-f0-9]{2}( [a-f0-9]{2}){15}$/.test(pattern), 'Exact 16-byte BuildID, no wildcard');
      const bytes = Buffer.from(pattern.replaceAll(' ', ''), 'hex'), hits = [];
      for (let pos = 0; (pos = header.indexOf(bytes, pos)) !== -1; pos++) hits.push(pos);
      return hits;
    }}};
  try { vm.runInNewContext(snippet(source), context, {timeout: 1000}); return null; }
  catch (error) { return String(error.message); }
}
for (const prefix of ['if(!Object.prototype.hasOwnProperty.call(coreIds,actualDevice))',
  'const core=Process.enumerateModules().find(', 'need(core&&Memory.scanSync(', 'function need(']) {
  assert.strictEqual(line(baseline, prefix), line(fixed, prefix), 'Guard behavior changed');
}
const map = JSON.parse(line(fixed, 'const coreIds=').slice('const coreIds='.length, -1));
assert.deepStrictEqual(Object.keys(map), ['myron']);
const duplicated = Buffer.from(newHeader), id = Buffer.from(map.myron.replaceAll(' ', ''), 'hex');
assert.notStrictEqual(newHeader.indexOf(id), -1);
id.copy(duplicated, 0x1000 - id.length);
const cases = [
  ['308 reproduces rejection of real OS4050 core', baseline, newHeader, 'myron', true, undefined, 'actual target core build ID'],
  ['308 accepts its original OS4040 core', baseline, oldHeader, 'myron', true, undefined, null],
  ['fixed accepts real OS4050 core', fixed, newHeader, 'myron', true, undefined, null],
  ['fixed rejects old OS4040 core', fixed, oldHeader, 'myron', true, undefined, 'actual target core build ID'],
  ['fixed rejects unknown core', fixed, Buffer.alloc(0x1000), 'myron', true, undefined, 'actual target core build ID'],
  ['fixed rejects unknown device', fixed, newHeader, 'unverified', true, undefined, 'CFA requires verified actual device'],
  ['fixed rejects missing core module', fixed, newHeader, 'myron', false, undefined, 'actual target core build ID'],
  ['fixed rejects wrong module path', fixed, newHeader, 'myron', true, '/wrong/camera.qcom.core.so', 'actual target core build ID'],
  ['fixed rejects duplicate identity hits', fixed, duplicated, 'myron', true, undefined, 'actual target core build ID'],
];
const results = cases.map(([name, script, header, device, present, path, want]) => {
  const got = run(script, header, device, present, path);
  assert.strictEqual(got, want, name);
  return {name, passed: true, error: got};
});
fs.writeFileSync(output, JSON.stringify({status: 'PASS', guardStatementsFromProductionScripts: true,
  realOldAndNewElfHeaderBytes: true, scanShimOnly: true, exactGuardPreserved: true,
  cases: results, runtimeVerified: false, phoneAccessed: false}, null, 2) + '\n');
console.log(`PASS: ${results.length} production-guard cases with real ELF headers; no phone/runtime acceptance`);
