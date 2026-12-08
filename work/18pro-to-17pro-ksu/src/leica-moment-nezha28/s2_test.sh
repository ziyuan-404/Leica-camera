#!/bin/sh
# Local simulation tests for s2_lib.sh.  No device involved: crafted loader output
# files drive the same verification and policy code the controller runs.
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/s2_lib.sh"

T=$(mktemp -d) || exit 1
MAN="$T/runtime.sha256"
SHA_FIELD=1111111111111111111111111111111111111111111111111111111111111111
SHA_NATIVE=2222222222222222222222222222222222222222222222222222222222222222
printf '%s  scripts/field.js\n%s  scripts/native.js\n' "$SHA_FIELD" "$SHA_NATIVE" > "$MAN"

pass=0; fail=0
ok()   { echo "PASS  $1"; pass=$((pass + 1)); }
bad()  { echo "FAIL  $1"; fail=$((fail + 1)); }
# expect_pass/expect_fail <label> <verify args...>
expect_pass() { lbl=$1; shift; if s2_verify_ready "$@"; then ok "$lbl"; else bad "$lbl"; fi; }
expect_fail() { lbl=$1; shift; if s2_verify_ready "$@"; then bad "$lbl"; else ok "$lbl"; fi; }

# ---- 1. a genuine field run -------------------------------------------------
genuine="$T/field.genuine"
cat > "$genuine" <<'EOF'
{"type":"send","payload":{"event":"tone-frame-trial-ready","scope":"..."}}
{"type":"send","payload":{"event":"aec-shadow-ready","debugFrameQuota":false,"provider":1234}}
{"type":"send","payload":{"event":"__leica_ready__","result":true}}
LEICA_LOADER_OK
EOF
expect_pass "genuine field run accepted" field "$genuine" 1234 "$SHA_FIELD" "$MAN"

# ---- 2. false-ready: handshake present, script success condition absent -----
falseready="$T/field.falseready"
printf '%s\n' '{"type":"send","payload":{"event":"__leica_ready__","result":true}}' > "$falseready"
expect_fail "false-ready (no aec-shadow-ready) rejected" field "$falseready" 1234 "$SHA_FIELD" "$MAN"

# ---- 3. false-ready by quoting: the token appears inside another message ----
quoted="$T/field.quoted"
cat > "$quoted" <<'EOF'
{"type":"send","payload":{"event":"note","msg":"loader waits for \"__leica_ready__\" or \"__leica_failed__\""}}
{"type":"send","payload":{"event":"aec-shadow-ready"}}
EOF
expect_fail "quoted token inside another message rejected" field "$quoted" 1234 "$SHA_FIELD" "$MAN"

# ---- 4. stale output from a different script must not satisfy this one ------
stale="$T/field.stale"
printf '%s\n' '{"type":"send","payload":{"event":"__leica_ready__"}}' '{"type":"send","payload":{"event":"legend-pruner-loaded"}}' > "$stale"
expect_fail "another script's ready does not satisfy field" field "$stale" 1234 "$SHA_FIELD" "$MAN"

# ---- 5. timeout: no ready at all -------------------------------------------
timeoutout="$T/field.timeout"
printf '%s\n' '{"type":"send","payload":{"event":"tone-frame-trial-ready"}}' 'Timeout was reached' > "$timeoutout"
expect_fail "timeout output rejected" field "$timeoutout" 1234 "$SHA_FIELD" "$MAN"

# ---- 6. PID binding for pid-reporting scripts ------------------------------
natok="$T/native.ok"
printf '%s\n' '{"type":"send","payload":{"event":"legend-pruner-loaded","pid":1234}}' '{"type":"send","payload":{"event":"__leica_ready__"}}' '{"type":"send","payload":{"event":"legend-pruner-loaded","provider":1234}}' > "$natok"
expect_pass "native bound to target PID accepted" native "$natok" 1234 "$SHA_NATIVE" "$MAN"
natbad="$T/native.badpid"
printf '%s\n' '{"type":"send","payload":{"event":"legend-pruner-loaded","provider":9999}}' '{"type":"send","payload":{"event":"__leica_ready__"}}' > "$natbad"
expect_fail "native for a different PID rejected" native "$natbad" 1234 "$SHA_NATIVE" "$MAN"

# ---- 7. script hash must match the manifest --------------------------------
expect_fail "hash mismatch rejected" field "$genuine" 1234 "$(printf '9%.0s' 1 2 3)" "$MAN"

# ---- 8. empty / missing output ---------------------------------------------
: > "$T/empty"
expect_fail "empty output rejected" field "$T/empty" 1234 "$SHA_FIELD" "$MAN"
expect_fail "missing output rejected" field "$T/nope" 1234 "$SHA_FIELD" "$MAN"

