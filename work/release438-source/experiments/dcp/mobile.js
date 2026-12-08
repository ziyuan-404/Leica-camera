let mobileDcpTrialLogger;
let mobileDcpAllinOneResult;
let mobileDcpB2y;
const mobileDcpCheckedEntries = new Map();

function mobileDcpHex(address, length) {
  return Array.from(new Uint8Array(address.readByteArray(length)), byte => byte.toString(16).padStart(2, '0')).join('');
}

// The existing module calls this immediately after it has verified and hooked the entry.
function recordMobileDcpEntry(address, expected) {
  Interceptor.flush();
  mobileDcpCheckedEntries.set(address.toString(), {expected, hooked: mobileDcpHex(address, expected.length / 2)});
}

function logMobileDcpTrial(variant, event, fields = {}) {
  const row = {variant, event, ...fields};
  if (['waiting-for-libraries', 'ready', 'setup-skipped'].includes(event)) send({dcpTrial: row});
  if (!mobileDcpTrialLogger) {
    const tag = Memory.allocUtf8String('LeicaDcpTrial');
    const write = new NativeFunction(Module.getGlobalExportByName('__android_log_write'), 'int', ['int', 'pointer', 'pointer']);
    mobileDcpTrialLogger = row => write(4, tag, Memory.allocUtf8String(JSON.stringify(row)));
  }
  mobileDcpTrialLogger(row);
}

// Leica Moment white guard (stock Xiaomi pipeline). The ported Ultra StyleTrans model sometimes
// moves the whole picture's white point (snow / overcast turned blue, magenta, green). Measure
// the model's chroma drift on near-neutral pixels of its own input (the phone AWB result) and
// pull back the part beyond `tolerance` (8-bit chroma units), scaled with luma like a WB gain.
// Settings: <spool>/moment-guard.json {"enable":true,"tolerance":5,"strength":1}.
// One JSON row per shot is appended to <spool>/moment-guard.log and to logcat (LeicaDcpTrial).
const momentGuardSource = `
static int chroma_u(const unsigned char *p, int vfirst) { return p[vfirst] - 128; }
static int chroma_v(const unsigned char *p, int vfirst) { return p[1 - vfirst] - 128; }

void guard_measure(const unsigned char *iy, const unsigned char *iuv, const unsigned char *oy,
                   const unsigned char *ouv, int w, int h, int istride, int ostride,
                   int ivfirst, int ovfirst, float *s) {
  int hist[512];
  int i, x, y, n = 0, thr = 0, acc = 0;
  double cnt = 0, yi = 0, ui = 0, vi = 0, yo = 0, uo = 0, vo = 0;
  for (i = 0; i < 512; i++) hist[i] = 0;
  for (i = 0; i < 12; i++) s[i] = 0;
  for (y = 0; y < h; y += 8) {
    for (x = 0; x < w; x += 8) {
      int a = iy[y * istride + x], b = oy[y * ostride + x];
      const unsigned char *p = iuv + (y / 2) * istride + (x & ~1);
      int u, v, c;
      if (a < 40 || a > 235 || b < 24 || b > 248) continue;
      u = chroma_u(p, ivfirst); v = chroma_v(p, ivfirst);
      c = (u < 0 ? -u : u) + (v < 0 ? -v : v);
      hist[c]++;
      n++;
    }
  }
  s[2] = n;
  if (n < 400) return;
  for (thr = 0; thr < 511; thr++) { acc += hist[thr]; if (acc * 4 >= n) break; }
  if (thr > 24) thr = 24;
  s[1] = thr;
  for (y = 0; y < h; y += 8) {
    for (x = 0; x < w; x += 8) {
      int a = iy[y * istride + x], b = oy[y * ostride + x];
      const unsigned char *p = iuv + (y / 2) * istride + (x & ~1);
      const unsigned char *q = ouv + (y / 2) * ostride + (x & ~1);
      int u, v, c;
      if (a < 40 || a > 235 || b < 24 || b > 248) continue;
      u = chroma_u(p, ivfirst); v = chroma_v(p, ivfirst);
      c = (u < 0 ? -u : u) + (v < 0 ? -v : v);
      if (c > thr) continue;
      cnt += 1; yi += a; ui += u; vi += v; yo += b;
      uo += chroma_u(q, ovfirst); vo += chroma_v(q, ovfirst);
    }
  }
  if (cnt * 50 < n) return;
  s[0] = cnt; s[3] = yi / cnt; s[4] = ui / cnt; s[5] = vi / cnt;
  s[6] = yo / cnt; s[7] = uo / cnt; s[8] = vo / cnt;
}

void guard_apply(const unsigned char *oy, unsigned char *ouv, int w, int h, int stride, int vfirst,
                 float eu, float ev, float ymean) {
  int x, y;
  for (y = 0; y < h / 2; y++) {
    unsigned char *row = ouv + y * stride;
    const unsigned char *luma = oy + (2 * y) * stride;
    for (x = 0; x < w / 2; x++) {
      float f = luma[2 * x] / ymean, u, v;
      int iu, iv;
      if (f > 1.5f) f = 1.5f;
      u = row[2 * x + vfirst] - eu * f;
      v = row[2 * x + 1 - vfirst] - ev * f;
      iu = (int)(u + 0.5f); iv = (int)(v + 0.5f);
      row[2 * x + vfirst] = iu < 0 ? 0 : (iu > 255 ? 255 : iu);
      row[2 * x + 1 - vfirst] = iv < 0 ? 0 : (iv > 255 ? 255 : iv);
    }
  }
}
`;

