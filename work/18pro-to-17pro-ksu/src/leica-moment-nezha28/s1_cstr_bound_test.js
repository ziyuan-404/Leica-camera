#!/usr/bin/env node
/*
 * S1 byte-wise string read: boundary / exception / non-termination test.
 *
 * Requirement: prove the byte-wise `cstr` in the S1 candidate has a bound, exits on
 * error, and can never loop forever on a missing NUL, an out-of-range address, or a
 * wrong address.
 *
 * This test does NOT re-implement cstr or the resolver.  It extracts the REAL
 * `const MEM={...}` literal and the REAL `poolWeakRelease` function body out of the
 * candidate file, so the code exercised here is byte-for-byte the code that runs on
 * the phone.  Only the NativePointer / memory backend is a stand-in, and it counts
 * every byte read so boundedness can be asserted rather than assumed.
 *
 * Usage: node s1_cstr_bound_test.js <path-to-candidate-field.js>
 */
const fs = require('fs');

const candPath = process.argv[2] || 'field.js.s1cand';
const src = fs.readFileSync(candPath, 'utf8');

const memLine = src.split('\n').find(l => l.startsWith('const MEM='));
if (!memLine) throw new Error('MEM literal not found in candidate');
const memExpr = memLine.slice('const MEM='.length).replace(/;\s*$/, '');

const start = src.indexOf('function poolWeakRelease(module, mem) {');
if (start < 0) throw new Error('poolWeakRelease not found in candidate');
let i = src.indexOf('{', start), depth = 0, end = -1;
for (; i < src.length; i++) {
  if (src[i] === '{') depth++;
  else if (src[i] === '}') { depth--; if (depth === 0) { end = i + 1; break; } }
}
const fnText = src.slice(start, end);
if (!/cstr/.test(memExpr)) throw new Error('extracted MEM has no cstr');

// ---------------------------------------------------------------- mock backend
const BASE = 0x7000000000, SIZE = 0x2000;
const TARGET = '_ZNSt3__119__shared_weak_count14__release_weakEv';
let bytesRead = 0, faults = 0, maxWindow = 0;

function makeMem(buf, { faultOnOutOfRange = true } = {}) {
  // The candidate only ever passes `module.base + offset`, i.e. exact addresses.
  const at = addr => {
    const off = addr - BASE;
    if (off >= 0 && off < buf.length) return buf[off];
    faults++;
    if (faultOnOutOfRange) throw Error('access violation @' + addr.toString(16));
    return 0;
  };
  const reads = () => bytesRead;
  const P = off => ({
    // Frida's NativePointer coerces to a Number via valueOf(); mirror that.
    valueOf: () => off,
    toString: () => '0x' + off.toString(16),
    add: k => P(off + k),
    readU8: () => (bytesRead++, at(off)),
    readU16: () => { let v = 0; for (let k = 0; k < 2; k++) v |= (bytesRead++, at(off + k)) << (8 * k); return v >>> 0; },
    readU32: () => { let v = 0; for (let k = 0; k < 4; k++) v += (bytesRead++, at(off + k)) * Math.pow(2, 8 * k); return v >>> 0; },
    readU64: () => { let v = 0n; for (let k = 0; k < 8; k++) v |= BigInt((bytesRead++, at(off + k))) << BigInt(8 * k); return v; },
  });
  // `ptr` is the candidate's only external dependency for memory access.
  const factory = new Function('ptr', 'return ' + memExpr + ';');
  return { mem: factory(P), reads };
}

// ------------------------------------------------------- synthetic ELF fixture
const OFF_PHDR = 0x40, OFF_DYN = 0x400, OFF_RELA = 0x500, OFF_SYM = 0x600, OFF_STR = 0x700, OFF_GOT = 0x800;

function build({ names = [TARGET, TARGET], strOffset = null, noNul = 0, strtabAt = null,
                 strAt = OFF_STR, buf = null, targetGone = false, relocs = [1, 1] } = {}) {
  buf = buf || Buffer.alloc(SIZE);
  const W = (o, s) => { if (o >= 0 && o + s.length <= buf.length) buf.write(s, o, 'latin1'); },
        U16 = (o, v) => buf.writeUInt16LE(v, o),
        U32 = (o, v) => buf.writeUInt32LE(v, o), U64 = (o, v) => buf.writeBigUInt64LE(BigInt(v), o);
  W(0, '\x7fELF'); buf[4] = 2; buf[5] = 1;
  U64(32, OFF_PHDR); U16(54, 56); U16(56, 2);
  U32(OFF_PHDR, 1);
  U32(OFF_PHDR + 56, 2); U64(OFF_PHDR + 56 + 16, OFF_DYN); U64(OFF_PHDR + 56 + 32, 0x200);

  let sp = 1; const off = {};
  for (const n of names) {
    off[n] = strOffset === null ? sp : strOffset;
    if (strOffset === null) { W(strAt + sp, n + '\0'); sp += n.length + 1; }
  }
  if (strOffset !== null) W(strAt + strOffset, names[0] + '\0');

  U32(OFF_SYM + 24, off[names[0]]);
  U32(OFF_SYM + 48, off[names[names.length - 1]]);
  if (targetGone) { buf.fill(0, OFF_SYM + 24, OFF_SYM + 28); buf.fill(0, OFF_SYM + 48, OFF_SYM + 52); }
  U64(OFF_GOT, 0xDEADBEEF00);

  let rz = 0;
  for (const idx of relocs) {                     // every entry resolves to GOT[0]
    U64(OFF_RELA + rz, OFF_GOT);
    U64(OFF_RELA + rz + 8, (BigInt(idx) << 32n) | 1026n); rz += 24;
  }
  if (noNul) {
    const p = strAt + off[names[0]] + names[0].length;
    for (let k = 0; k < noNul && p + k < buf.length; k++) buf[p + k] = 0x41;
  }
  const strtab = strtabAt === null ? BASE + OFF_STR : strtabAt;
  const dyn = [[5, strtab], [6, BASE + OFF_SYM], [11, 24], [20, 7], [23, BASE + OFF_RELA], [2, rz], [0, 0]];
  let d = 0; for (const [t, v] of dyn) { U64(OFF_DYN + d, t); U64(OFF_DYN + d + 8, v); d += 16; }
  return buf;
}

