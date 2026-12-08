#!/usr/bin/env python3
"""Fix the private Hongkong tag resolver's verified adapter ABI callsite."""
from pathlib import Path
import hashlib
import json
import subprocess
from check_legend_preview_original import elf

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'evidence/leica-moment-nezha28/resume-20261008'
source = OUT / 'source18-adapter/vendor/lib64/libmicamera_adapter.so'
target = ROOT / 'evidence/leica-moment-nezha28/phone-integration/target-adapter.so'
wrapper = OUT / 'source18-filter/vendor/lib64/libmetatagwrapper.so'
method = '_ZN7adapter21QcomCustomizationImpl15convertNameToIdEPKcPj'
records = []
for path, expected, slot in [(source, 'd6cd36dce3ce646695708632bb5ff8c12f04a1615b754410cb802769866ad557', 0x40),
                            (target, '4194931e4a68da530a2256d4dfaf0344d1602aa814951b0d90b0707a18bb5544', 0x48)]:
    data, bid, symbols, relocs, read = elf(path)
    assert hashlib.sha256(data).hexdigest() == expected
    symbols = dict(symbols)
    table = symbols['_ZTVN7adapter21QcomCustomizationImplE'] + 16
    assert relocs[table + slot]['symbol'] == method
    records.append(dict(path=str(path), buildId=bid, slot=slot, method=method))
data, bid, symbols, relocs, read = elf(wrapper)
assert read(0xc13c, 24).hex() == '080040f9377b78f8a21300d1082140f9e10317aa00013fd6'
# There is exactly one indirect tag query in this constructor. Other indirect
# calls initialize/get the adapter manager and keep their matching ABI slots.
assert data.count(bytes.fromhex('082140f9')) == 1
base = (OUT / 'snapshot-combined-v90.js').read_text()
assert hashlib.sha256(base.encode()).hexdigest() == '907e47934cbbd7d66ed069d24f9c99b3a9c203553226264e59380270c1af10f0'
anchor = '   const m=privateFactoryModule(file.path,file.buildId);\n   if(!file.alias)continue;'
assert base.count(anchor) == 1
fix = '''   if(group.name==='hongkong'&&file.file==='libmetatagwrapper.so'){
    const adapter=privateFactoryModule('/odm/lib64/libmicamera_adapter.so','f4102df939c721f23ee9691c3afe5222');
    const query=adapter.getExportByName('_ZN7adapter21QcomCustomizationImpl15convertNameToIdEPKcPj');
    if(!adapter.base.add(0xc0438).readPointer().equals(query))throw Error('Target adapter query slot');
    const site=m.base.add(0xc148);
    if(privateFactoryHex(m.base.add(0xc13c),24)!=='080040f9377b78f8a21300d1082140f9e10317aa00013fd6')throw Error('Source tag-query callsite');
    Memory.patchCode(site,4,p=>p.writeByteArray([0x08,0x25,0x40,0xf9]));
    if(privateFactoryHex(site,4)!=='082540f9')throw Error('Private tag-query slot correction');
    send({event:'hongkong-tag-query-abi-fixed',sourceSlot:64,targetSlot:72,algorithmChanged:false});
   }
'''
bundle = base.replace(anchor, anchor.replace('   if(!file.alias)continue;', fix + '   if(!file.alias)continue;'))
assert bundle.replace(fix, '', 1) == base
path = OUT / 'snapshot-combined-v91.js'
path.write_text(bundle)
subprocess.run(['node', '--check', str(path)], check=True)
report = dict(passed=True, adapters=records, wrapperBuildId=bid, changedInstructionVA='0xc148',
              original='082140f9', corrected='082540f9', originalComponentsOtherwiseUnchanged=True,
              sha256=hashlib.sha256(bundle.encode()).hexdigest(), deviceVerified=False)
(OUT / 'snapshot-combined-v91.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
