#!/usr/bin/env python3
"""Check actual profile selection and preserve the official RAW algorithm guards."""
import json
import re
import subprocess
import tempfile
from pathlib import Path
from check_legend_preview_original import elf

SRC = Path(__file__).resolve().parent
BUNDLE = SRC.parents[1]/'evidence/install-20261015/os4020-pandora'


def main():
    source = (SRC/'ksu_session.sh').read_text()
    selection = source[source.index('PROFILE_DIR='):source.index('agent=;')]
    start = source.index('  if [ "$PROFILE_DIR" = "$MODDIR/profiles/pandora" ]')
    injection = source[start:source.index('\n  fi', start)+len('\n  fi')]
    assert '"$RAW_CFA_SCRIPT" retain' in source
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        common = root/'scripts/raw-cfa.js'; common.parent.mkdir(); common.write_text('common')
        profiles = ('pandora-os4020', 'pudding-os4020', 'popsicle-os4020')
        for profile in profiles:
            private = root/'profiles'/profile/'scripts/raw-cfa.js'
            private.parent.mkdir(parents=True); private.write_text(profile)
        for profile in (*profiles, 'pandora', 'pudding', 'popsicle'):
            private = root/'profiles'/profile/'scripts/raw-cfa.js'
            expected = private if profile in profiles else common
            result = subprocess.check_output(['sh', '-eu', '-c', 'MODDIR=$1; set -- x "$2"; '+selection+'\nprintf "%s" "$RAW_CFA_SCRIPT"',
                                              'check', str(root), str(root/'profiles'/profile)], text=True)
            assert result == str(expected)
            # Execute the real injection branch with only its loader replaced.
            probe = injection.replace('"$MODDIR/bin/leica-loader"', 'printf "%s\\n"')
            result = subprocess.check_output(['sh', '-eu', '-c',
                'MODDIR=$1; target=123; set -- x "$2"; '+selection+'\n'+probe,
                'check', str(root), str(root/'profiles'/profile)], text=True)
            assert result.splitlines() == (['127.0.0.1:39860', '123', str(expected), 'retain'] if profile != 'pudding' else [])
        result = subprocess.run(['sh', '-eu', '-c', 'MODDIR=$1; set -- x "$2"; '+selection,
                                 'check', str(root), str(root/'profiles/unverified')])
        assert result.returncode != 0
    script = (BUNDLE/'adapted/scripts-candidate/raw-cfa.js').read_text()
    build_id = elf(BUNDLE/'odm/lib64/hw/camera.qcom.core.so')[1]
    assert "pandora:'"+' '.join(re.findall('..', build_id))+"'" in script
    def native(text):
        return json.loads(re.search(r'^const nativeSource=(".*");$', text, re.M)[1])
    assert native(script) == native((SRC/'raw_cfa_layout.js').read_text())
    print('PASS: firmware RAW profile selected; legacy fallback and unknown-path refusal; native algorithm unchanged')


if __name__ == '__main__':
    main()
