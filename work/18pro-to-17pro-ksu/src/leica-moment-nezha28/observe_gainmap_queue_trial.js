'use strict';
// Read-only v29 GainMap input-link/queue evidence. Never calls native code,
// changes arguments/results, or loads libraries. All pointers are TBI-masked.
(() => {
  function queueEvidence(index, port, pending, taken) {
    return { laterLinkWithEmptyQueue: index > 0 && pending === 0,
      port2AlreadyConsumed: port === 2 && index > 0 && pending === 0 && taken > 0 };
  }
  if (!queueEvidence(1, 2, 0, 5).port2AlreadyConsumed ||
      queueEvidence(0, 2, 0, 0).port2AlreadyConsumed ||
      queueEvidence(1, 2, 1, 5).laterLinkWithEmptyQueue) throw new Error('Queue rule self-check');
  if (typeof Process === 'undefined') {
    console.log(JSON.stringify({ passed: true, queueCases: 3, readOnly: true }));
    return;
  }

  const ID = '4005a05d8f264351c50719b41e5ebb60';
  const GUARDS = [
    [0x1aaff0, '3f2303d5ff8306d1fd7b14a9fc6f15a9'],
    [0x1ab764, 'f06f40b9a8a20091bf7f3da9e81b00f9'],
    // These unhooked sites prove vector/LinkItem/list/loop field offsets.
    [0x1a7174, '88325aa9bfff3da9bf831ef89f0108eb'],
    [0x1a71b0, '88165aa9eccf04b2b50600912c1e9ef2'],
    [0x1ab3c8, 'e12f40f9e93f40f928ac43a929050091'],
    [0x1ab444, '82d240f908118052bc09289b886f40b9'],
    [0x1ab5e4, 'ee824039ec860091efc642a9e0031aaa'],
    [0x1ab66c, 'f72240f9970000b5f9070014f70240f9'],
    [0x1ab730, '753b40f9950000b5d0070014b50240f9']
  ];
  const hooks = [], installed = new Set();
  let stopped = false, errors = 0, entries = 0, queues = 0, capped = false;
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
  function string(p) {
    p = readable(p, 24);
    const tag = p.readU8(), long = (tag & 1) !== 0;
    const n = long ? u64(p.add(8), 256) : tag >>> 1;
    if (!long && n > 22) throw new Error('Short string bound');
    if (!n) return '';
    const data = readable(long ? rp(p.add(16)) : p.add(1), n);
    return data.readUtf8String(n);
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
  function link(p) {
    p = readable(p, 0x88);
    return { address: p.toString(), srcPort: p.readU32(), srcName: string(p.add(8)),
      dstPort: p.add(0x30).readU32(), dstName: string(p.add(0x38)), kind: p.add(0x6c).readU32() };
  }
  function incoming(pipeline, node) {
    pipeline = readable(pipeline, 0x1b8);
    const begin = rp(pipeline.add(0x1a0)), end = rp(pipeline.add(0x1a8));
    const bytes = end.sub(begin).toInt32();
    if (bytes < 0 || bytes > 0x88 * 256 || bytes % 0x88) throw new Error('Link vector bound');
    const result = [];
    for (let i = 0; i < bytes / 0x88; i++) {
      const item = link(begin.add(i * 0x88));
      if (item.dstName === node) result.push(Object.assign({ index: i }, item));
    }
    return { totalLinks: bytes / 0x88, incoming: result };
  }
  function list(treeNode) {
    treeNode = readable(treeNode, 0x40);
    const sentinel = treeNode.add(0x28), prev = rp(sentinel), next = rp(sentinel.add(8));
    const count = u64(sentinel.add(0x10), 4096);
    const result = { treeNode: treeNode.toString(), port: treeNode.add(0x20).readU32(),
      sentinel: sentinel.toString(), prev: prev.toString(), next: next.toString(), count,
      emptySentinel: prev.equals(sentinel) && next.equals(sentinel) };
    if (count && !next.equals(sentinel)) {
      result.frontImage = rp(next.add(0x10)).toString();
      result.frontOwner = rp(next.add(0x18)).toString();
    }
    return result;
  }
  function gainmap(name) { return /(?:^|_)GainMapInstance0$/.test(name); }
  function error(stage, e) {
    errors++;
    if (errors <= 25) send({ event: 'gainmap-queue-error', stage, error: String(e) });
  }
  function emit(event) {
    if (entries + queues > 180) {
      if (!capped) { capped = true; send({ event: 'gainmap-queue-capped' }); }
      return;
    }
    send(event);
  }
  function arm(m) {
    if (stopped || m.name !== 'libmialgoengine.so' || installed.has(m.base.toString())) return;
    installed.add(m.base.toString());
    const own = [];
    try {
      if (buildId(m) !== ID) throw new Error('Wrong target engine identity');
      for (const [va, bytes] of GUARDS) if (hex(m.base.add(va), 16) !== bytes) throw new Error('Wrong engine instructions ' + va.toString(16));
      own.push(Interceptor.attach(m.base.add(0x1aaff0), {
        onEnter(args) {
          try {
            const name = string(args[1]);
            if (!gainmap(name)) return;
            entries++;
            emit(Object.assign({ event: 'gainmap-input-entry', thread: Process.getCurrentThreadId(),
              pipeline: canon(args[0]).toString(), name, nodeMask: args[2].toUInt32(),
              requestedLink: args[4].toInt32() }, incoming(args[0], name)));
          } catch (e) { error('input-entry', e); }
        }
      }));
      own.push(Interceptor.attach(m.base.add(0x1ab764), {
        onEnter() {
          try {
            const c = this.context, name = string(c.x19);
            if (!gainmap(name)) return;
            const sp = canon(c.sp), index = u64(sp.add(0x78), 256);
            const pending = list(c.x23), taken = list(c.x21);
            queues++;
            emit({ event: 'gainmap-input-queue', thread: Process.getCurrentThreadId(), name,
              pipeline: canon(c.x20).toString(), linkIndex: index, port: c.x22.toUInt32(),
              currentLink: link(rp(sp.add(0x60))), pending, taken,
              evidence: queueEvidence(index, c.x22.toUInt32(), pending.count, taken.count) });
          } catch (e) { error('input-queue', e); }
        }
      }));
      hooks.push(...own);
      send({ event: 'gainmap-queue-ready', readOnly: true, nativeCalls: false,
        buildId: ID, module: m.path, base: m.base.toString(), hooks: ['0x1aaff0', '0x1ab764'], guardSites: GUARDS.length });
    } catch (e) {
      for (const h of own) h.detach();
      error('arm', e);
    }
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
    stopped = true; watcher.detach();
    for (const h of hooks) h.detach();
    hooks.length = 0;
    return { readOnly: true, entries, queues, errors, capped };
  } };
})();