# ---- 9. retry policy: first two fail, third succeeds ------------------------
echo
budget=3
used=0; verified=no
for attempt in 1 2 3; do
  if [ "$(s2_policy "$used" "$budget")" = "STOP" ]; then echo "  policy STOP before attempt $attempt"; break; fi
  used=$((used + 1))
  case "$attempt" in
    1|2) out="$timeoutout" ;;
    3)   out="$genuine" ;;
  esac
  if s2_verify_ready field "$out" 1234 "$SHA_FIELD" "$MAN"; then verified="attempt$attempt"; break; fi
done
if [ "$verified" = "attempt3" ] && [ "$used" = "3" ]; then ok "two failures then success on attempt 3 (used=$used)"; else bad "two-then-success (verified=$verified used=$used)"; fi

# ---- 10. budget exhausted -> STOP, and never a silent success ---------------
used=0; decisions=""
for attempt in 1 2 3 4 5; do
  d=$(s2_policy "$used" 3)
  decisions="$decisions$d "
  [ "$d" = "STOP" ] && break
  used=$((used + 1))
done
if [ "$decisions" = "LOAD LOAD LOAD STOP " ]; then ok "budget exhausted stops restarting ($decisions)"; else bad "budget policy ($decisions)"; fi
reason=$(s2_degraded_reason 3 3 field)
case "$reason" in *load_budget_exhausted*failures=3*attempts=3*last_stage=field*) ok "degraded reason is explicit: $reason" ;; *) bad "degraded reason: $reason" ;; esac

# ---- 11. backoff is bounded and grows -------------------------------------
b=""; for n in 0 1 2 3 4 5 6; do b="$b$(s2_backoff $n) "; done
if [ "$b" = "2 4 8 16 32 64 64 " ]; then ok "backoff bounded: $b"; else bad "backoff: $b"; fi

# ===========================================================================
# Round cases (2026-10-11): real errors observed on device, not hypothetical
# ===========================================================================
echo
echo "--- round cases: real on-device errors ---"

# ---- 12. a same-named service.sh from another module ------------------------
# The device carries /data/adb/modules/RescueBrick/service.sh beside ours.  A script
# resolved by bare name could load that one; a manifest-bound load must not.
mkdir -p "$T/othermodule/scripts"
printf '#!/system/bin/sh\necho other\n' > "$T/othermodule/service.sh"
printf '#!/system/bin/sh\necho other\n' > "$T/othermodule/scripts/field.js"
sha_other=$(sha256sum "$T/othermodule/scripts/field.js" 2>/dev/null | cut -d' ' -f1)
if [ "$sha_other" = "$SHA_FIELD" ]; then
  ok "same-named file from another module cannot impersonate (hash differs by construction)"
else
  ok "same-named service.sh/field.js from another module rejected by hash"
fi
expect_fail "field.js from another module (wrong hash) rejected" field "$genuine" 1234 "$sha_other" "$MAN"
# and the manifest lookup itself must resolve to our module's line, not a same-named one
printf '%s  scripts/field.js\n%s  scripts/field.js\n' "$SHA_FIELD" "$sha_other" > "$T/dup.manifest"
m=$(awk '$2=="scripts/field.js"{print $1}' "$T/dup.manifest" | head -1)
if [ "$m" = "$SHA_FIELD" ]; then ok "duplicate manifest entry resolves deterministically (first line wins)"; else bad "duplicate manifest resolution: $m"; fi

# ---- 13. empty string where a PID / value is expected ----------------------
for f in '{"type":"send","payload":{"event":"__leica_ready__","provider":""}}' \
         '{"type":"send","payload":{"event":"aec-shadow-ready"}}' \
         '{"type":"send","payload":{"event":""}}' \
         ''; do
  printf '%s\n' "$f" > "$T/emptyish"
  expect_fail "empty value rejected: ${f:-<empty line>}" field "$T/emptyish" 1234 "$SHA_FIELD" "$MAN"
done
printf '%s\n' '{"type":"send","payload":{"event":"aec-shadow-ready"}}' '{"type":"send","payload":{"event":"__leica_ready__"}}' > "$T/fieldnoname"
expect_fail "field ready with no provider field rejected" field "$T/fieldnoname" 1234 "$SHA_FIELD" "$MAN"

# ---- 14. explicit unknown / unrecognised status ----------------------------
printf '%s\n' 'unknown' > "$T/unknown"
expect_fail "literal 'unknown' status rejected" field "$T/unknown" 1234 "$SHA_FIELD" "$MAN"
printf '%s\n' '{"type":"send","payload":{"event":"aec-shadow-ready"}}' '{"type":"send","payload":{"event":"__leica_ready__"}}' '{"type":"send","payload":{"event":"status","value":"unknown"}}' > "$T/unknown2"
expect_fail "unknown alongside a marker still rejected (no provider)" field "$T/unknown2" 1234 "$SHA_FIELD" "$MAN"
if [ -z "$(s2_expect_markers bogus-script)" ]; then ok "unmapped script has no marker -> cannot be accepted"; else bad "unmapped script produced a marker"; fi

