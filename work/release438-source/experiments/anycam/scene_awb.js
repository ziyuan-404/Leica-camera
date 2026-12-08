// Capture the AWB manager's unmodified scene estimate at the start of OverrideAlgoOutput.
// Guard each supported binary independently. The code only reads native camera state.
const anyCamPreStyleFrames = new Map();
const anyCamAwbSources = [
  {path: '/odm/lib64/camera/components/libawbcore.so', source: 'sensor-awb',
   build: 'df 2a 18 bc e8 37 91 8f ce 15 9d 09 92 df e3 ce 85 87 4e be',
   entry: 0x1c9b2c, head: 'ff8301d1f51b00f9f44f04a9fd7b05a9',
   camera: 0x3a8, request: 0x3b0, gains: 0x8d0, cct: 0xa0c},
  {path: '/data/vendor/camera/leica-moment-nezha28/official-awb/lib/libawbcore.so', source: 'private-awb',
   build: 'fc b3 c5 d9 b1 86 52 08 60 52 dd 37 5b 6a 71 1d ac fd e8 b5',
   entry: 0x1f4714, head: 'ff0302d1f72300f9f65705a9f44f06a9',
   camera: 0x488, request: 0x490, gains: 0x9d4, cct: 0xb10}
];
const anyCamAwbHooks = [];

function anyCamAwbHex(address, length) {
  return Array.from(new Uint8Array(address.readByteArray(length)), value =>
    value.toString(16).padStart(2, '0')).join('');
}

for (const spec of anyCamAwbSources) {
  const core = Process.enumerateModules().find(module => module.path === spec.path);
  if (!core || Process.arch !== 'arm64') continue;
  const entry = core.base.add(spec.entry);
  if (!Memory.scanSync(core.base, 0x1000, spec.build).length || anyCamAwbHex(entry, 16) !== spec.head) {
    send({event: 'anycam-source-awb-unavailable', source: spec.source, reason: 'AWB core ABI mismatch'});
    continue;
  }
  anyCamAwbHooks.push(Interceptor.attach(entry, {
    onEnter(args) {
      const manager = args[0].add(0x10).readPointer();
      if (manager.isNull()) return;
      const request = manager.add(spec.request).readU64().toString();
      const camera = manager.add(spec.camera).readU32();
      const cct = manager.add(spec.cct).readU32();
      const gains = [0, 4, 8].map(offset => manager.add(spec.gains + offset).readFloat());
      if (request === '0' || cct < 1800 || cct > 15000 ||
          gains.some(value => !Number.isFinite(value) || value <= 0 || value > 32)) return;
      const key = spec.source + ':' + camera + ':' + request;
      anyCamPreStyleFrames.set(key, {request, camera, cct, gains, source: spec.source, atMs: Date.now()});
      if (anyCamPreStyleFrames.size > 500) anyCamPreStyleFrames.delete(anyCamPreStyleFrames.keys().next().value);
    }
  }));
  send({event: 'anycam-source-awb-ready', source: spec.source, requestOffset: spec.request, gainOffset: spec.gains});
}

function anyCamSourceAwbSnapshot(packedAtMs) {
  return [...anyCamPreStyleFrames.values()].filter(row => packedAtMs - row.atMs >= 0 && packedAtMs - row.atMs <= 15000);
}
