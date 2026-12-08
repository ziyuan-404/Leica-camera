#!/usr/bin/env python3
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory


candidate = Path(__file__).with_name("diagnostics.sh")
lines = candidate.read_text().splitlines()
start = lines.index(' if [ -f "$RUNDIR/service.log" ]; then')
end = lines.index(" fi", start)
export_service_logs = "\n".join(lines[start:end + 1])

with TemporaryDirectory() as temp:
    runtime = Path(temp) / "runtime"
    report = Path(temp) / "report"
    runtime.mkdir()
    report.mkdir()
    service = runtime / "service.log"
    recent = report / "service-recent.log"
    results = report / "load-results.log"

    def export():
        run(["sh", "-ec", 'RUNDIR=$1\nfolder=$2\n' + export_service_logs,
             "test-diagnostics", str(runtime), str(report)], check=True)

    small_log = b"START\nnoise\nREADY\n"
    service.write_bytes(small_log)
    export()
    assert recent.read_bytes() == small_log
    assert results.read_bytes() == b"START\nREADY\n"

    history = b"START stale\n" + b"noise\n" * 100_000
    service.write_bytes(history + b"READY recent\n")
    export()
    assert results.read_bytes() == b"READY recent\n"

    recent_events = [f"READY test {number:04d}\n".encode() for number in range(801)]
    large_log = history + b"".join(recent_events)
    service.write_bytes(large_log)
    export()
    assert recent.read_bytes() == large_log[-524288:]
    assert results.read_bytes() == b"".join(recent_events[-800:])
    assert service.read_bytes() == large_log

    service.write_bytes(b"noise\n")
    export()
    assert results.read_bytes() == b""

print("PASS service diagnostics snapshot, 512 KiB scan, 800 results, no matches")