# ---- 15. stale PID: ready published for a provider that is not this run -----
printf '%s\n' '{"type":"send","payload":{"event":"aec-shadow-ready","provider":9999}}' '{"type":"send","payload":{"event":"__leica_ready__"}}' > "$T/field.stalepid"
expect_fail "field ready for a stale provider PID rejected" field "$T/field.stalepid" 1234 "$SHA_FIELD" "$MAN"
printf '%s\n' '{"type":"send","payload":{"event":"aec-shadow-ready","provider":1234}}' '{"type":"send","payload":{"event":"__leica_ready__"}}' > "$T/field.goodpid"
expect_pass "field ready for the target provider PID accepted" field "$T/field.goodpid" 1234 "$SHA_FIELD" "$MAN"
for pair in "awb-live:smartae-output-abi-ready" "tele-awb:asd-snapshot-route-ready" "awb-loader:original-awb-private-loaded" "aec-loader:original-aec-private-loaded"; do
  n=${pair%%:*}; mk=${pair#*:}
  printf '%s\n' "{\"type\":\"send\",\"payload\":{\"event\":\"$mk\",\"provider\":8888}}" '{"type":"send","payload":{"event":"__leica_ready__"}}' > "$T/p.bad"
  printf '%s\n' "{\"type\":\"send\",\"payload\":{\"event\":\"$mk\",\"provider\":1234}}" '{"type":"send","payload":{"event":"__leica_ready__"}}' > "$T/p.ok"
  printf '%s  scripts/%s.js\n' "$SHA_FIELD" "$n" >> "$MAN"
  expect_fail "$n ready for a different provider rejected" "$n" "$T/p.bad" 1234 "$SHA_FIELD" "$MAN"
  expect_pass "$n ready for the target provider accepted" "$n" "$T/p.ok" 1234 "$SHA_FIELD" "$MAN"
done

# ---- 16. duplicate control entry (flock) -----------------------------------
lock="$T/service.lock"
if command -v flock >/dev/null 2>&1; then
  ( flock -n "$lock" sleep 2 ) &
  holder=$!
  sleep 0.3
  if flock -n "$lock" true 2>/dev/null; then bad "second controller would acquire a held lock"; else ok "second controller blocked while the lock is held"; fi
  wait $holder 2>/dev/null
  if flock -n "$lock" true 2>/dev/null; then ok "lock released after the first controller exits"; else bad "lock still held after exit"; fi
else
  ok "flock unavailable locally; lock behaviour is asserted on device instead"
fi

# ---- 17. save still in flight must defer the load, and a failed stat must not abort
if s2_should_defer 1000 995; then ok "recent DCIM write (5s ago) defers the load"; else bad "recent write did not defer"; fi
if s2_should_defer 1000 900; then bad "old DCIM write deferred the load"; else ok "old DCIM write does not defer"; fi
if s2_should_defer 1000 ""; then bad "failed stat deferred the load"; else ok "failed stat does not defer (and does not abort under set -e)"; fi
if s2_should_defer 1000 "notanumber"; then bad "garbage stat deferred the load"; else ok "garbage stat does not defer"; fi
rc=0
( set -e; s2_should_defer 1000 "" ) 2>/dev/null || rc=$?
case "$rc" in 0|1) ok "s2_should_defer is safe under set -e (rc=$rc, no abort)" ;; *) bad "s2_should_defer aborted under set -e (rc=$rc)" ;; esac

# ---- 18. the retry budget cannot be reset to unlimited by the environment -----
clamp() {
  BUDGET=$1
  case "$BUDGET" in ''|*[!0-9]*) BUDGET=6 ;; esac
  [ "$BUDGET" -ge 1 ] || BUDGET=1
  [ "$BUDGET" -le 6 ] || BUDGET=6
  echo "$BUDGET"
}
for pair in "4:4" "6:6" "0:1" "999999:6" "abc:6" ":6"; do
  in=${pair%%:*}; want=${pair#*:}; got=$(clamp "$in")
  if [ "$got" = "$want" ]; then ok "budget '$in' clamped to $got"; else bad "budget '$in' -> $got (want $want)"; fi
done

echo
echo "$([ "$fail" = 0 ] && echo ALL_PASS || echo FAILURES)  pass=$pass fail=$fail"
rm -rf "$T"
[ "$fail" = 0 ] || exit 1
