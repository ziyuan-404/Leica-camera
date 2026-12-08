// Export only an explicitly armed, validated RawPack input before compression and encryption.
const anyCamCaptureDir = '/data/vendor/camera/leica-anycam-trial';
let anyCamLastCapture = '';

function exportAnyCamCapture(contract) {
  let token;
  try { token = File.readAllText(anyCamCaptureDir + '/request').trim(); }
  catch (_) { return; }
  if (!/^[0-9a-f]{16}$/.test(token) || token === anyCamLastCapture) return;
  anyCamLastCapture = token;
  const {c, input} = contract;
  const base = anyCamCaptureDir + '/' + token;
  const writeLog = new NativeFunction(Module.getGlobalExportByName('__android_log_write'),
    'int', ['int', 'pointer', 'pointer']);
  const log = (event, fields) => writeLog(4, Memory.allocUtf8String('LeicaAnyCam'),
    Memory.allocUtf8String(JSON.stringify({event, token, ...fields})));
  try {
    const bytes = input.data.readByteArray(input.bytes);
    if (bytes === null || bytes.byteLength !== 4096 * 3072 * 2) throw Error('RAW16 length mismatch');
    const output = new File(base + '.raw16', 'wb');
    try { output.write(bytes); }
    finally { output.close(); }
    const fields = {sensor: c.route.role, bayer: ['RGGB', 'GRBG', 'BGGR', 'GBRG'][c.physicalBayer],
      width: 4096, height: 3072, black: c.blackLevels, white: c.whiteLevels, packedAtMs: Date.now()};
    const preStyle = typeof anyCamSourceAwbSnapshot === 'function' ? anyCamSourceAwbSnapshot(fields.packedAtMs) : [];
    File.writeAllText(base + '.json', JSON.stringify({...fields, preStyleAwb: preStyle}));
    // Burst: frames reach the later Legend/StyleTrans stage in capture order, while the
    // armed request already names the next shot. Record the capture order for that stage.
    const queue = new File(anyCamCaptureDir + '/queue', 'a');
    try { queue.write(token + '\n'); }
    finally { queue.close(); }
    log('raw-copied-before-pack', {...fields, preStyleRows: preStyle.length});
  } catch (error) {
    log('raw-copy-skipped', {reason: String(error)});
  }
}
