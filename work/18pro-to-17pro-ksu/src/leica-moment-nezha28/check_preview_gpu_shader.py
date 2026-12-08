#!/usr/bin/env python3
"""Verify original CvStyle shader association and channel-difference contract."""
import hashlib
import json
import struct
from check_legend_preview_original import ROOT, elf


def main():
    path = ROOT/'src/nezha28-native/odm/lib64/libMiPhotoFilter.so'
    data, bid, _, relocs, read = elf(path)
    digest = hashlib.sha256(data).hexdigest()
    assert digest == '2007fbc50d3eef06eac929133a5506c5aa3540c3619968cdec61f5691c9a9269'
    assert bid == '4b794e016e909081d93161413cabdf485587e7ba'
    assert read(0x2762b,16) == b'13CvStyleEffect\0'
    # Itanium typeinfo -> original class vtable -> shader-string method.
    assert relocs[0x10ac00]['type'] == 1027 and relocs[0x10ac00]['addend'] == 0x2762b
    assert relocs[0x10abf8]['symbol'] == '_ZTVN10__cxxabiv120__si_class_type_infoE'
    assert relocs[0x10abf8]['addend'] == 16
    assert relocs[0x10ab38]['type'] == 1027 and relocs[0x10ab38]['addend'] == 0x10abf8
    assert struct.unpack('<q',read(0x10ab30,8))[0] == 0
    assert relocs[0x10ab40+0x58]['type'] == 1027
    assert relocs[0x10ab40+0x58]['addend'] == 0xf4458
    # Method builds std::string from x1=0x24000+0xbdf; no symbol-name guess.
    assert read(0xf447c,8).hex() == '81f9ff90217c2f91'
    assert read(0xf448c,4).hex() == '3bc4fd97'
    assert read(0xf4498,4).hex() == 'c0035fd6'
    shader = read(0x24bdf,1842)
    assert shader[-1] == 0 and shader.count(b'\0') == 1
    code = shader[:-1].decode('ascii')
    statements = [
        'vec4 color = INPUT(uv);',
        'float Y = 0.299 * color.r + 0.587 * color.g + 0.114 * color.b;',
        'float delta = Y * (vignette - 1.0);',
        'color.r = color.r + delta;',
        'color.g = color.g + delta;',
        'color.b = color.b + delta;',
        'color = colorDark(color, uv);',
        'return color;',
    ]
    assert all(code.count(statement) == 1 for statement in statements[:-1])
    assert code.count('return color;') == 2
    assert code.count('color.r =') == code.count('color.g =') == code.count('color.b =') == 1
    assert 'mix(' not in code and 'clamp(' not in code and 'rgb2' not in code
    # Algebraic invariant of the source assignments, before downstream clipping.
    for color in [(0.1,0.7,0.3),(0.8,0.2,0.6),(0.4,0.4,0.4)]:
        for delta in [-0.3,0.0,0.25]:
            output = [value+delta for value in color]
            assert abs((output[0]-output[1])-(color[0]-color[1])) < 1e-12
            assert abs((output[1]-output[2])-(color[1]-color[2])) < 1e-12
    evidence = ROOT/'evidence/leica-moment-nezha28'
    shader_path = evidence/'preview_gpu_original_cv_style.glsl.txt'
    shader_path.write_text(code+'\n')
    report = {
        'passed':True,'offlineOnly':True,'phoneTouched':False,'nativeExecuted':False,
        'source':str(path),'sourceSha256':digest,'buildId':bid,
        'rttiNameVa':'0x2762b','typeinfoVa':'0x10abf8',
        'vtableAddressPoint':'0x10ab40','shaderMethodSlot':'0x58','shaderMethodVa':'0xf4458',
        'shaderStringVa':'0x24bdf','shaderStringBytes':len(shader)-1,
        'shaderSha256':hashlib.sha256(shader[:-1]).hexdigest(),
        'shaderEvidenceSha256':hashlib.sha256(shader_path.read_bytes()).hexdigest(),
        'assignments':statements,'channelDifferenceChecks':18,
        'contract':'r += delta; g += delta; b += delta preserves r-g and g-b before clipping/quantization',
        'monochromeConversionInThisShader':False,
        'limits':['This identifies the original CvStyle class shader; it does not show that a frame compiled or executed it.',
                  'Downstream clipping and color-space conversion may alter channel differences.',
                  'A CvStyle-only chain cannot provide a general monochrome conversion of a colored input.',
                  'The source can obtain monochrome input from upstream ISP/CV or use another original effect chain.'],
        'gpuOutputProven':False,'allLensPreviewAccepted':False,
    }
    out = evidence/'preview_gpu_shader_check.json'
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'passed':True,'output':str(out),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
                      'shaderSha256':report['shaderSha256']}))


if __name__ == '__main__':
    main()
