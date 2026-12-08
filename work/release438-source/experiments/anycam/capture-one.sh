#!/system/bin/sh
# One explicitly requested trial. A second capture cancels the JPEG association.
set -eu
root=/data/local/tmp/leica-anycam-arm64
spool=/data/vendor/camera/leica-anycam-trial
program=/opt/leica/work/release438-source/experiments/anycam
camera=/sdcard/DCIM/Camera
results=/sdcard/Pictures/LeicaAnyCam
lock="$spool/capture.lock"
private=/data/user/0/com.android.camera/files

if [ "${1:-}" = --watch ]; then
    last=
    while kill -0 "$2" 2>/dev/null; do
        if [ -r "$private/anycam-request.json" ]; then
            envelope=$(cat "$private/anycam-request.json")
            requested=$(printf '%s\n' "$envelope" | sed -n 's/.*"token":"\([0-9a-f]\{16\}\)".*/\1/p')
            if [ -n "$requested" ] && [ "$requested" != "$last" ]; then
                last=$requested
                /system/bin/sh "$0" --automatic "$envelope" &
            fi
        fi
        sleep .08
    done
    exit 0
fi

automatic=0
locked=0
if [ "${1:-}" = --locked ]; then
    locked=1
    shift
fi
if [ "${1:-}" = --automatic ]; then
    automatic=1
    envelope=$2
    token=$(printf '%s\n' "$envelope" | sed -n 's/.*"token":"\([0-9a-f]\{16\}\)".*/\1/p')
    requested_at=$(printf '%s\n' "$envelope" | sed -n 's/.*"requestAtMs":\([0-9]\{13\}\).*/\1/p')
    mode=$(printf '%s\n' "$envelope" | sed -n 's/.*"mode":"\([a-z0-9]*\)".*/\1/p')
    settings=$(printf '%s\n' "$envelope" | sed -n 's/.*"settings":\({[^{}]*}\)}$/\1/p')
    test -n "$token" && test -n "$requested_at" && test -n "$settings" || exit 1
    case "$mode" in m9|m10r|m240p|fuji|oppo|arri|x2d|film) ;; *) exit 1;; esac
    requested_seconds=${requested_at%???}
else
    token=$(tr -d '-' </proc/sys/kernel/random/uuid | cut -c1-16)
fi
job="$root/opt/leica/jobs/$token"

report() {
    [ "$automatic" -eq 1 ] && [ -f "$private/anycam-render-result.json" ] || return 0
    receipt=$(cat "$private/anycam-render-result.json" 2>/dev/null || true)
    case "$receipt" in
        *\"token\":\"$token\"*\"status\":\"pending\"*|*\"token\":\"$token\"*\"status\":\"armed\"*|*\"token\":\"$token\"*\"status\":\"captured\"*)
            printf '{"token":"%s","mode":"%s","status":"%s"}\n' "$token" "$mode" "$1" \
                > "$private/anycam-render-result.json" ;;
    esac
}
if [ "$automatic" -eq 1 ]; then
    now=$(date +%s)
    if [ "$requested_seconds" -lt "$((now - 3))" ] || [ "$requested_seconds" -gt "$now" ]; then
        report expired
        exit 1
    fi
fi
case "$(getprop sys.leica_camera.profile)" in popsicle-*|pandora-*|pudding-*|myron-*) ;; *) report unavailable; exit 1;; esac
case "$(getprop sys.leica_camera.runtime)" in ready:*) ;; *) report unavailable; exit 1;; esac
if ! chroot "$root" /usr/bin/test -x /opt/anycam-venv/bin/python; then report unavailable; exit 1; fi
mkdir -p "$spool"
chown cameraserver:cameraserver "$spool"
chmod 0770 "$spool"
chcon u:object_r:vendor_camera_data_file:s0 "$spool"
if [ "$locked" -eq 0 ] && [ "$automatic" -eq 0 ]; then
    code=0
    /data/adb/ksu/bin/busybox flock -n "$lock" /system/bin/sh "$0" --locked "$@" || code=$?
    if [ "$code" -ne 0 ]; then
        report busy
    fi
    exit "$code"
