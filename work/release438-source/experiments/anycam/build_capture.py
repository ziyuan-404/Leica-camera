"""Build an explicitly armed RAW capture module from the locally signed test package."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


SOURCE = Path(__file__).resolve().parent
WORKTREE = SOURCE.parents[3]
sys.path.insert(0, str(SOURCE.parent / "dcp"))
from build_mobile import ADAPTER, BASE, PORT, one_replace

PROFILE = "profiles/popsicle-os4080/scripts/"
INPUT = WORKTREE / "dist/Leica-camera-0.438-build482-AnyCam-M9-KernelSU.zip"
OUTPUT = WORKTREE / "dist/Leica-camera-0.438-build486-AnyCam-Scene-White-KernelSU.zip"


def main():
    sys.path.insert(0, str(PORT / "tools"))
    from build_438_photo_identity_fix import verified_base, write_module_update

    lab = WORKTREE / "build/dcp"
    with TemporaryDirectory(prefix="anycam-capture-", dir=lab) as tmp, ZipFile(INPUT) as base, ZipFile(BASE) as stock:
        work = Path(tmp)
        _, key = verified_base(base, ADAPTER, work, 470)
        raw_profile = PROFILE + "raw-cfa.js"
        script = base.read(raw_profile)
        script = one_replace(script, b"'use strict';\n", b"'use strict';\n"
                             + (SOURCE / "capture.js").read_text(encoding="utf-8").encode() + b"\n")
        script = one_replace(script, b"black:black[0],white:white[0],converted:false",
                             b"black:black[0],white:white[0],blackLevels:black,whiteLevels:white,converted:false")
        anchor = b"this.contract={c,raw,input,output};"
        script = one_replace(script, anchor, anchor + b"exportAnyCamCapture(this.contract);")
        parsed = work / "raw-cfa.js"
        parsed.write_bytes(script)
        subprocess.run(["node", "--check", str(parsed)], check=True)
        prop = one_replace(base.read("module.prop"), b"versionCode=482\n", b"versionCode=486\n")
        prop = one_replace(prop, b"name=Leica camera AnyCam-M9 Test\n", b"name=Leica camera AnyCam RAW Test\n")
        diagnostics = base.read("diagnostics.sh").replace(b"LeicaDcpTrial:I", b"LeicaAnyCam:I")
        action = (SOURCE / "capture-one.sh").read_text(encoding="utf-8").encode()
        replay = (SOURCE / "replay.py").read_text(encoding="utf-8").encode()
        action = one_replace(action, b'replay="$program/replay.py"\n# @ANYCAM_REPLAY_PAYLOAD@\n',
                             b'replay="/opt/leica/jobs/$token/replay.py"\n'
                             b'cat >"$root$replay" <<\'LEICA_ANYCAM_REPLAY\'\n'
                             + replay + b'LEICA_ANYCAM_REPLAY\n')
        changes = {
            "module.prop": prop, "diagnostics.sh": diagnostics,
            "action.sh": action,
            PROFILE + "native.js": stock.read(PROFILE + "native.js"), raw_profile: script,
        }
        write_module_update(base, work, key, changes, ADAPTER, ADAPTER, OUTPUT)
    print(OUTPUT, flush=True)


if __name__ == "__main__":
    main()
