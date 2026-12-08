// S1: targeted resolution of the pool's C++ weak-count release shim.
//
// Replaces the full import-table walk in aecPoolImports():
//     const release=pool.enumerateImports().filter(x=>x.name==='_ZNSt3...release_weakEv');
// with a direct read of the pool module's own relocation entry for that symbol,
// i.e. the same value Module.enumerateImports() would have reported for it.
//
// Symbol ownership stays inside the private pool module: the value read is the
// pool's own GOT slot, not a global lookup by name.
//
// First device attempt returned count 0 with no error while the same code found
// the symbol offline, so the dynamic pointer-tag convention is now DECIDED BY
// RESULT rather than guessed from an address-range heuristic: both conventions
// are tried and the one that actually resolves the target name is used.  If
// neither resolves it, count is 0 and the caller keeps A's original error path;
// malformed input still throws explicitly.  `debug` reports what was seen so a
// failed convention on device can be explained instead of guessed at.
//
// Structural failures throw explicitly (never a silent fallback / fake ready).
function poolWeakRelease(module, mem) {
  const TARGET = '_ZNSt3__119__shared_weak_count14__release_weakEv';
  const bn = Number(module.base), size = module.size;
  const A = o => bn + o;

  if (mem.u32(A(0)) !== 0x464c457f || mem.u8(A(4)) !== 2 || mem.u8(A(5)) !== 1) throw Error('Pool ELF64 LE');
  const phoff = mem.u64(A(32)), phes = mem.u16(A(54)), phn = mem.u16(A(56));
  if (phes !== 56 || !phn || phn > 64) throw Error('Pool ELF headers bound');
  if (phoff + phn * phes > size) throw Error('Pool program headers bound');

  let dyn = 0, dynsz = 0;
  for (let i = 0; i < phn; i++) {
    const ph = A(phoff + i * phes);
    if (mem.u32(ph) !== 2) continue;
    dyn = A(mem.u64(ph + 16));                 // PT_DYNAMIC p_vaddr is module-relative
    dynsz = mem.u64(ph + 32);
  }
  if (!dyn || dynsz < 16 || dynsz > size) throw Error('Pool PT_DYNAMIC');

  // Raw tag values, uninterpreted.
  const raw = new Map();
  for (let o = 0; o < dynsz; o += 16) {
    const t = mem.u64(dyn + o);
    if (!t) break;
    raw.set(t, mem.u64(dyn + o + 8));
  }
  if (!raw.size) throw Error('Pool empty dynamic');
  if ((raw.get(11) || 24) !== 24) throw Error('Pool symbol entry size');

  const seen = [];
  const attempt = (conv) => {
    // conv 'absolute': tag values are already runtime addresses.
    // conv 'relative': tag values are module-relative vaddrs.
    const fix = v => (conv === 'absolute' ? v : bn + v);
    const symtab = fix(raw.get(6) || 0), strtab = fix(raw.get(5) || 0);
    if (!symtab || !strtab) throw Error('Pool dynamic tables');
    const tabs = [];
    if (raw.get(23) && raw.get(2)) tabs.push({ a: fix(raw.get(23)), sz: raw.get(2), ent: raw.get(20) === 7 ? 24 : 16, rela: raw.get(20) === 7 });
    if (raw.get(7) && raw.get(8)) tabs.push({ a: fix(raw.get(7)), sz: raw.get(8), ent: raw.get(9) || 24, rela: true });
    if (raw.get(17) && raw.get(18)) tabs.push({ a: fix(raw.get(17)), sz: raw.get(18), ent: raw.get(19) || 16, rela: false });
    if (!tabs.length) throw Error('Pool relocation tables');

    let count = 0, address = null, scanned = 0;
    for (const t of tabs) {
      if (t.ent !== (t.rela ? 24 : 16)) throw Error('Pool relocation entry size');
      if (t.sz % t.ent) throw Error('Pool relocation table size');
      for (let o = 0; o < t.sz; o += t.ent) {
        scanned++;
        const sym = Math.floor(mem.u64(t.a + o + 8) / 4294967296);
        if (!sym || sym > 100000) continue;
        // Elf64_Sym.st_name is an offset into .dynstr, not a string.
        const stanza = mem.u32(symtab + sym * 24);
        if (!stanza || stanza > 0x100000) continue;
        const nm = mem.cstr(strtab + stanza, 256);
        if (seen.length < 4 && nm) seen.push(conv[0] + ':' + nm.slice(0, 28));
        if (nm !== TARGET) continue;
        // r_offset is the slot's virtual address; the resolved import address
        // Module.enumerateImports() reports is the slot's CONTENT.
        const slot = mem.u64(t.a + o);
        count++; address = mem.ptr(mem.u64(A(slot)));
      }
    }
    return { count, address, tables: tabs.length, scanned, conv };
  };

  const errs = [];
  let best = null;
  for (const conv of ['absolute', 'relative']) {
    try { const r = attempt(conv); if (!best || r.count > best.count) best = r; if (r.count) return r; }
    catch (e) { errs.push(conv + ':' + e.message); }
  }
  if (best) { best.raw = { jmprel: String(raw.get(23)), pltrelsz: String(raw.get(2)), strtab: String(raw.get(5)), symtab: String(raw.get(6)) }; best.bn = String(bn); best.size = size; best.seen = seen.join(','); best.errs = errs.join('|'); return best; }
  throw Error('Pool relocation parse failed ' + errs.join('|'));
}

if (typeof module !== 'undefined') module.exports = { poolWeakRelease };
