#!/usr/bin/env node
/*
 * Local test for s1_resolver.js.  Builds synthetic aarch64 ELF64 modules in a
 * Buffer and runs the REAL resolver source against them through a Buffer-backed
 * mem shim, so the traversal (offsets, sizes, dynamic tags, relocation math) is
 * exercised rather than a re-implementation.
 */
const { poolWeakRelease } = require('./s1_resolver.js');

const TARGET = '_ZNSt3__119__shared_weak_count14__release_weakEv';
const OTHER = '_ZNSt3__119__shared_weak_count16__release_sharedEv';
const BASE = 0x7000000000;               // realistic high load base
const SIZE = 0x2000;

const OFF_PHDR = 0x40, OFF_DYN = 0x400, OFF_RELA = 0x500, OFF_SYM = 0x600, OFF_STR = 0x700, OFF_GOT = 0x800;

function build({ absoluteTags = true, names = [OTHER, TARGET], duplicateTarget = false, addDynRela = false, badMagic = false } = {}) {
  const buf = Buffer.alloc(SIZE);
  const W = (o, s) => buf.write(s, o, 'latin1'), U16 = (o, v) => buf.writeUInt16LE(v, o),
        U32 = (o, v) => buf.writeUInt32LE(v, o), U64 = (o, v) => buf.writeBigUInt64LE(BigInt(v), o);

  // ---- ELF header ----
  if (!badMagic) W(0, '\x7fELF');
  buf[4] = 2; buf[5] = 1;                       // ELF64, little endian
  U64(32, OFF_PHDR); U16(54, 56); U16(56, 2);   // e_phoff / e_phentsize / e_phnum

  // ---- program headers ----
  U32(OFF_PHDR, 1);                             // PT_LOAD (ignored)
  const ph = OFF_PHDR + 56;
  U32(ph, 2);                                   // PT_DYNAMIC
  U64(ph + 16, OFF_DYN);                        // p_vaddr
  U64(ph + 32, 0x200);                          // p_memsz

  // ---- dynstr ----
  let sp = 1;
  const off = {};
  for (const n of [TARGET, OTHER]) { off[n] = sp; W(OFF_STR + sp, n + '\0'); sp += n.length + 1; }

  // ---- dynsym (24 bytes each; sym0 null) ----
  U32(OFF_SYM + 24 + 0, off[OTHER]);            // sym1
  U32(OFF_SYM + 48 + 0, off[TARGET]);           // sym2

  // ---- GOT slots ----
  U64(OFF_GOT + 0x00, 0xDEADBEEF00);            // slot for TARGET
  U64(OFF_GOT + 0x08, 0xFEEDFACE00);            // slot for OTHER

  // ---- .rela.plt ----
  let rz = 0;
  for (const [name, slot] of names.map(n => [n, n === TARGET ? OFF_GOT + 0 : OFF_GOT + 8])) {
    const symIdx = name === TARGET ? 2 : 1;
    U64(OFF_RELA + rz + 0, slot);               // r_offset (vaddr)
    U64(OFF_RELA + rz + 8, (BigInt(symIdx) << 32n) | 1026n); // R_AARCH64_JUMP_SLOT
    rz += 24;
  }
  if (duplicateTarget) {                        // duplicate TARGET relocation
    U64(OFF_RELA + rz + 0, OFF_GOT + 0x10);
    U64(OFF_RELA + rz + 8, (2n << 32n) | 1026n);
    rz += 24;
    U64(OFF_GOT + 0x10, 0xAAAA0000);
  }

  // ---- .dynamic ----
  const tag = (v) => absoluteTags ? BASE + v : v;
  const dyn = [
    [5, tag(OFF_STR)], [6, tag(OFF_SYM)], [11, 24], [20, 7], [23, tag(OFF_RELA)], [2, rz],
  ];
  if (addDynRela) dyn.push([7, tag(OFF_RELA)], [8, 0], [9, 24]);
  dyn.push([0, 0]);
  let d = 0;
  for (const [t, v] of dyn) { U64(OFF_DYN + d, t); U64(OFF_DYN + d + 8, v); d += 16; }

  const mem = {
    u8: a => buf[a - BASE],
    u16: a => buf.readUInt16LE(a - BASE),
    u32: a => buf.readUInt32LE(a - BASE),
    u64: a => Number(buf.readBigUInt64LE(a - BASE)),
    ptr: a => a,
    cstr: (a, max) => {
      const s = a - BASE; if (s < 0 || s >= SIZE) return null;
      const end = buf.indexOf(0, s); if (end < 0 || end - s > max) return null;
      return buf.toString('latin1', s, end);
    },
  };
  return { module: { base: BASE, size: SIZE }, mem };
}

let pass = 0, fail = 0;
function check(label, fn, expect) {
  try { const got = fn(); const ok = expect(got);
    console.log(`${ok ? 'PASS' : 'FAIL'}  ${label}  -> ${JSON.stringify(got)}`); ok ? pass++ : fail++;
  } catch (e) { console.log(`FAIL  ${label}  -> threw ${e.message}`); fail++; }
}
function checkThrows(label, fn, msg) {
  try { fn(); console.log(`FAIL  ${label}  -> did not throw`); fail++; }
  catch (e) { const ok = e.message === msg;
    console.log(`${ok ? 'PASS' : 'FAIL'}  ${label}  -> threw "${e.message}"`); ok ? pass++ : fail++; }
}

const run = opts => { const b = build(opts); return poolWeakRelease(b.module, b.mem); };
check('absolute dynamic tags, unique match', () => run().count, g => g === 1);
check('  resolved address = 0xDEADBEEF00', () => run().address, g => g === 0xDEADBEEF00);
check('vaddr dynamic tags also accepted', () => run({ absoluteTags: false }).address, g => g === 0xDEADBEEF00);
check('extra DT_RELA table present', () => run({ addDynRela: true }).count, g => g === 1);
check('duplicate TARGET -> count 2', () => run({ duplicateTarget: true }).count, g => g === 2);
check('target absent -> count 0', () => run({ names: [OTHER] }).count, g => g === 0);
checkThrows('bad magic rejected', () => run({ badMagic: true }), 'Pool ELF64 LE');

// The caller must keep A's exact error path for count !== 1.
function callerCountError(count) { if (count !== 1) throw Error('Unique pool C++ runtime'); }
checkThrows('count 0 -> original error', () => callerCountError(0), 'Unique pool C++ runtime');
checkThrows('count 2 -> original error', () => callerCountError(2), 'Unique pool C++ runtime');

console.log(`\n${fail === 0 ? 'ALL PASS' : 'FAILURES'}  pass=${pass} fail=${fail}`);
process.exit(fail === 0 ? 0 : 1);
