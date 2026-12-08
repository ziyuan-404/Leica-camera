#!/usr/bin/env python3
"""Build only our GOT shim and check its real forwarding behavior; never run source ELF."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).with_name("m9_dlopen_shim.c")
OUT = ROOT / "evidence/leica-moment-nezha28/m9-native/libnezha28_m9_dlopen_shim.so"
LLVM = Path("/Users/kobbin/.local/ffmpeg-build/android-ndk-r27d/toolchains/llvm/prebuilt/darwin-x86_64/bin")


def run(*args):
    return subprocess.check_output([str(x) for x in args], text=True)


def main():
    with tempfile.TemporaryDirectory(prefix="m9-shim-check-") as directory:
        test = Path(directory) / "check.c"
        test.write_text('#include "' + str(SOURCE) + '"\n' + r'''
#include <assert.h>
#include <string.h>
static const char *seen_path;
static const void *seen_context;
static int seen_flags, fail;
static void *forward(const char *p, int f, const void *c) {
    seen_path=p; seen_flags=f; seen_context=c; return (void *)0x1234;
}
static void *private_load(const char *p, int f, const void *e) {
    seen_path=p; seen_flags=f; seen_context=e; return fail ? 0 : (void *)0x5678;
}
int main(void) {
    const void *caller=(void *)0x28180, *ctor=(void *)0xc2a8, *retry=(void *)0xaedc, *ext=(void *)0xabc0;
    assert(leica_m9_configure(0,(uintptr_t)ctor,(uintptr_t)retry,ext,forward,private_load)==-1);
    assert(leica_m9_configure((uintptr_t)caller,(uintptr_t)ctor,(uintptr_t)retry,ext,forward,private_load)==0);
    assert(leica_m9_configure((uintptr_t)caller,(uintptr_t)ctor,(uintptr_t)retry,ext,forward,private_load)==-1);
    assert(dispatch(original_path,2,caller,0)==(void *)0x5678);
    assert(strcmp(seen_path,private_path)==0 && seen_flags==2 && seen_context==ext);
    fail=1;
    assert(dispatch(original_path,9,caller,0)==0 && seen_flags==9);
    const char *other="/odm/lib64/camera/plugins/com.xiaomi.plugin.filmnoise.so";
    assert(dispatch(other,4,caller,0)==(void *)0x1234);
    assert(seen_path==other && seen_flags==4 && seen_context==caller);
    assert(dispatch(original_path,7,(void *)0x28184,0)==(void *)0x1234);
    assert(seen_path==original_path && seen_flags==7 && seen_context==(void *)0x28184);
    assert(dispatch(0,0,caller,0)==(void *)0x1234 && seen_path==0 && seen_context==caller);
    assert(dispatch("/odm/lib64/camera/plugins/com.xiaomi.plugin.legendST.so.extra",3,caller,0)==(void *)0x1234);
    fail=0;
    assert(dispatch(original_helper,0x102,ctor,1)==(void *)0x5678);
    assert(strcmp(seen_path,private_helper)==0 && seen_flags==0x102 && seen_context==ext);
    assert(dispatch(original_helper,0x102,retry,1)==(void *)0x5678);
    fail=1;
    assert(dispatch(original_helper,0x102,ctor,1)==0);
    assert(dispatch(original_helper,2,ctor,1)==(void *)0x1234 && seen_path==original_helper && seen_flags==2 && seen_context==ctor);
    assert(dispatch(original_helper,0x102,(void *)0xc2ac,1)==(void *)0x1234 && seen_context==(void *)0xc2ac);
    assert(dispatch(original_path,0x102,ctor,1)==(void *)0x1234 && seen_path==original_path && seen_context==ctor);
    assert(dispatch(0,0x102,ctor,1)==(void *)0x1234 && seen_path==0 && seen_context==ctor);
    assert(dispatch("/odm/lib64/libmetadataHelper.so.extra",0x102,retry,1)==(void *)0x1234 && seen_context==retry);
    assert(leica_m9_disable()==0);
    assert(dispatch(original_path,2,caller,0)==(void *)0x1234 && seen_path==original_path);
    assert(dispatch(original_helper,0x102,ctor,1)==(void *)0x1234 && seen_path==original_helper && seen_context==ctor);
    assert(atomic_load(&counters[0])==7 && atomic_load(&counters[1])==2);
    assert(atomic_load(&counters[2])==1 && atomic_load(&counters[3])==1);
    assert(atomic_load(&counters[4])==5 && atomic_load(&counters[5])==0);
    assert(atomic_load(&counters[6])==9 && atomic_load(&counters[7])==3);
    assert(atomic_load(&counters[8])==2 && atomic_load(&counters[9])==1);
    assert(atomic_load(&counters[10])==6 && atomic_load(&counters[11])==0);
    assert(leica_m9_stats()==counters);
    return 0;
}
''')
        binary = Path(directory) / "check"
        run("cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2", test, "-o", binary)
        run(binary)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    run(LLVM / "aarch64-linux-android35-clang", "-std=c11", "-shared", "-nostdlib", "-ffreestanding",
        "-fno-builtin", "-fno-stack-protector", "-fvisibility=hidden", "-mbranch-protection=none", "-mno-outline-atomics",
        "-Wall", "-Wextra", "-Werror", "-O2", "-Wl,--build-id=sha1,--no-undefined,-z,relro,-z,now,-z,max-page-size=16384",
        SOURCE, "-o", OUT)
    dynamic = run(LLVM / "llvm-readelf", "-dW", OUT)
    assert "(NEEDED)" not in dynamic
    undefined = run(LLVM / "llvm-nm", "--dynamic", "--undefined-only", OUT).strip()
    assert not undefined, undefined
    raw = OUT.read_bytes()
    phoff = struct.unpack_from("<Q", raw, 32)[0]
    phsize, phcount = struct.unpack_from("<HH", raw, 54)
    segments = [struct.unpack_from("<IIQQQQQQ", raw, phoff+i*phsize) for i in range(phcount)]
    notes = run(LLVM / "llvm-readelf", "-n", OUT)
    symbols = {}
    for row in run(LLVM / "llvm-nm", "--dynamic", "--defined-only", OUT).splitlines():
        va, kind, name = row.split()
        assert kind == "T" and name.startswith("leica_m9_"), row
        address = int(va, 16)
        segment = next(p for p in segments if p[0] == 1 and p[1] & 1 and p[3] <= address < p[3]+p[5])
        offset = segment[2]+address-segment[3]
        symbols[name] = {"va": address, "guard16": raw[offset:offset+16].hex()}
    assert set(symbols) == {"leica_m9_configure", "leica_m9_dlopen", "leica_m9_helper_dlopen", "leica_m9_disable", "leica_m9_stats"}
    script = SOURCE.with_name("nezha28_m9_namespace_load.js").read_text()
    build_id = re.search(r"Build ID: (\w+)", notes)[1]
    sha256 = hashlib.sha256(raw).hexdigest()
    assert "const SHIM_ID='"+build_id+"'" in script, "Update loader shim identity after an intentional rebuild"
    assert "const SHIM_SHA256='"+sha256+"'" in script, "Update loader shim hash after an intentional rebuild"
    for spec in symbols.values():
        assert f"0x{spec['va']:x},'{spec['guard16']}'" in script, "Loader shim entry guard mismatch"
    utils = ROOT / "evidence/leica-moment-nezha28/phone-integration/target-libcom.xiaomi.pluginutils.so"
    assert "0000000000089418" in next(line for line in run(LLVM / "llvm-readelf", "-rW", utils).splitlines()
                                      if "dlopen@LIBC" in line and "JUMP_SLOT" in line)
    assembly = run(LLVM / "llvm-objdump", "-d", OUT)
    for name in ["leica_m9_dlopen", "leica_m9_helper_dlopen"]:
        body = assembly.split("<"+name+">:", 1)[1].split("\n\n", 1)[0]
        assert "mov\tx2, x30" in body, "Original LR forwarding missing: "+name
    plugin = ROOT / "src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.legendST.so"
    assert "0000000000010d20" in next(line for line in run(LLVM / "llvm-readelf", "-rW", plugin).splitlines()
                                      if "dlopen@LIBC" in line and "JUMP_SLOT" in line)
    assert "Interceptor.attach(dlopenAddress" not in script, "Global dlopen JS hook would lose caller namespace"
    manifest = {"host_checks_passed": True, "check_scope": "exact path/caller, real failure propagation, flags and caller preservation, disable, counters",
        "host_dispatch_cases": 16, "target_elf_executed": False,
        "artifact": str(OUT.relative_to(ROOT)), "stage_destination": "/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/"+OUT.name,
        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        "build_id": build_id, "loader_identity_and_entry_guards_passed": True,
        "target_dlopen_got_relocation_passed": True, "source_helper_dlopen_got_relocation_passed": True,
        "native_lr_compare_and_forward_passed": True, "no_global_dlopen_js_hook": True,
        "needed": [], "undefined_symbols": [], "symbols": symbols}
    OUT.with_suffix(".json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
