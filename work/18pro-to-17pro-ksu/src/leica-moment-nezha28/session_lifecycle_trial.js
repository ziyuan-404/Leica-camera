'use strict';
// Read-only target session/pruner lifetime evidence. No native calls or writes.
// Android sp<PipelinePruner> is one pointer at session+0x240, NOT a shared_ptr.
(() => {
  function overlap(active, session, pruner) {
    return active.filter(x => (session && x.session === session) || (pruner && x.pruner === pruner));
  }
  const cases = [{ session: 'a', pruner: 'p' }, { session: 'b', pruner: 'q' }];
  if (overlap(cases, 'a', null).length !== 1 || overlap(cases, null, 'p').length !== 1 ||
      overlap(cases, 'z', 'z').length !== 0) throw new Error('Lifetime rule self-check');
  if (typeof Process === 'undefined') {
    console.log(JSON.stringify({ passed: true, lifetimeCases: 3, readOnly: true, nativeCalls: false }));
    return;
  }
  const ID = '4005a05d8f264351c50719b41e5ebb60';
  const GUARDS = [
    [0x94260, '3f2303d5ff0301d1fd7b01a9f51300f9'],
    [0x94430, '3f2303d5fd7bbaa9fc6f01a9fa6702a9'],
    [0x93a10, '3f2303d5fd7bbba9fc6701a9f85f02a9'],
    [0x93ab4, '762241f9960100b4cf0240f974020991'],
    [0x17b0e0, '3f2303d5fd7bbda9f50b00f9f44f02a9'],
    [0x17b190, '3f2303d5fd7bbda9f50b00f9f44f02a9'],
    [0xa32f0, '3f2303d5fd7bbda9f50b00f9f44f02a9'],
    [0x94be0, 'e62f40f9d72041f9f6220091d92240f9'],
    [0x94ef8, 'e61b40f9d91840f9d7e00091f72b00f9'],
    [0x16efe8, '00000591f503042afc0303aafb0302aa']
  ];
  const hooks = [], installed = new Set(), active = [], known = new Map();
  let stopped = false, errors = 0, events = 0, nextId = 0, capped = false;
  const mask = ptr('0x00ffffffffffffff');
  function canon(p) { return p.and(mask); }
  function readable(p, n) {
    p = canon(p);
    if (!Number.isSafeInteger(n) || n < 0 || n > 32768 || p.isNull()) throw new Error('Read bound');
    const r = Process.findRangeByAddress(p);
    if (!r || r.protection.indexOf('r') < 0 || p.add(n).compare(r.base.add(r.size)) > 0) throw new Error('Unreadable span ' + p);
    return p;
  }
  function rp(p) { return canon(readable(p, 8).readPointer()); }
  function u32(p) { return readable(p, 4).readU32(); }
  function u64(p, max) {
    const x = readable(p, 8).readU64();
    if (x.compare(uint64(max)) > 0) throw new Error('Integer bound');
    return Number(x);
  }
  function hex(p, n) {
    return Array.from(new Uint8Array(readable(p, n).readByteArray(n)), b => b.toString(16).padStart(2, '0')).join('');
  }
  function buildId(m) {
    const b = readable(m.base, 64);
    if (b.readU32() !== 0x464c457f || b.add(4).readU8() !== 2 || b.add(5).readU8() !== 1) throw new Error('ELF identity');
    const off = u64(b.add(32), 4096), size = b.add(54).readU16(), count = b.add(56).readU16();
    if (size !== 56 || count > 32) throw new Error('ELF headers bound');
    for (let i = 0; i < count; i++) {
      const ph = readable(b.add(off + i * size), size);
      if (ph.readU32() !== 4) continue;
      const va = u64(ph.add(16), m.size), n = u64(ph.add(40), 4096);
      for (let j = 0; j + 12 <= n;) {
        const p = readable(b.add(va + j), 12), a = p.readU32(), d = p.add(4).readU32(), t = p.add(8).readU32();
        const next = 12 + ((a + 3) & ~3) + ((d + 3) & ~3);
        if (next < 12 || next > n - j) throw new Error('ELF note size');
        if (t === 3 && a === 4 && u32(p.add(12)) === 0x00554e47 && d >= 16 && d <= 32) return hex(p.add(16), d);
        j += next;
      }
    }
    throw new Error('Build ID absent');
  }
  function safe(fn) { try { return fn(); } catch (e) { return { unavailable: String(e) }; } }
  function tree(info) {
    info = readable(info, 0x48);
    const end = info.add(0x38), begin = rp(info.add(0x30));
    return { rawInfo: info.toString(), begin: begin.toString(), end: end.toString(),
      root: rp(end).toString(), size: u64(info.add(0x40), 4096),
      beginHeader: begin.equals(end) ? null : safe(() => hex(begin, 0x20)) };
  }
  function prunerState(pruner) {
    pruner = canon(pruner);
    const out = { pruner: pruner.toString() };
    if (pruner.isNull()) return out;
    out.rawTree = safe(() => tree(pruner.add(8)));
    // Constructor 16efe8/16effc proves the RefBase virtual base starts +0x140.
    // Until libutils layout is separately guarded, retain raw evidence only.
    out.refBase = pruner.add(0x140).toString();
    out.refBaseHeader = safe(() => hex(pruner.add(0x140), 16));
    out.refsCandidate = safe(() => {
      const candidate = rp(pruner.add(0x148));
      return { address: candidate.toString(), raw32: candidate.isNull() ? null : hex(candidate, 32),
        interpretation: 'opaque; not yet identified as strong/weak fields' };
    });
    return out;
  }
  function state(session) {
    session = readable(session, 0x250);
    const pruner = rp(session.add(0x240));
    return { session: session.toString(), pruner: pruner.toString(),
      session248Opaque: hex(session.add(0x248), 8), state: prunerState(pruner) };
  }
  function brief(x) { return { id: x.id, kind: x.kind, thread: x.thread, session: x.session,
    pruner: x.pruner, rawInfo: x.rawInfo, enteredMs: x.enteredMs }; }
  function emit(event) {
    if (events >= 480) {
      if (!capped) { capped = true; send({ event: 'session-lifecycle-capped' }); }
      return;
    }
    events++; send(Object.assign({ atMs: Date.now() }, event));
  }
  function error(stage, e) {
    errors++; if (errors <= 20) send({ event: 'session-lifecycle-error', stage, error: String(e) });
  }
  function arm(m) {
    if (stopped || m.name !== 'libmialgoengine.so' || installed.has(m.base.toString())) return;
    installed.add(m.base.toString());
    const own = [];
    try {
      if (buildId(m) !== ID) throw new Error('Wrong target engine identity');
      for (const [va, bytes] of GUARDS) if (hex(m.base.add(va), 16) !== bytes)
        throw new Error('Wrong engine instructions ' + va.toString(16));
      function attach(va, callbacks) { own.push(Interceptor.attach(m.base.add(va), callbacks)); }
      for (const [va, kind] of [[0x94260, 'session-preprocess'], [0x94430, 'pipeline-nodes-preprocess']]) {
        attach(va, {
          onEnter(args) {
            try {
              if (active.length >= 128) throw new Error('Inflight bound');
              const s = state(args[0]);
              this.record = { id: ++nextId, kind, thread: Process.getCurrentThreadId(), session: s.session,
                pruner: s.pruner, rawInfo: canon(args[0]).toString(), enteredMs: Date.now() };
              this.record.rawInfo = canon(ptr(s.pruner)).add(8).toString();
              active.push(this.record); known.set(s.pruner, s.session);
              emit({ event: 'session-lifecycle-enter', call: brief(this.record), state: s,
                inflightSameSession: overlap(active, s.session, null).map(brief) });
            } catch (e) { error(kind + '-entry', e); }
          },
          onLeave(retval) {
            if (!this.record) return;
            try {
              emit({ event: 'session-lifecycle-leave', call: brief(this.record), result: retval.toInt32(),
                state: safe(() => state(ptr(this.record.session))),
                originalPruner: safe(() => prunerState(ptr(this.record.pruner))) });
            } catch (e) { error(kind + '-leave', e); }
            const i = active.indexOf(this.record); if (i >= 0) active.splice(i, 1);
          }
        });
      }
      attach(0x94ef8, { onEnter() {
        try {
          const raw = rp(canon(this.context.sp).add(0x30));
          const session = rp(canon(this.context.sp).add(0x58));
          emit({ event: 'session-lifecycle-raw-tree', thread: Process.getCurrentThreadId(),
            session: session.toString(), tree: safe(() => tree(raw)),
            inflightSameSession: overlap(active, session.toString(), null).map(brief) });
        } catch (e) { error('raw-tree', e); }
      } });
      attach(0x93a10, {
        onEnter(args) {
          this.session = canon(args[0]);
          const s = safe(() => state(this.session));
          emit({ event: 'session-lifecycle-destroy-enter', thread: Process.getCurrentThreadId(),
            session: this.session.toString(), state: s,
            overlapping: overlap(active, this.session.toString(), null).map(brief) });
        },
        onLeave() {
          if (!this.session) return;
          emit({ event: 'session-lifecycle-destroy-leave', thread: Process.getCurrentThreadId(),
            session: this.session.toString(), state: safe(() => state(this.session)) });
        }
      });
      attach(0x93ab4, { onEnter() {
        try {
          const session = canon(this.context.x19), s = state(session);
          emit({ event: 'session-lifecycle-pruner-release', thread: Process.getCurrentThreadId(), state: s,
            overlapping: overlap(active, s.session, s.pruner).map(brief) });
        } catch (e) { error('pruner-release', e); }
      } });
      for (const [va, kind] of [[0x17b0e0, 'pruner-D1'], [0x17b190, 'pruner-D0']]) attach(va, {
        onEnter(args) {
          this.pruner = canon(args[0]);
          emit({ event: 'session-lifecycle-pruner-destroy', kind, thread: Process.getCurrentThreadId(),
            session: known.get(this.pruner.toString()) || null,
            state: safe(() => prunerState(this.pruner)),
            overlapping: overlap(active, null, this.pruner.toString()).map(brief) });
        }
      });
      attach(0xa32f0, { onEnter(args) {
        const rawInfo = canon(args[0]), pruner = rawInfo.sub(8).toString();
        const hits = active.filter(x => x.rawInfo === rawInfo.toString());
        if (!known.has(pruner) && !hits.length) return;
        emit({ event: 'session-lifecycle-raw-info-destroy', thread: Process.getCurrentThreadId(),
          rawInfo: rawInfo.toString(), pruner, tree: safe(() => tree(rawInfo)), overlapping: hits.map(brief) });
      } });
      hooks.push(...own);
      send({ event: 'session-lifecycle-ready', buildId: ID, module: m.path, base: m.base.toString(),
        readOnly: true, nativeCalls: false, refCounts: 'opaque raw32 only',
        hooks: ['94260', '94430', '94ef8', '93a10', '93ab4', '17b0e0', '17b190', 'a32f0'],
        guardSites: GUARDS.length });
    } catch (e) { for (const h of own) h.detach(); error('arm', e); }
  }
  const watcher = Process.attachModuleObserver({ onAdded(m) {
    if (m.name !== 'libmialgoengine.so') return;
    setImmediate(() => {
      if (stopped) return;
      const current = Process.findModuleByAddress(m.base);
      if (current && current.base.equals(m.base)) arm(current);
    });
  } });
  rpc.exports = { stop() {
    stopped = true; watcher.detach(); for (const h of hooks) h.detach(); hooks.length = 0;
    return { readOnly: true, nativeCalls: false, events, errors, capped, inflight: active.map(brief) };
  } };
})();