fi
logs="$root/opt/leica/logs"
keep_log() {
    # Keep the last 30 render logs; the job directory itself is removed after each shot.
    mkdir -p "$logs"
    [ -f "$job/render.log" ] && cp "$job/render.log" "$logs/$(date +%Y%m%d-%H%M%S)-$token-${mode:-manual}.log" 2>/dev/null || true
    ls -1t "$logs" 2>/dev/null | tail -n +31 | while read -r old; do rm -f "$logs/$old"; done
}
spool_file() {
    printf '%s\n' "$2" >"$spool/$token.$1"
    chown cameraserver:cameraserver "$spool/$token.$1"
    chmod 0640 "$spool/$token.$1"
    chcon u:object_r:vendor_camera_data_file:s0 "$spool/$token.$1"
}
cleanup() {
    if [ "$automatic" -eq 1 ] && [ -f "$job/render.log" ]; then keep_log; fi
    # Tell the camera at once instead of letting it wait for a stale heartbeat.
    if [ "$automatic" -eq 1 ] && [ ! -s "$spool/$token.consumed" ] && [ ! -s "$spool/$token.ready" ]; then
        spool_file failed worker-exit 2>/dev/null || true
    fi
    if [ -n "${beat_pid:-}" ]; then kill "$beat_pid" 2>/dev/null || true; fi
    if [ -n "${render_pid:-}" ]; then
        kill "$render_pid" 2>/dev/null || true
        wait "$render_pid" 2>/dev/null || true
    fi
    report failed
    if [ "$(cat "$spool/request" 2>/dev/null || true)" = "$token" ]; then
        rm -f "$spool/request"
    fi
    if [ "$automatic" -eq 1 ]; then
        rm -f "$spool/$token.raw16" "$spool/$token.json" "$job/$token.raw16" "$job/$token.json" \
            "$spool/$token.style" "$spool/$token.ready" "$spool/$token.nv12" "$spool/$token.consumed" \
            "$spool/$token.pending" "$spool/$token.rejected" "$spool/$token.mode" "$spool/$token.alive" \
            "$job/inline.nv12" "$job/inline.pending" "$job/style.json" "$job/inputs-ready" \
            "$job/start" "$job/jpeg-list" "$job/settings.json" "$job/scene-result.json" \
            "$job/render.log" "$job/replay.py" "$job/render.py" "$job/anycam.jpg"
        if [ -n "${name:-}" ]; then rm -f "$job/$name"; fi
        rmdir "$job" 2>/dev/null || true
    fi
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
mkdir -p "$job" "$results"

grep -q " $root/proc " /proc/mounts || mount -t proc proc "$root/proc"
grep -q " $root/dev " /proc/mounts || mount -o bind /dev "$root/dev"
if [ "$automatic" -eq 1 ]; then
    touch -d "@$requested_seconds" "$job/start"
    printf '%s\n' "$settings" >"$job/settings.json"
    printf '%s\n' "$mode" >"$spool/$token.mode"
    chown cameraserver:cameraserver "$spool/$token.mode"
    chmod 0640 "$spool/$token.mode"
    chcon u:object_r:vendor_camera_data_file:s0 "$spool/$token.mode"
else
    printf '请在相机中选择徕卡一瞬 M9 或 M10R，然后只拍一张。\n'
    touch "$job/start"
fi
printf '%s\n' "$token" >"$spool/request.new"
chown cameraserver:cameraserver "$spool/request.new"
chmod 0640 "$spool/request.new"
chcon u:object_r:vendor_camera_data_file:s0 "$spool/request.new"
mv -f "$spool/request.new" "$spool/request"
report armed
if [ "$automatic" -eq 1 ]; then
    case "$(cat "$private/anycam-render-result.json" 2>/dev/null || true)" in
        *\"token\":\"$token\"*\"status\":\"armed\"*) ;;
        *) exit 1 ;;
    esac
fi
if [ "$automatic" -eq 0 ]; then am start -n com.android.camera/.Camera >/dev/null; fi

replay="$program/replay.py"
# @ANYCAM_REPLAY_PAYLOAD@
render_lock="$spool/render.lock"
run_replay() (
    # One render at a time; queued shots wait here while their heartbeat keeps the camera waiting.
    exec /data/adb/ksu/bin/busybox flock "$render_lock" chroot "$root" /usr/bin/env -i PATH=/usr/bin:/bin HOME=/root PYTHONDONTWRITEBYTECODE=1 \
        PYTHONPATH="$program:$program/../dcp:/opt/AnyCam" OPENBLAS_NUM_THREADS=2 ANYCAM_ARRI_DIR=/opt/leica/arri \
        /opt/anycam-venv/bin/python "$replay" "$@" --leica-profiles /opt/leica/profiles
)

