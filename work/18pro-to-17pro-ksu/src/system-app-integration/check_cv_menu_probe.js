'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const context = vm.createContext({ Java: { available: false }, rpc: { exports: {} }, send() {} });
vm.runInContext(fs.readFileSync(require('node:path').join(__dirname, 'cv_menu_probe.js'), 'utf8'), context);
for (const mode of [163, 167]) {
  assert.equal(context.useNativeCvMenu(false, mode, ['0', '1']), true);
  for (const values of [[], ['0'], ['1', '0'], ['0', '2'], ['2', '0', '1'], ['0', '1', '1']])
    assert.equal(context.useNativeCvMenu(false, mode, values), false);
}
for (const mode of [0, 168, 171, 175, 230])
  assert.equal(context.useNativeCvMenu(false, mode, ['0', '1']), false);
assert.equal(context.useNativeCvMenu(true, 171, ['2', '0', '1']), true);
assert.equal(context.useNativeCvMenu(true, 163, []), true);
console.log('PASS: only exact photo/pro 0/1 lists change routing; native true, other modes and unknown lists preserved. ART/menu selection pending live trial.');
