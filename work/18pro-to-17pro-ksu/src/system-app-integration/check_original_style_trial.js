'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const ctx = vm.createContext({Java: {available: false}, rpc: {exports: {}}, Process: {id: 1}, send() {}});
vm.runInContext(fs.readFileSync(require('node:path').join(__dirname, 'original_style_trial.js'), 'utf8'), ctx);
for (const mode of [163, 167]) assert.equal(ctx.originalEligible(mode, 0, 0), true);
for (const values of [[163,1,0], [163,0,1], [171,0,0], [175,0,0], [168,0,0]])
  assert.equal(ctx.originalEligible(...values), false);
const evaluate = code => vm.runInContext(code, ctx);
const failure = new Error('original failure');
assert.equal(ctx.originalScoped(7, 'outer', () => {
  assert.equal(evaluate('originalScopes.get(7)'), 'outer');
  assert.equal(ctx.originalScoped(8, 'other-thread', () => evaluate('originalScopes.get(7)')), 'outer');
  assert.throws(() => ctx.originalScoped(7, 'nested', () => { throw failure; }), e => e === failure);
  assert.equal(evaluate('originalScopes.get(7)'), 'outer');
  return 42;
}), 42);
assert.equal(evaluate('originalScopes.size'), 0);
console.log('PASS: photo/pro rear scope only; nested/thread scope and original return/exception preserved; no leaked scope. HAL behavior requires device trial.');