if [ "$automatic" -eq 1 ]; then
    # Unpack the bundled AnyCam engines once per module build, for every mode.
    bundle="${0%/*}/anycam-runtime.tar.gz"
    digest=@ANYCAM_RUNTIME_SHA@
    if [ "$(cat "$root/opt/leica/.runtime-sha" 2>/dev/null || true)" != "$digest" ]; then
        printf '%s  %s\n' "$digest" "$bundle" | sha256sum -c - || exit 1
        rm -rf "$root/opt/AnyCam/anycam"
        tar -xzf "$bundle" -C "$root" || exit 1
        printf '%s\n' "$digest" >"$root/opt/leica/.runtime-sha"
    fi
    trial="/opt/leica/jobs/$token"
    if [ -f "$spool/queue" ]; then tail -n 16 "$spool/queue" >"$spool/queue.new" && cat "$spool/queue.new" >"$spool/queue"; rm -f "$spool/queue.new"; fi
    # Import the RAW and tensor libraries while the camera is acquiring this frame.
    # No shell-level lock: queued burst shots start Python, import torch and decode their RAW
    # while the previous shot renders; replay.py serializes only the render (--render-lock).
    chroot "$root" /usr/bin/env -i PATH=/usr/bin:/bin HOME=/root PYTHONDONTWRITEBYTECODE=1 \
        PYTHONPATH="$program:$program/../dcp:/opt/AnyCam" OPENBLAS_NUM_THREADS=2 ANYCAM_ARRI_DIR=/opt/leica/arri \
        /opt/anycam-venv/bin/python "$replay" "$trial/$token.raw16" "$trial/$token.json" "$trial/scene-result.json" \
        /opt/leica/input "$trial/inline.nv12" --mode "$mode" --settings "$trial/settings.json" \
        --inline-nv12 --style-frame "$trial/style.json" --inputs-ready "$trial/inputs-ready" \
        --render-lock /opt/leica/render.lock --leica-profiles /opt/leica/profiles >"$job/render.log" 2>&1 &
    render_pid=$!
    # Heartbeat (epoch ms) for the whole job, not just the render: the render usually
    # finishes before the ISP reaches StyleTrans, and the hook must keep waiting until
    # this job hands over the frame (.ready) or exits.
    spool_file alive "$(date +%s)000"
    worker=$$
    ( while kill -0 "$worker" 2>/dev/null && [ ! -s "$spool/$token.ready" ]; do
          printf '%s\n' "$(date +%s)000" >"$spool/$token.alive"
          sleep .5
      done ) &
    beat_pid=$!
    for unused in $(seq 1 200); do
        [ ! -s "$spool/$token.rejected" ] || exit 1
        if [ -r "$private/anycam-scene-result.json" ]; then
            scene=$(cat "$private/anycam-scene-result.json")
            case "$scene" in *\"token\":\"$token\"*) printf '%s\n' "$scene" >"$job/scene-result.json";; esac
        fi
        [ -s "$job/scene-result.json" ] && [ -s "$spool/$token.json" ] && [ -s "$spool/$token.raw16" ] && break
        sleep .1
    done
    if [ ! -s "$job/scene-result.json" ] || [ ! -s "$spool/$token.raw16" ] || [ ! -s "$spool/$token.json" ]; then
        printf 'AnyCam inline inputs incomplete token=%s\n' "$token"
        exit 1
    fi
    cp "$spool/$token.json" "$spool/$token.raw16" "$job/"
    if [ -s "$spool/$token.style" ]; then cp "$spool/$token.style" "$job/style.json"; fi
    touch "$job/inputs-ready"
    # The RAW is out of the sensor pipeline: the camera may arm the next burst frame now.
    report captured
    # Wait (in parallel with the render) for the StyleTrans frame, then let the camera arm the next shot.
    for unused in $(seq 1 300); do
        [ -s "$spool/$token.style" ] && break
        sleep .1
    done
    [ -s "$spool/$token.style" ] || { printf 'AnyCam StyleTrans frame never arrived token=%s\n' "$token"; exit 1; }
    cp "$spool/$token.style" "$job/style.json"
    if ! wait "$render_pid"; then
        render_pid=
        cat "$job/render.log"
        printf 'rejected\n' >"$spool/$token.failed"
        chown cameraserver:cameraserver "$spool/$token.failed"
        chmod 0640 "$spool/$token.failed"
        chcon u:object_r:vendor_camera_data_file:s0 "$spool/$token.failed"
        sleep .2
        exit 1
    fi
    render_pid=
    cat "$job/render.log"
    frame=$(sed -n 's/.*"frame":\([0-9][0-9]*\).*/\1/p' "$job/style.json")
    [ -n "$frame" ] || exit 1
    cp "$job/inline.nv12" "$spool/$token.pending"
    chown cameraserver:cameraserver "$spool/$token.pending"
    chmod 0640 "$spool/$token.pending"
    chcon u:object_r:vendor_camera_data_file:s0 "$spool/$token.pending"
    mv "$spool/$token.pending" "$spool/$token.nv12"
    width=$(sed -n 's/.*"width":\([0-9][0-9]*\).*/\1/p' "$job/style.json")
    height=$(sed -n 's/.*"height":\([0-9][0-9]*\).*/\1/p' "$job/style.json")
    [ -n "$width" ] && [ -n "$height" ] || exit 1
    printf '{"token":"%s","frame":%s,"mode":"%s","width":%s,"height":%s}\n' \
        "$token" "$frame" "$mode" "$width" "$height" >"$spool/$token.pending"
    chown cameraserver:cameraserver "$spool/$token.pending"
    chmod 0640 "$spool/$token.pending"
    chcon u:object_r:vendor_camera_data_file:s0 "$spool/$token.pending"
    mv "$spool/$token.pending" "$spool/$token.ready"
    for unused in $(seq 1 30); do
        [ ! -s "$spool/$token.rejected" ] || exit 1
        if [ -s "$spool/$token.consumed" ]; then
            report applied
            printf 'AnyCam native StyleTrans consumed frame %s\n' "$frame"
            exit 0
        fi
        sleep .1
    done
    printf 'AnyCam native StyleTrans did not accept token=%s frame=%s\n' "$token" "$frame"
    exit 1