let pass = 0, fail = 0;
const ok = (c, label, extra = '') => { c ? (pass++, console.log('PASS  ' + label + (extra ? '  ' + extra : ''))) : (fail++, console.log('FAIL  ' + label + '  ' + extra)); };

function run(cfg, opts) {
  const buf = build(cfg);
  const h = makeMem(buf, opts);
  const fn = new Function('mem', fnText + '\nreturn poolWeakRelease;')(h.mem);
  const r0 = bytesRead, f0 = faults;
  let out = null, threw = null;
  const t0 = Date.now();
  try { out = fn({ base: BASE, size: SIZE }, h.mem); } catch (e) { threw = e.message; }
  const ms = Date.now() - t0;
  if (ms > 5000) throw new Error('run took ' + ms + 'ms - possible runaway loop');
  return { out, threw, reads: bytesRead - r0, faults: faults - f0, ms };
}

console.log('candidate: ' + candPath);
console.log('real cstr under test: ' + memExpr.match(/cstr:.*$/m)[0].replace(/\}\}$/, '}}'));

console.log('\n--- A. baseline: normal, NUL-terminated name still resolves ---');
{
  const r = run({});
  ok(r.out && r.out.count === 2, 'two relocations -> count 2 (resolver counts slots)',
     'count=' + (r.out && r.out.count) + ' threw=' + r.threw);
  ok(r.out && Number(r.out.address) === 0xDEADBEEF00, 'resolved GOT slot content', 'addr=' + (r.out && r.out.address));
}

console.log('\n--- B. missing NUL: no 0x00 anywhere in the 256-byte read window ---');
{
  const r = run({ noNul: 300 });
  ok(r.reads > 0 && r.reads <= 60000, 'byte reads bounded', 'reads=' + r.reads);
  ok(r.threw === null, 'no exception needed; read window self-limits', 'threw=' + r.threw);
  ok(r.reads >= 256, 'read window reached its 256-byte limit', 'reads=' + r.reads);
  ok(r.out && r.out.count === 0, 'unterminated name NOT treated as a match', 'count=' + (r.out && r.out.count));
}

console.log('\n--- C. name offset points past the end of the module ---');
{
  // strtab at 0x1FF0 (last 16 bytes of the module); the declared name offset 0x20
  // therefore resolves to base+0x2010, outside the module.
  const buf = Buffer.alloc(SIZE);
  buf.write('AAAAAAAA', 0x1FF0, 'latin1');
  const r = run({ strOffset: 0x20, strAt: 0x1FF0, strtabAt: BASE + 0x1FF0 }, { faultOnOutOfRange: false });
  ok(r.reads < 60000, 'byte reads bounded', 'reads=' + r.reads);
  ok(r.threw !== null || r.faults > 0 || (r.out && r.out.count === 0),
     'surfaces error or non-match, never silent success',
     'threw=' + r.threw + ' faults=' + r.faults + ' count=' + (r.out && r.out.count));
}

console.log('\n--- D. wrong address: DT_STRTAB far outside the module ---');
{
  const r = run({ strtabAt: BASE + 0x900000 }, { faultOnOutOfRange: true });
  ok(r.reads < 60000, 'byte reads bounded', 'reads=' + r.reads);
  ok(r.threw !== null || (r.out && r.out.count === 0), 'wrong address cannot produce a match',
     'threw=' + r.threw + ' count=' + (r.out && r.out.count));
}

console.log('\n--- E. hard bound: at most one 256-byte window per relocation entry ---');
{
  const r = run({ noNul: 300 });
  ok(r.reads <= 2 * 256 + 256, 'reads <= entries * 256 + fixed headers', 'reads=' + r.reads);
}

console.log('\n--- F. zero-length symbol name (st_name = 0) ---');
{
  const r = run({ targetGone: true });
  ok(r.threw === null && r.out && r.out.count === 0, 'empty name skipped, resolver terminates',
     'threw=' + r.threw + ' count=' + (r.out && r.out.count));
}

console.log(`\n${fail === 0 ? 'ALL PASS' : 'FAILURES'}  pass=${pass} fail=${fail}`);
process.exit(fail === 0 ? 0 : 1);
