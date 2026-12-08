#!/system/bin/sh
# S2: precise readiness verification and bounded-recovery policy.
#
# Sourceable and side-effect free: every function takes explicit arguments so the
# local simulation tests drive exactly the code the controller runs.
#
# Why this exists: ksu_loader.c decides readiness with strstr() over the raw
# message JSON (see ksu_loader.c:14-15) and service.sh exits 1 after three
# failures, after which nothing ever retries.  Both are replaced here: the
# controller no longer trusts the loader's exit status alone, and it degrades
# instead of dying.

# Per-script success marker observed on the A baseline.  A load only counts as
# successful when the script's own success condition is present in its output.
s2_expect_markers() {
  case "$1" in
    prime)      echo "__leica_ready__" ;;
    readonly)   echo "__leica_ready__" ;;
    native)     echo "legend-pruner-loaded" ;;
    awb-loader) echo "original-awb-private-loaded" ;;
    awb-live)   echo "smartae-output-abi-ready" ;;
    aec-loader) echo "original-aec-private-loaded" ;;
    field)      echo "aec-shadow-ready" ;;
    tele-awb)   echo "asd-snapshot-route-ready" ;;
    *)          echo "" ;;
  esac
}

# Scripts whose output must bind to the provider PID this run is loading into.
#
# Round finding (2026-10-11): every one of the six scripts prints the provider PID it
# believes it serves -- native/awb-loader/aec-loader/awb-live/field/tele-awb all appeared
# with "provider":12582 in the round's own service.log.  The earlier list bound only three
# of them, so field/awb-live/tele-awb output claiming a *different* provider was accepted.
s2_pid_bound() {
  case "$1" in
    native|awb-loader|awb-live|aec-loader|field|tele-awb) return 0 ;;
    *) return 1 ;;
  esac
}

# s2_provider_mentioned <outfile> -> prints the provider PID the output claims, if any.
s2_provider_mentioned() {
  sed -n 's/.*"provider":\([0-9][0-9]*\).*/\1/p' "$1" 2>/dev/null | head -1
}

# A load is only started when no shot is being taken or saved.  Guard the stat
# result: `[ x -lt 12 ]` with a failed stat (empty x) aborts under `set -e`.
# s2_should_defer <now-epoch> <newest-file-epoch-or-empty>
s2_should_defer() {
  now=$1 mt=$2
  case "$mt" in ''|*[!0-9]*) return 1 ;; esac
  [ $((now - mt)) -lt 12 ]
}

# s2_verify_ready <script> <outfile> <target-pid> <script-sha256> <manifest>
# Returns 0 only when the run's own evidence proves this script is ready for
# this PID at this script hash.
s2_verify_ready() {
  name=$1 out=$2 target=$3 sha=$4 manifest=$5
  # 1. the run must have produced output at all
  [ -s "$out" ] || return 1
  # 2. the script hash must be the one the boot check already validated,
  #    so a swapped-in file cannot report ready
  if [ -n "$manifest" ]; then
    want=$(awk -v s="scripts/$name.js" '$2==s{print $1}' "$manifest" 2>/dev/null | head -1)
    [ -n "$want" ] && [ "$sha" = "$want" ] || return 1
  fi
  # 3. the ready handshake must appear as its own quoted event token
  grep -q '"event":"__leica_ready__"' "$out" 2>/dev/null || return 1
  # 4. the script's own success condition must be present
  for m in $(s2_expect_markers "$name"); do
    [ -n "$m" ] || continue
    grep -q "\"$m\"" "$out" 2>/dev/null || return 1
  done
  # 5. for scripts that name the provider, it must be the PID we are loading into
  if s2_pid_bound "$name"; then
    grep -q "\"provider\":$target" "$out" 2>/dev/null || return 1
  fi
  # 6. if the output names some other provider, reject it -- publishing ready for a
  #    provider this run is not loading into is a stale/foreign session.
  mentioned=$(s2_provider_mentioned "$out")
  if [ -n "$mentioned" ] && [ "$mentioned" != "$target" ]; then return 1; fi
  return 0
}

# s2_backoff <attempt-index-zero-based> -> seconds, capped
s2_backoff() {
  n=$1
  [ "$n" -gt 6 ] && n=6
  # 2,4,8,16,32,64,64 with a small deterministic jitter-free base
  i=0; b=1
  while [ "$i" -le "$n" ]; do b=$((b * 2)); i=$((i + 1)); done
  [ "$b" -gt 64 ] && b=64
  echo "$b"
}

# s2_policy <attempts-used> <budget> -> LOAD | STOP   (no provider restart past budget)
s2_policy() {
  used=$1 budget=$2
  if [ "$used" -ge "$budget" ]; then echo STOP; else echo LOAD; fi
}

# s2_degraded_reason <failures> <attempts> <stage>
s2_degraded_reason() {
  echo "load_budget_exhausted failures=$1 attempts=$2 last_stage=$3"
}
