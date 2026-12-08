'use strict';

// One-shot, read-only inspection of two known HDSR string RVAs.
// No hooks, writes, protection changes, or automatic polling.
const harboPathInspectSpec = {
  modulePath: '/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_hdsr_sr.so',
  buildId: '9981c82ca9f85707d462979a94594ce2bb0803f2',
  expectedSourceSha256: 'f323c95e7ddcf420a27b6ddb13b2651f64176498f0c88990013103f5c82676e4',
  maxBytes: 96,
  fields: [
    {name: 'harbo-config', rva: 0x2b0b99},
    {name: 'hdsr-config', rva: 0x18a5fc}
  ]
};

let harboPathInspectAttempted = false;
let harboPathInspectResult = null;
let harboPathInspectStopped = false;

function harboPathHex(address, length) {
  return Array.from(new Uint8Array(address.readByteArray(length)),
    value => value.toString(16).padStart(2, '0')).join('');
}

function harboPathAscii(bytes, length) {
  let value = '';
  for (let index = 0; index < length; index++) {
    if (bytes[index] > 0x7f) throw new Error('non-ASCII byte in path string');
    value += String.fromCharCode(bytes[index]);
  }
  return value;
}

function harboPathBuildId(module) {
  const base = module.base;
  if (base.readU32() !== 0x464c457f || base.add(4).readU8() !== 2 || base.add(5).readU8() !== 1)
    throw new Error('expected ELF64 little-endian');
  const offset = Number(base.add(32).readU64());
  const entrySize = base.add(54).readU16();
  const count = base.add(56).readU16();
  if (offset > 4096 || entrySize !== 56 || count > 32) throw new Error('ELF header bound');
  for (let index = 0; index < count; index++) {
    const header = base.add(offset + index * entrySize);
    if (header.readU32() !== 4) continue;
    const va = Number(header.add(16).readU64());
    const size = Number(header.add(40).readU64());
    if (size > 4096) throw new Error('ELF note bound');
    for (let cursor = 0; cursor + 12 <= size;) {
      const note = base.add(va + cursor);
      const nameSize = note.readU32();
      const descSize = note.add(4).readU32();
      const type = note.add(8).readU32();
      const next = 12 + ((nameSize + 3) & ~3) + ((descSize + 3) & ~3);
      if (next < 12 || next > size - cursor) throw new Error('malformed ELF note');
      if (type === 3 && nameSize === 4 && note.add(12).readU32() === 0x00554e47 &&
          descSize >= 8 && descSize <= 32) return harboPathHex(note.add(16), descSize);
      cursor += next;
    }
  }
  throw new Error('GNU BuildID absent');
}

function harboPathExactModule() {
  const matches = Process.enumerateModules().filter(module => module.path === harboPathInspectSpec.modulePath);
  if (matches.length !== 1) throw new Error('exact module path count: ' + matches.length);
  const module = matches[0];
  const actualBuildId = harboPathBuildId(module);
  if (actualBuildId !== harboPathInspectSpec.buildId)
    throw new Error('BuildID mismatch: ' + actualBuildId);
  return {module, actualBuildId};
}

function harboPathInspectField(module, field) {
  const result = {name:field.name, rva:'0x' + field.rva.toString(16)};
  if (field.rva < 0 || field.rva + harboPathInspectSpec.maxBytes > module.size) {
    result.error = 'RVA range exceeds module';
    return result;
  }
  const address = module.base.add(field.rva);
  result.address = address.toString();
  const range = Process.findRangeByAddress(address);
  if (!range) {
    result.error = 'RVA is not mapped';
    return result;
  }
  const offset = address.sub(range.base).toUInt32();
  const remaining = range.size - offset;
  result.mapping = {base:range.base.toString(), size:range.size, protection:range.protection};
  if (remaining <= 0 || offset >= range.size) {
    result.error = 'invalid mapping bounds';
    return result;
  }
  if (!range.protection.includes('r')) {
    result.error = 'mapping is not readable';
    return result;
  }

  const byteCount = Math.min(harboPathInspectSpec.maxBytes, remaining,
    module.size - field.rva);
  try {
    const bytes = new Uint8Array(address.readByteArray(byteCount));
    result.rawHex = Array.from(bytes,
      value => value.toString(16).padStart(2, '0')).join('');
    result.rawLength = byteCount;
    const nulIndex = bytes.indexOf(0);
    result.cStringTerminated = nulIndex !== -1;
    result.cStringReadLimit = byteCount;
    if (nulIndex === -1) {
      result.cString = null;
    } else {
      result.cStringLength = nulIndex;
      result.cString = harboPathAscii(bytes, nulIndex);
    }
  } catch (error) {
    result.rawReadError = String(error);
  }
  return result;
}

function harboPathLoad() {
  if (harboPathInspectAttempted) throw new Error('one-shot load already attempted');
  if (harboPathInspectStopped) throw new Error('probe already stopped');
  harboPathInspectAttempted = true;
  if (Process.arch !== 'arm64' || Process.pointerSize !== 8)
    throw new Error('expected arm64 / 64-bit process');
  const {module, actualBuildId} = harboPathExactModule();
  const result = {
    event:'harbo-path-rva-inspection', readOnly:true, hooksInstalled:false,
    writesPerformed:false, protectionChanges:false, pid:Process.id,
    sourceSha256Reference:harboPathInspectSpec.expectedSourceSha256,
    sha256Meaning:'expected on-disk source identity; runtime check uses exact path and BuildID',
    module:{path:module.path, name:module.name, base:module.base.toString(), size:module.size,
      buildId:actualBuildId},
    fields:harboPathInspectSpec.fields.map(field => harboPathInspectField(module, field))
  };
  harboPathInspectResult = result;
  send(result);
  return result;
}

function harboPathStats() {
  return {active:!!harboPathInspectResult && !harboPathInspectStopped,
    attempted:harboPathInspectAttempted, completed:!!harboPathInspectResult,
    stopped:harboPathInspectStopped, result:harboPathInspectResult};
}

function harboPathStop() {
  harboPathInspectStopped = true;
  return {readOnly:true, hooksDetached:0, requiresProviderRestartBeforeScriptUnload:false,
    result:harboPathInspectResult};
}

rpc.exports = {load:harboPathLoad, stats:harboPathStats, stop:harboPathStop};
