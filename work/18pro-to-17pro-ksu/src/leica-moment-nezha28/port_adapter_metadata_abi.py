#!/usr/bin/env python3
"""Bind Nezha adapter's seven metadata export calls with zero flags to target ABI."""
import hashlib
import io
import json
from pathlib import Path
import struct
from elftools.elf.elffile import ELFFile

TASK=Path(__file__).resolve().parents[2]
OUT=TASK/'evidence/leica-moment-nezha28/phone-integration'
SOURCE=TASK/'src/nezha28-native/odm/lib64/libmicamera_adapter.so'
OLD=b'_ZNK10MiMetadata26toAndroidMetaWithoutExtTagEi'
NEW=b'_ZNK10MiMetadata26toAndroidMetaWithoutExtTagEv'

def main():
    raw=SOURCE.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='1e923603fb4a94f300cf792122aab189bf143bbd34e47e6782a83ca332de6b18'
    elf=ELFFile(io.BytesIO(raw)); text=elf.get_section_by_name('.text'); code=text.data()
    calls=[]
    for i in range(0,len(code)-3,4):
        instruction=struct.unpack_from('<I',code,i)[0]
        if instruction & 0xfc000000 != 0x94000000:continue
        imm=instruction & 0x3ffffff
        if imm & (1<<25):imm-=1<<26
        address=text['sh_addr']+i
        if address+imm*4==0xc64e8:
            assert i>=4 and struct.unpack_from('<I',code,i-4)[0]==0x2a1f03e1, 'Nonzero metadata flags require real adapter'
            calls.append(address)
    assert calls==[0x60444,0x64388,0x64958,0x666dc,0x66810,0x668d8,0x66910]
    dynstr=elf.get_section_by_name('.dynstr'); strings=dynstr.data()
    assert strings.count(OLD+b'\0')==1 and len(OLD)==len(NEW)
    imported=elf.get_section_by_name('.dynsym').get_symbol_by_name(OLD.decode())
    assert len(imported)==1 and imported[0]['st_shndx']=='SHN_UNDEF'
    target=(OUT/'target-metadatautils.so').read_bytes()
    assert hashlib.sha256(target).hexdigest()=='423f0e64f6ce0043c372d2dc37aa0df8ea680480913f2d155df2d7a29babad25'
    target_elf=ELFFile(io.BytesIO(target))
    assert target_elf.get_section_by_name('.dynsym').get_symbol_by_name(NEW.decode())[0]['st_shndx']!='SHN_UNDEF'
    # Both target conversion attempts explicitly pass zero to its wrapper.
    load=next(s for s in target_elf.iter_segments() if s['p_type']=='PT_LOAD' and s['p_vaddr']<=0x10f00<s['p_vaddr']+s['p_filesz'])
    for address in [0x10f00,0x10f50]:
        assert struct.unpack_from('<I',target,load['p_offset']+address-load['p_vaddr'])[0]==0x2a1f03e1
    result=bytearray(raw); offset=dynstr['sh_offset']+strings.index(OLD+b'\0')
    result[offset:offset+len(OLD)]=NEW
    assert sum(a!=b for a,b in zip(raw,result))==1
    patched=ELFFile(io.BytesIO(result))
    assert patched.get_section_by_name('.text').data()==code
    assert patched.get_section_by_name('.dynsym').get_symbol_by_name(NEW.decode())
    path=OUT/'nezha-adapter-metadata-abi.so';path.write_bytes(result)
    manifest={'source_sha256':hashlib.sha256(raw).hexdigest(),'patched_sha256':hashlib.sha256(result).hexdigest(),
              'changed_bytes':1,'executable_code_unchanged':True,'zero_flag_calls':[hex(x) for x in calls],
              'import_from':OLD.decode(),'import_to':NEW.decode(),'runtime_tested':False}
    path.with_suffix('.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest))
if __name__=='__main__':main()