function momentWhiteGuard(spool, withDma, log) {
  const module = new CModule(momentGuardSource);
  // A collected CModule frees its code; keep it referenced for the provider's lifetime.
  globalThis.__leicaMomentGuardModule = module;
  const measure = new NativeFunction(module.guard_measure, 'void',
    ['pointer', 'pointer', 'pointer', 'pointer', 'int', 'int', 'int', 'int', 'int', 'int', 'pointer']);
  const apply = new NativeFunction(module.guard_apply, 'void',
    ['pointer', 'pointer', 'int', 'int', 'int', 'int', 'float', 'float', 'float']);
  const stats = Memory.alloc(12 * 4);
  const round = value => Math.round(value * 100) / 100;
  return (stock, status, runMs) => {
    let settings = {enable: true, tolerance: 5, strength: 1};
    try { settings = {...settings, ...JSON.parse(File.readAllText(spool + '/moment-guard.json'))}; } catch (_) {}
    const {input, output, meta, number} = stock;
    const row = {atMs: Date.now(), frame: number, status, runMs, ...meta, enable: !!settings.enable,
      tolerance: settings.tolerance, strength: settings.strength, applied: false};
    if (status === 0) {
      withDma([input.fdY, input.fdUV, output.fdY, output.fdUV], true, () => {
        measure(input.y, input.uv, output.y, output.uv, input.width, input.height, input.stride, output.stride,
          input.format === 17 ? 1 : 0, output.format === 17 ? 1 : 0, stats);
        const s = Array.from({length: 9}, (_, i) => stats.add(i * 4).readFloat());
        row.samples = s[2];
        row.neutral = s[0];
        row.chromaLimit = s[1];
        if (s[0] > 0) {
          const du = s[7] - s[4], dv = s[8] - s[5], drift = Math.hypot(du, dv);
          const excess = drift > settings.tolerance ? (1 - settings.tolerance / drift) * settings.strength : 0;
          Object.assign(row, {inY: round(s[3]), inU: round(s[4]), inV: round(s[5]), outY: round(s[6]),
            outU: round(s[7]), outV: round(s[8]), driftU: round(du), driftV: round(dv), drift: round(drift),
            pullU: round(du * excess), pullV: round(dv * excess)});
          if (settings.enable && excess > 0) {
            apply(output.y, output.uv, output.width, output.height, output.stride, output.format === 17 ? 1 : 0,
              du * excess, dv * excess, Math.max(s[6], 16));
            row.applied = true;
          }
        }
      });
    }
    log('moment-guard', row);
    try {
      const file = new File(spool + '/moment-guard.log', 'a');
      try { file.write(JSON.stringify(row) + '\n'); } finally { file.close(); }
    } catch (_) {}
  };
}

