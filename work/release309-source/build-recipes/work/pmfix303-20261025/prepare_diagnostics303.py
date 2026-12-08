#!/usr/bin/env python3
"""Bounded camera app/server crash coverage, from the immutable 302 exporter."""
from pathlib import Path
import hashlib
import json

TASK = Path(__file__).resolve().parent
BASE = TASK.parent / 'callerfix302-20261025/candidate302/module/diagnostics.sh'
OUT = TASK / 'diagnostics303.sh'
text = BASE.read_text()
start = text.index(' # Read retained crash blocks before bounding;')
end = text.index(' # logcat -f can retain short sessions', start)
replacement = r''' # Keep native and Java crash blocks for exact camera-owned processes only.
 logcat -b crash -d -v threadtime 2> "$folder/crash-logcat-error.txt" | awk '
 function emit() {if (camera) printf "%s", block; block=""; camera=0; hascmd=0}
 /\*\*\* \*\*\* \*\*\*|AndroidRuntime: FATAL EXCEPTION:/ {emit()}
 /Cmdline: / {if (hascmd) emit(); hascmd=1; camera=($0 ~ /Cmdline: ((\/(odm|vendor)\/bin\/hw\/)?vendor\.qti\.camera\.provider-service_64|com\.android\.camera|(\/system\/bin\/)?cameraserver)([[:space:]]|$)/)}
 /AndroidRuntime: Process: / {camera=($0 ~ /AndroidRuntime: Process: com\.android\.camera, PID: [0-9]+([[:space:]]|$)/)}
 {block=block $0 "\n"}
 END {emit()}' | tail -c 524288 > "$folder/crash-recent.log" || true
 # Keep two text tombstones per camera component; provider cannot crowd out app.
 mkdir -p "$folder/camera-tombstones"
 rm -f "$folder"/camera-tombstones/tombstone_*
 count=0; provider_count=0; app_count=0; server_count=0
 for path in $(ls -1t /data/tombstones/tombstone_* 2>/dev/null); do
  case "$path" in *.pb) continue;; esac
  [ -f "$path" ] || continue
  component=$(head -c 16384 "$path" | awk '
   /^Cmdline: / {
    if ($0 ~ /^Cmdline: (\/(odm|vendor)\/bin\/hw\/)?vendor\.qti\.camera\.provider-service_64([[:space:]]|$)/) print "provider";
    else if ($0 ~ /^Cmdline: com\.android\.camera([[:space:]]|$)/) print "app";
    else if ($0 ~ /^Cmdline: (\/system\/bin\/)?cameraserver([[:space:]]|$)/) print "server";
    exit
   }
   />>> / {
    if ($0 ~ />>> (\/(odm|vendor)\/bin\/hw\/)?vendor\.qti\.camera\.provider-service_64 <<</) print "provider";
    else if ($0 ~ />>> com\.android\.camera <<</) print "app";
    else if ($0 ~ />>> (\/system\/bin\/)?cameraserver <<</) print "server";
    exit
   }')
  case "$component" in
   provider) [ "$provider_count" -lt 2 ] || continue; provider_count=$((provider_count + 1));;
   app) [ "$app_count" -lt 2 ] || continue; app_count=$((app_count + 1));;
   server) [ "$server_count" -lt 2 ] || continue; server_count=$((server_count + 1));;
   *) continue;;
  esac
  head -c 524288 "$path" > "$folder/camera-tombstones/${path##*/}"
  count=$((count + 1))
  [ "$count" -lt 6 ] || break
 done
 echo "cameraTextTombstones=$count; provider=$provider_count; app=$app_count; server=$server_count; maximumPerComponent=2; bytesPerFile=524288; mayIncludeEarlierBoots=true" > "$folder/camera-tombstones/status.txt"
'''
text = text[:start] + replacement + text[end:]
if OUT.exists():
    raise RuntimeError('Refusing to overwrite prepared diagnostics303.sh')
OUT.write_text(text)
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
(TASK / 'diagnostics-change303.json').write_text(json.dumps({
    'baseline': str(BASE), 'baselineSHA256': sha(BASE), 'candidateSHA256': sha(OUT),
    'changedScope': 'crash filtering and component-bounded text tombstones only',
    'phoneAccessed': False, 'nativeCrashFixVerified': False,
}, indent=2) + '\n')