fi

for unused in $(seq 1 60); do
    if [ -s "$spool/$token.json" ] && [ -s "$spool/$token.raw16" ]; then
        find "$camera" -maxdepth 1 -type f -name 'IMG_*.jpg' -newer "$job/start" >"$job/jpeg-list"
        count=$(wc -l <"$job/jpeg-list")
        [ "$count" -le 1 ] || { printf '检测到多张照片，本次试验已停止。\n'; exit 1; }
        if [ "$count" -eq 1 ]; then
            IFS= read -r candidate <"$job/jpeg-list"
            first=$(stat -c %s "$candidate")
            sleep 2
            if [ "$first" -gt 0 ] && [ "$first" -eq "$(stat -c %s "$candidate")" ]; then
                break
            fi
        fi
    fi
    candidate=
    sleep 1
done
[ -n "${candidate:-}" ] || { printf '等待一瞬照片超时。\n'; exit 1; }
count=$(find "$camera" -maxdepth 1 -type f -name 'IMG_*.jpg' -newer "$job/start" | wc -l)
[ "$count" -eq 1 ] || exit 1
name=${candidate##*/}
cp -p "$spool/$token.json" "$spool/$token.raw16" "$candidate" "$job/"
case "$(sed -n 's/.*"sensor":"\([^"]*\)".*/\1/p' "$job/$token.json")" in
    main) lens=wide;;
    ultra) lens=ultrawide;;
    tele) lens=telephoto;;
    *) exit 1;;
esac
if ! run_replay "/opt/leica/jobs/$token/$token.raw16" \
    "/opt/leica/jobs/$token/$token.json" "/opt/leica/jobs/$token/$name" "/opt/leica/input/$lens.dng" \
    "/opt/leica/jobs/$token/anycam.jpg" >"$job/render.log" 2>&1; then
    cat "$job/render.log"
    exit 1
fi
cat "$job/render.log"
mode=$(awk '$1 == "AnyCam" {print $2}' "$job/render.log")
case "$mode" in m9) mode=M9;; m10r) mode=M10R;; m240p) mode=M240P;; fuji) mode=X100VI;; oppo) mode=X9U;; arri) mode=LogC3;; x2d) mode=X2D;; film) mode=FotuFilm;; *) exit 1;; esac
dest="$results/${name%.jpg}_AnyCam_$mode.jpg"
[ ! -e "$dest" ] || exit 1
cp "$job/anycam.jpg" "$dest.pending"
mv "$dest.pending" "$dest"
am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d "file://$dest" >/dev/null
printf 'AnyCam 成片已保存到 %s\n' "$dest"