function installMobileDcpTrial(config, cSource) {
  const log = (event, fields) => logMobileDcpTrial(config.variant, event, fields);
  const specs = {
    metadata: ['/odm/lib64/libcom.xiaomi.metadatautils.so', '3c38d5e1c4299ddc32bd8cd950c967ff'],
    aio: ['/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.mialgoallinone.so', 'd575eee6a1ea9bd83fb2ff5e3bc61f32'],
    legend: ['/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/com.xiaomi.plugin.legendST.so', '610bba80296baa57f128bbc721436157'],
    style: ['/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/libmialgo_styletrans.so', 'f785fa644b7e5d83b1d047efa44b742743b34934']
  };
  const required = (config.variant === 'A' ? ['metadata', 'aio'] : ['metadata', 'legend', 'style'])
    .map(name => specs[name][0]);
  function missingModules() {
    const mapped = new Set(Process.enumerateModules().map(m => m.path));
    return required.filter(path => !mapped.has(path));
  }
  const missing = missingModules();
  if (missing.length) {
    let active = true;
    const observer = Process.attachModuleObserver({onAdded(mod) {
      if (!required.includes(mod.path)) return;
      setImmediate(() => {
        if (!active || missingModules().length) return;
        active = false;
        observer.detach();
        try { installMobileDcpTrial(config, cSource); }
        catch (error) { log('setup-skipped', {reason: String(error)}); }
      });
    }});
    globalThis.leicaMobileDcpTrial = {observer};
    log('waiting-for-libraries', {missing});
    return;
  }

  function extent(address, bytes, access = 'r') {
    const canon = ptr('0x' + (BigInt(address.toString()) & 0x00ffffffffffffffn).toString(16));
    const range = Process.findRangeByAddress(canon);
    if (address.isNull() || bytes <= 0 || !range || !range.protection.includes(access) ||
        canon.add(bytes).compare(range.base.add(range.size)) > 0) throw Error('unmapped or incompatible buffer');
    return address;
  }

  function hex(address, length) {
    return mobileDcpHex(extent(address, length), length);
  }

  function exactModule(spec) {
    const modules = Process.enumerateModules().filter(m => m.path === spec[0]);
    if (modules.length !== 1) throw Error('expected library unavailable: ' + spec[0]);
    const mod = modules[0], b = extent(mod.base, 64);
    const off = Number(b.add(32).readU64()), size = b.add(54).readU16(), count = b.add(56).readU16();
    if (b.readU32() !== 0x464c457f || off > 4096 || size !== 56 || count > 32) throw Error('ELF header');
    for (let i = 0; i < count; i++) {
      const ph = extent(b.add(off + i * size), size);
      if (ph.readU32() !== 4) continue;
      const p = b.add(Number(ph.add(16).readU64())), n = Number(ph.add(40).readU64());
      if (n > 4096) throw Error('ELF note size');
      extent(p, n);
      for (let j = 0; j + 12 <= n;) {
        const q = p.add(j), a = q.readU32(), d = q.add(4).readU32();
        const next = 12 + Math.ceil(a / 4) * 4 + Math.ceil(d / 4) * 4;
        if (next > n - j) throw Error('ELF note extent');
        if (q.add(8).readU32() === 3 && a === 4 && q.add(12).readU32() === 0x00554e47) {
          if (d * 2 !== spec[1].length || hex(q.add(16), d) !== spec[1]) throw Error('unexpected Build ID: ' + mod.name);
          return mod;
        }
        j += next;
      }
    }
    throw Error('missing Build ID: ' + mod.name);
  }

  function entry(mod, offset, head) {
    const address = mod.base.add(offset);
    const actual = hex(address, head.length / 2), record = mobileDcpCheckedEntries.get(address.toString());
    if (actual !== head && !(record?.expected === head && record.hooked === actual))
      throw Error('entry mismatch: ' + mod.name + '+0x' + offset.toString(16));
    return address;
  }

  function image(request, base) {
    const map = extent(request.add(base), 24), node = map.readPointer(), sentinel = map.add(8);
    const count = Number(map.add(16).readU64());
    if (count < 1 || count > 8 || node.equals(sentinel)) throw Error('camera port map');
    const root = extent(sentinel.readPointer(), 24);
    if (!root.add(16).readPointer().equals(sentinel)) throw Error('camera port root');
    extent(node, 0x38);
    const start = node.add(0x28).readPointer(), end = node.add(0x30).readPointer();
    if (node.add(0x20).readU32() !== 0 || !end.equals(start.add(0x110))) throw Error('expected one image on port zero');
    extent(start, 0x110);
    return {header: start, format: start.readU32(), width: start.add(4).readU32(), height: start.add(8).readU32(),
      stride: start.add(0x38).readU32(), slice: start.add(0x3c).readU32(), planes: start.add(0x70).readU32(),
      fdY: start.add(0x74).readS32(), fdUV: start.add(0x78).readS32(),
      y: start.add(0x80).readPointer(), uv: start.add(0x88).readPointer()};
  }

  function describe(frame) {
    return {format: frame.format, width: frame.width, height: frame.height, stride: frame.stride, planes: frame.planes};
  }

  function checkRgb(frame, access) {
    if (frame.format !== 15 || frame.planes !== 1 || frame.width !== 4096 || frame.height !== 3072 ||
        frame.stride < frame.width * 6 || (frame.stride & 1) || frame.stride > 32768 ||
        frame.slice < frame.height || frame.slice > 4096 || frame.fdY < 0 || !frame.y.and(1).isNull())
      throw Error('RGB161616 layout ' + JSON.stringify(describe(frame)));
    extent(frame.y, (frame.height - 1) * frame.stride + 6 * frame.width, access);
  }

  function checkYuv(frame, access) {
    if (![17, 35].includes(frame.format) || frame.planes !== 2 || frame.width !== 4096 || frame.height !== 3072 ||
        frame.stride < frame.width || frame.stride > 8192 || frame.slice < frame.height || frame.slice > 4096 ||
        frame.fdY < 0 || frame.fdUV < 0) throw Error('YUV420 layout ' + JSON.stringify(describe(frame)));
    extent(frame.y, (frame.height - 1) * frame.stride + frame.width, access);
    extent(frame.uv, (frame.height / 2 - 1) * frame.stride + frame.width, access);
  }

  function decode(encoded) {
    const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
    const result = new Uint8Array(17 * 17 * 17 * 3 * 2);
    let value = 0, bits = 0, count = 0;
    for (const char of encoded) {
      if (char === '=') break;
      const digit = alphabet.indexOf(char);
      if (digit < 0) throw Error('table encoding');
      value = (value << 6) | digit;
      bits += 6;
      if (bits >= 8) { bits -= 8; result[count++] = (value >> bits) & 255; }
    }
    if (count !== result.length) throw Error('table size');
    const buffer = Memory.alloc(result.length);
    buffer.writeByteArray(result);
    return buffer;
  }

  function scopedMetadata(input, output, request = null) {
    const sources = [];
    for (const frame of [input, output]) {
      for (const offset of [0x40, 0x50]) {
        const meta = frame.header.add(offset).readPointer();
        if (!meta.isNull() && validMetadata(meta) && !sources.some(p => p.equals(meta))) sources.push(meta);
      }
    }
    if (request) {
      // The exact AllinOne V1 entry reads this request shared_ptr at +0x70.
      const meta = extent(request.add(0x70), 16).readPointer();
      if (!meta.isNull() && validMetadata(meta) && !sources.some(p => p.equals(meta))) sources.push(meta);
    }
    const inline = config.variant === 'I';
    const styleSource = sources.find(meta => scalar(meta, 'mode', 1) === 256 &&
      (inline ? [1, 3].includes(scalar(meta, 'style', 0)) : scalar(meta, 'style', 0) === 1));
    if (!styleSource || sources.some(meta => {
      const style = scalar(meta, 'style', 0);
      return style === 2 || (!inline && style === 3);
    })) throw Error('M9 capture metadata unavailable (' + sources.map(meta =>
      [scalar(meta, 'mode', 1), scalar(meta, 'style', 0)].join('/')).join(',') + ')');
    const first = (key, type) => sources.map(p => scalar(p, key, type)).find(v => v !== null) ?? null;
    const zoom = first('zoom', 2);
    const physical = [...new Set(sources.map(physicalId).filter(id => id !== null))];
    if (physical.length > 1) throw Error('conflicting physical cameras: ' + physical.join(','));
    const foci = sources.map(p => scalar(p, 'focal', 2)).filter(Number.isFinite);
    // Logical request metadata may retain the main lens focal length when the active camera changes.
    const lens = physical.length ? lenses.find(l => l.id === physical[0]) :
      lenses.find(l => foci.length && foci.every(f => Math.abs(f - l.focal) <= 0.06));
    if (!lens) throw Error('unsupported physical camera or focal lengths: ' + physical.join(',') + ' / ' + foci.join(','));
    const cct = sources.map(meta => scalar(meta, 'realCct', 1) ?? scalar(meta, 'realCct', 2))
      .concat(sources.map(meta => scalar(meta, 'oldCct', 1) ?? scalar(meta, 'oldCct', 2)),
              sources.map(readLegacyAwbCct))
      .find(value => Number.isFinite(value) && value >= 2000 && value <= 9500) ?? null;
    return {cct, focal: lens.focal, zoom, physical: lens.id, lens: lens.name, hdr: first('hdr', 0) ?? first('hdr', 1)};
  }

  // Style, mode, colour temperature and zoom of a stock frame, for the guard log only (never throws).
  function stockMetadata(input, output) {
    const sources = [];
    for (const frame of [input, output]) {
      for (const offset of [0x40, 0x50]) {
        try {
          const meta = frame.header.add(offset).readPointer();
          if (!meta.isNull() && validMetadata(meta) && !sources.some(p => p.equals(meta))) sources.push(meta);
        } catch (_) {}
      }
    }
    const first = (key, type) => {
      for (const meta of sources) {
        try { const value = scalar(meta, key, type); if (value !== null) return value; } catch (_) {}
      }
      return null;
    };
    return {style: first('style', 0), module: first('mode', 1), cct: first('realCct', 1) ?? first('realCct', 2),
      zoom: first('zoom', 2)};
  }

  function validMetadata(meta) {
    const canon = ptr('0x' + (BigInt(meta.toString()) & 0x00ffffffffffffffn).toString(16));
    const range = Process.findRangeByAddress(canon);
    return range !== null && range.protection.includes('r') && canon.add(0x80).compare(range.base.add(range.size)) <= 0;
  }

  function scalar(meta, key, type) {
    const value = find(meta, keys[key]);
    if (value[2] !== type || value[4].toString() !== '1' || value[5].isNull()) return null;
    const p = extent(value[5], type === 0 ? 1 : 4);
    return type === 0 ? p.readU8() : type === 1 ? p.readS32() : p.readFloat();
  }

  function physicalId(meta) {
    const value = find(meta, keys.physical), length = Number(value[4]);
    if (value[2] !== 0 || !Number.isInteger(length) || length < 1 || length > 8 || value[5].isNull()) return null;
    const bytes = new Uint8Array(extent(value[5], length).readByteArray(length));
    const end = bytes.indexOf(0);
    const id = bytes.subarray(0, end === -1 ? length : end);
    if (!id.length || id.some(byte => byte < 48 || byte > 57)) return null;
    return String.fromCharCode(...id);
  }

  function readLegacyAwbCct(meta) {
    const value = find(meta, keys.oldAwb), count = Number(value[4]);
    const typeBytes = [1, 4, 4, 8, 8, 8][value[2]];
    if (!typeBytes || !Number.isInteger(count) || count * typeBytes < 16 || value[5].isNull()) return null;
    return extent(value[5], 16).add(12).readU32();
  }

  function withDma(fds, write, action) {
    const opened = [], arg = Memory.alloc(8), flags = write ? 3 : 1;
    try {
      for (const fd of new Set(fds)) {
        arg.writeU64(flags);
        if (ioctl(fd, 0x40086200, arg) !== 0) throw Error('DMA sync start failed');
        opened.push(fd);
      }
      return action();
    } finally {
      for (const fd of opened) {
        arg.writeU64(flags | 4);
        if (ioctl(fd, 0x40086200, arg) !== 0) log('dma-end-failed', {fd});
      }
    }
  }

  function choice({physical, cct}) {
    if (!Number.isFinite(cct) || cct < 3700 || cct > 7000) throw Error('scene CCT outside calibrated trial range: ' + cct);
    return lenses.find(lens => lens.id === physical).rows
      .reduce((best, row) => Math.abs(row.cct - cct) < Math.abs(best.cct - cct) ? row : best);
  }

  function skipped(stage, error) {
    if (++skips <= 30) log('skipped', {stage, reason: String(error)});
  }

  const meta = exactModule(specs.metadata);
  const find = new NativeFunction(entry(meta, 0xdf30, '3f2303d5ff0301d1fd7b01a9f51300f9'),
    ['uint', 'uint', 'int', 'uint', 'uint64', 'pointer'], ['pointer', 'pointer']);
  const keys = Object.fromEntries(Object.entries({mode: 'xiaomi.app.module', style: 'com.xiaomi.sessionparams.legendMode',
    focal: 'android.lens.focalLength', zoom: 'android.control.zoomRatio', physical: 'android.logicalMultiCamera.activePhysicalId',
    realCct: 'com.xiaomi.camera.statsawb.realCCT',
    oldCct: 'org.quic.camera2.statsconfigs.AWBFrameControlCCT',
    oldAwb: 'com.qti.stats.internal.perFrame.frameControl.AWBFrameControl',
    hdr: 'com.xiaomi.ultraHDR.enabled'}).map(([k, v]) => [k, Memory.allocUtf8String(v)]));
  const ioctl = new NativeFunction(Module.getGlobalExportByName('ioctl'), 'int', ['int', 'ulong', '...', 'pointer']);
  const code = new CModule(cSource);
  const lenses = Object.entries(config.lenses).map(([id, lens]) => ({
    id, focal: lens.focal, name: lens.name, rows: lens.rows.map(row => ({cct: row.cct, data: decode(row.data)}))
  }));
  const hooks = [], prepared = new Map(), pending = new Map();
  let skips = 0, loaded = false, replacement = null;

  if (config.variant === 'I') {
    const spool = '/data/vendor/camera/leica-anycam-trial';
    const legend = exactModule(specs.legend), style = exactModule(specs.style);
    const pending = new Map(), claimed = new Set();
    const copy = new NativeFunction(code.copy_yuv, 'void', ['pointer', 'pointer', 'pointer', 'pointer', 'uint', 'uint', 'uint', 'int']);
    const run = entry(style, 0x4751d4, 'ff4306d1fd7b14a9fcab00f9f85f16a9');
    const original = new NativeFunction(run, 'int', ['pointer', 'pointer']);
    const stockFrames = new Map();
    const guard = momentWhiteGuard(spool, withDma, log);
    replacement = new NativeCallback(function (handle, params) {
      const thread = Process.getCurrentThreadId();
      const frame = pending.get(thread);
      if (!frame) {
        // Stock Xiaomi pipeline: run the original model, then keep its output white point
        // within the guard's tolerance of the model input (the phone's own AWB).
        const stock = stockFrames.get(thread);
        if (!stock) return original(handle, params);
        const started = Date.now();
        const status = original(handle, params);
        try {
          extent(params, 0x30);
          if (!params.readPointer().equals(stock.input.y) || !params.add(0x18).readPointer().equals(stock.output.y))
            throw Error('StyleTrans planes differ from the Legend request');
          guard(stock, status, Date.now() - started);
        } catch (error) { log('moment-guard-error', {reason: String(error)}); }
        return status;
      }
      const {input, output, token, number, info, base, mode} = frame;
      try {
        if (frame.contractError) throw frame.contractError;
        extent(params, 0x30);
        if (!params.readPointer().equals(input.y) || !params.add(8).readPointer().equals(input.uv) ||
            params.add(0x10).readS32() !== input.fdY || params.add(0x14).readS32() !== input.fdUV ||
            !params.add(0x18).readPointer().equals(output.y) || !params.add(0x20).readPointer().equals(output.uv) ||
            params.add(0x28).readS32() !== output.fdY || params.add(0x2c).readS32() !== output.fdUV)
          throw Error('StyleTrans plane or FD mismatch');
        if (mode === null && (!info.lens || !Number.isFinite(info.zoom) || ![0, 1].includes(info.hdr)))
          throw Error('Inline trial requires a known rear lens, zoom ratio and JPEG mode');
        // Double-DCP and stock are separate pipelines: a double-DCP frame never falls back to
        // the stock StyleTrans model. Wait for the worker while it reports progress
        // (heartbeat in <token>.alive), up to a hard cap, instead of a fixed deadline.
        const readNumber = name => { try { return Number(File.readAllText(base + name).trim()); } catch (_) { return NaN; } };
        const started = Date.now(), cap = started + 90000;
        let produced = null, workerFailed = false, lastBeat = 0;
        do {
          try { produced = JSON.parse(File.readAllText(base + '.ready')); } catch (_) {}
          if (produced !== null) break;
          try { workerFailed = File.readAllText(base + '.failed').length > 0; } catch (_) {}
          if (workerFailed) break;
          const beat = readNumber('.alive');
          if (beat > 0) lastBeat = beat;
          // Without any heartbeat after 20 s, or a stale one, the worker is gone.
          if (lastBeat === 0 ? Date.now() - started > 20000 : Date.now() - lastBeat > 8000) break;
          Thread.sleep(0.04);
        } while (Date.now() < cap);
        if (produced !== null && produced.token === token && produced.frame === number &&
            (mode === null || produced.mode === mode) &&
            produced.width === input.width && produced.height === input.height) {
          const bytes = File.readAllBytes(base + '.nv12');
          const pixels = input.width * input.height;
          if (bytes.byteLength !== pixels * 3 / 2) throw Error('Rendered NV12 length mismatch');
          const data = Memory.alloc(bytes.byteLength);
          data.writeByteArray(bytes);
          checkYuv(output, 'w');
          withDma([output.fdY, output.fdUV], true, () => copy(data, data.add(pixels), output.y, output.uv,
            output.width, output.height, output.stride, output.format === 17 ? 1 : 0));
          log('anycam-replaced-styletrans', {token, frame: number, mode: produced.mode, waitMs: Date.now() - started, ...info});
          try { File.writeAllText(base + '.consumed', String(number)); } catch (_) {}
          return 0;
        }
        throw Error(workerFailed ? 'AnyCam worker failed after its retries' : 'AnyCam worker stopped responding');
      } catch (error) {
        if (mode === null) {
          log('inline-model-fallback', {token, frame: number, reason: String(error), ...info});
          return original(handle, params);
        }
        // Last resort for a double-DCP frame: deliver the neutral AISP input unchanged (no
        // stock Leica model) so the shot is never lost or saved as an empty green frame.
        // The camera reports this shot as degraded.
        log('anycam-capture-degraded', {token, frame: number, mode, reason: String(error), ...info});
        try {
          checkYuv(input, 'r');
          checkYuv(output, 'w');
          const pixels = input.width * input.height, packed = Memory.alloc(pixels * 3 / 2);
          withDma([input.fdY, input.fdUV, output.fdY, output.fdUV], true, () => {
            for (let j = 0; j < input.height; j++)
              Memory.copy(packed.add(j * input.width), input.y.add(j * input.stride), input.width);
            for (let j = 0; j < input.height / 2; j++)
              Memory.copy(packed.add(pixels + j * input.width), input.uv.add(j * input.stride), input.width);
            copy(packed, packed.add(pixels), output.y, output.uv, output.width, output.height, output.stride,
              input.format === output.format ? 0 : 1);
          });
          try { File.writeAllText(base + '.degraded', String(error)); } catch (_) {}
          return 0;
        } catch (copyError) {
          log('anycam-capture-rejected', {token, frame: number, mode, reason: String(copyError), ...info});
          try { File.writeAllText(base + '.rejected', String(copyError)); } catch (_) {}
          return -1;
        }
      }
      return original(handle, params);
    }, 'int', ['pointer', 'pointer']);
    hooks.push(Interceptor.attach(entry(legend, 0x9288, '3f2303d5fd7bbaa9fc6f01a9fa6702a9'), {
      onEnter(args) {
        // Bind this frame to the oldest captured shot that has not reached this stage yet
        // (capture order), falling back to the armed request.
        let token = null;
        const exists = name => { try { File.readAllText(spool + '/' + name); return true; } catch (_) { return false; } };
        try {
          for (const line of File.readAllText(spool + '/queue').split(/\r?\n/)) {
            const t = line.trim();
            if (/^[0-9a-f]{16}$/.test(t) && !claimed.has(t) && exists(t + '.json') && !exists(t + '.style')) { token = t; break; }
          }
        } catch (_) {}
        if (token === null) {
          try { token = File.readAllText(spool + '/request').trim(); } catch (_) { token = null; }
          if (token !== null && (!/^[0-9a-f]{16}$/.test(token) || claimed.has(token))) token = null;
          if (token === null) {
            // No AnyCam shot: the stock model renders this frame and the white guard checks it.
            try {
              const request = extent(args[1], 0x4c), input = image(request, 0), output = image(request, 0x18);
              checkYuv(input, 'r');
              checkYuv(output, 'w');
              const thread = Process.getCurrentThreadId();
              if (!pending.has(thread) && !stockFrames.has(thread)) {
                stockFrames.set(thread, {input, output, number: request.add(0x48).readU32(), meta: stockMetadata(input, output)});
                this.stockThread = thread;
              }
            } catch (error) { skipped('Stock LegendV1', error); }
            return;
          }
        }
        claimed.add(token);
        if (claimed.size > 64) claimed.delete(claimed.values().next().value);
        const base = spool + '/' + token, thread = Process.getCurrentThreadId();
        if (pending.has(thread)) return;
        let mode = null;
        try {
          const requested = File.readAllText(base + '.mode').trim();
          if (/^(m9|m10r|m240p|fuji|oppo|arri|x2d|film)$/.test(requested)) mode = requested;
        } catch (_) {}
        try {
          const request = extent(args[1], 0x4c), input = image(request, 0), output = image(request, 0x18);
          checkYuv(input, 'r');
          checkYuv(output, 'w');
          const number = request.add(0x48).readU32();
          let info;
          try { info = scopedMetadata(input, output); }
          catch (metaError) {
            if (mode === null) throw metaError;
            // The worker identifies lens and zoom from the RAW and the capture result instead.
            info = {lens: null, zoom: null, hdr: null, metadataError: String(metaError)};
          }
          File.writeAllText(base + '.style', JSON.stringify({token, frame: number, info, width: input.width, height: input.height, atMs: Date.now()}));
          log('inline-style-frame', {token, frame: number, ...info});
          pending.set(thread, {token, number, input, output, info, base, mode});
          this.anyCamThread = thread;
        } catch (error) {
          if (mode === null) { skipped('Inline LegendV1', error); return; }
          // A double-DCP frame whose metadata cannot be bound still must not get the stock
          // model: StyleTrans takes the degraded path for it.
          pending.set(thread, {token, mode, base, contractError: error});
          this.anyCamThread = thread;
          try { File.writeAllText(base + '.rejected', String(error)); } catch (_) {}
        }
      },
      onLeave(retval) {
        if (this.anyCamThread !== undefined) pending.delete(this.anyCamThread);
        if (this.stockThread !== undefined) stockFrames.delete(this.stockThread);
      }
    }));
    Interceptor.replace(run, replacement);
    globalThis.leicaMobileDcpTrial = {code, hooks, replacement};
    log('ready', {pid: Process.id, inline: true});
    return;
  }

  if (config.variant === 'A') {
    const aio = exactModule(specs.aio);
    const processRequest = entry(aio, 0x2741c, '3f2303d5fd7bbaa9fc6f01a9fa6702a9');
    if (!mobileDcpCheckedEntries.has(processRequest.toString())) throw Error('AllinOne ABI bridge unavailable');
    const apply = new NativeFunction(code.dcp_apply, 'void', ['pointer', 'uint', 'uint', 'uint', 'pointer']);
    mobileDcpAllinOneResult = (request, status) => {
      if (status !== 0) return;
      try {
        const output = image(request, 0x18);
        if (output.format !== 15) return;
        const input = image(request, 0), info = scopedMetadata(input, output, request);
        checkRgb(output, 'w');
        const table = choice(info), start = Date.now();
        withDma([output.fdY], true, () => apply(output.y, output.width, output.height, output.stride, table.data));
        log('dcp-applied', {...describe(output), ...info, tableCct: table.cct, elapsedMs: Date.now() - start});
      } catch (error) { skipped('AllinOne', error); }
    };
    loaded = true;
  } else {
    const legend = exactModule(specs.legend), style = exactModule(specs.style);
    const render = new NativeFunction(code.anycam_render, 'void', ['pointer', 'uint', 'uint', 'uint', 'pointer', 'pointer', 'pointer']);
    const copy = new NativeFunction(code.copy_yuv, 'void', ['pointer', 'pointer', 'pointer', 'pointer', 'uint', 'uint', 'uint', 'int']);
    const run = entry(style, 0x4751d4, 'ff4306d1fd7b14a9fcab00f9f85f16a9');
    const original = new NativeFunction(run, 'int', ['pointer', 'pointer']);
    const cacheKey = (frame, number) => frame.y.toString() + ':' + frame.fdY + ':' + number;
    replacement = new NativeCallback(function (handle, params) {
      const frame = pending.get(Process.getCurrentThreadId());
      if (frame) {
        try {
          const data = frame.data, dest = frame.output, source = frame.input;
          extent(params, 0x30);
          if (params.readPointer().equals(source.y) && params.add(8).readPointer().equals(source.uv) &&
              params.add(0x10).readS32() === source.fdY && params.add(0x14).readS32() === source.fdUV &&
              params.add(0x18).readPointer().equals(dest.y) && params.add(0x20).readPointer().equals(dest.uv) &&
              params.add(0x28).readS32() === dest.fdY && params.add(0x2c).readS32() === dest.fdUV) {
            checkYuv(dest, 'w');
            withDma([dest.fdY, dest.fdUV], true, () => copy(data.y, data.uv, dest.y, dest.uv, dest.width,
              dest.height, dest.stride, dest.format === 17 ? 1 : 0));
            log('anycam-replaced-styletrans', {frame: data.number, ...data.info, tableCct: data.tableCct,
              prepareMs: data.elapsedMs, ...describe(dest)});
            return 0;
          }
          throw Error('DIPS plane or fd mismatch');
        } catch (error) { skipped('StyleTrans', error); }
      }
      return original(handle, params);
    }, 'int', ['pointer', 'pointer']);
    try {
      hooks.push(Interceptor.attach(entry(legend, 0x9288, '3f2303d5fd7bbaa9fc6f01a9fa6702a9'), {
        onEnter(args) {
          try {
            const request = extent(args[1], 0x4c), input = image(request, 0);
            const id = cacheKey(input, request.add(0x48).readU32()), data = prepared.get(id);
            if (!data) return;
            prepared.delete(id);
            if (input.format !== data.format || !input.uv.equals(data.inputUV) || input.fdUV !== data.inputFdUV) return;
            const output = image(request, 0x18), thread = Process.getCurrentThreadId();
            if (pending.has(thread)) return;
            this.thread = thread;
            pending.set(thread, {data, input, output});
          } catch (error) { skipped('LegendV1', error); }
        },
        onLeave() { if (this.thread !== undefined) pending.delete(this.thread); }
      }));
      Interceptor.replace(run, replacement);
      mobileDcpB2y = {
        prepare(args) {
          try {
            const name = extent(args[0].add(0xb8), 24), tag = name.readU8();
            const len = (tag & 1) ? Number(name.add(8).readU64()) : tag >>> 1;
            if (!Number.isInteger(len) || len <= 0 || len > 80) return;
            const chars = (tag & 1) ? name.add(16).readPointer() : name.add(1);
            if (extent(chars, len).readUtf8String(len) !== 'BayerRaw2YuvInstanceForRGB') return;
            const request = extent(args[1], 0x4c), input = image(request, 0), output = image(request, 0x18);
            const info = scopedMetadata(input, output);
            checkRgb(input, 'r');
            const table = choice(info), start = Date.now(), size = input.width * input.height;
            const y = Memory.alloc(size + size / 2), uv = y.add(size);
            withDma([input.fdY], false, () => render(input.y, input.width, input.height, input.stride, table.data, y, uv));
            return {y, uv, info, tableCct: table.cct, elapsedMs: Date.now() - start, number: request.add(0x48).readU32(), request};
          } catch (error) { skipped('B2Y', error); }
        },
        complete(row, status) {
          if (!row || status !== 0) return;
          try {
            const output = image(row.request, 0x18);
            checkYuv(output, 'r');
            const id = cacheKey(output, row.number);
            while (prepared.size >= 2) prepared.delete(prepared.keys().next().value);
            prepared.set(id, {...row, format: output.format, inputUV: output.uv, inputFdUV: output.fdUV});
            setTimeout(() => prepared.delete(id), 7500);
            log('anycam-frame-prepared', {frame: row.number, ...row.info, tableCct: row.tableCct, elapsedMs: row.elapsedMs});
          } catch (error) { skipped('B2Y output', error); }
        }
      };
      loaded = true;
    } catch (error) {
      for (const hook of hooks) hook.detach();
      throw error;
    }
  }
  globalThis.leicaMobileDcpTrial = {code, lenses, hooks, replacement};
  if (loaded) log('ready', {pid: Process.id, lenses: lenses.map(lens => lens.name)});
}
