#!/usr/bin/env python3
"""Execute the actual shell helper against bounded, disposable parser records."""
from pathlib import Path
import subprocess
import tempfile

SOURCE = Path(__file__).with_name('ksu_camera_install.sh')


def main():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        cache = root/'cache'; part = cache/'boot'; part.mkdir(parents=True)
        camera = part/'MiuiCamera-16--123'; camera.write_text('stale OTA version')
        other = part/'Gallery-16--456'; other.write_text('preserve')
        outside = root/'MiuiCamera-16--789'; outside.write_text('preserve')
        (part/'MiuiCamera-link').symlink_to(outside)
        (cache/'linked-directory').symlink_to(root, target_is_directory=True)
        subprocess.run(['sh', '-eu', '-c', '. "$1"; target=/product/priv-app/MiuiCamera/MiuiCamera.apk; camera_clear_preload_cache "$2"; camera_clear_preload_cache "$2"',
                        'check', str(SOURCE), str(cache)], check=True)
        assert not camera.exists()
        assert other.read_text() == outside.read_text() == 'preserve'
        assert (part/'MiuiCamera-link').is_symlink()
        for target in ('/product/priv-app/../Camera.apk', '/product/priv-app/Bad Name/Camera.apk'):
            result = subprocess.run(['sh', '-eu', '-c', '. "$1"; target=$2; camera_clear_preload_cache "$3"',
                                     'check', str(SOURCE), target, str(cache)], capture_output=True)
            assert result.returncode != 0
    print('PASS: stale camera parser cache removed; unrelated files, symlinks and app data preserved; idempotent')


if __name__ == '__main__':
    main()
