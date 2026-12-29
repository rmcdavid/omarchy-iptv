#!/bin/bash
# scripts/qa-lib-test.sh -- the rule-11 evidence for scripts/qa-lib.sh.
#
# Every predicate in the library replaces a check that could not fail. This
# file proves each one BOTH ways, in the order CLAUDE.md rule 11 asks for:
#
#   1. construct the condition that made the old check silently pass or
#      silently die, and show the new predicate refuses it;
#   2. remove that condition and show the new predicate passes.
#
# Where the old form is one line, it is reproduced here verbatim (`old_*`) and
# asserted to misbehave, so the evidence does not depend on anyone's memory of
# what the bug was.
#
# Bash plus python3/jq, and `node` for the one section that drives shell.qml's
# own focusWalk by extracting it (the gate already depends on node for
# tests/Model.test.js). No harness, no display, no network. A few seconds
# rather than one: three sections now RUN something -- run.sh against a stubbed
# transport, and two scenarios' refusal paths, which start nothing. Run by
# scripts/check.sh.
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
# shellcheck source=scripts/qa-lib.sh
. "$HERE/qa-lib.sh"

# F-HARNESS-109 (2026-11-14): qa_target_nested reads a wlroots variable as
# "this process is a nested compositor's child", so a suite started under a
# cage's child read every desk case below as nested (5 checks red under
# WLR_RENDERER=pixman with nothing wrong in the tree). The suite decides its
# own targets: both are dropped here, and the one case that is about them
# sets its own (tn's TNWLR).
unset WLR_BACKENDS WLR_RENDERER

TMP=$(mktemp -d "${TMPDIR:-/tmp}/qa-lib-test-XXXXXX")
trap 'rm -rf "$TMP"' EXIT

pass=0
fail=0
ok()  { printf 'PASS %s\n' "$*"; pass=$((pass + 1)); }
bad() { printf 'FAIL %s\n' "$*"; fail=$((fail + 1)); }
is()  { if [[ "$2" == "$3" ]]; then ok "$1"; else bad "$1 (got '$2', want '$3')"; fi; }
ck()  { if eval "$2"; then ok "$1"; else bad "$1"; fi; }
# st <label> <want-status> <cmd...>
st()  {
  local label=$1 want=$2 got
  shift 2
  "$@" >/dev/null 2>&1
  got=$?
  is "$label" "$got" "$want"
}

section() { printf '\n-- %s\n' "$*"; }

# ============================================================ qa_count (B4)

section "qa_count / D-PLY-9: the counting helper that returned two lines"

LOG="$TMP/harness.log"
: >"$LOG"

# The shipped form, verbatim from player-scenario.sh:149.
old_log_count() { grep -acE "$1" "$LOG" 2>/dev/null || echo 0; }

is "the shipped helper answered a no-match with TWO lines" \
   "$(old_log_count 'no-such-pattern' | wc -l)" "2"
is "and the value it produced was 0 newline 0" \
   "$(printf '%q' "$(old_log_count 'no-such-pattern')")" "$(printf '%q' "$(printf '0\n0')")"
# The kill: a failed arithmetic EXPANSION means bash never runs the command at
# all - so neither `pass` nor `fail` moved, and the run carried on and exited
# 0. The probe below has to be a subshell precisely BECAUSE `|| ran=no` would
# not run either: there is no in-band way to notice this from bash.
before=$(old_log_count 'no-such-pattern')
ran=$( { printf 'yes:%s\n' "$(( 1 - before ))"; } 2>/dev/null )
is "so the command consuming it never executed (this is what skipped the check)" \
   "${ran:-no}" "no"
ran=$( { printf 'yes:%s\n' "$(( 1 - $(qa_count 'no-such-pattern' "$LOG") ))"; } 2>/dev/null )
is "with qa_count the same command DOES execute" "${ran:-no}" "yes:1"

is "qa_count answers a no-match with exactly one line" \
   "$(qa_count 'no-such-pattern' "$LOG" | wc -l)" "1"
is "qa_count answers a no-match with 0" "$(qa_count 'no-such-pattern' "$LOG")" "0"
is "qa_count on a missing file is 0, one line" \
   "$(qa_count 'anything' "$TMP/not-here.log" | wc -l)" "1"
is "qa_count on a missing file is 0" "$(qa_count 'anything' "$TMP/not-here.log")" "0"

printf 'omarchy-iptv: mpv unresponsive, restarting player\n' >>"$LOG"
is "qa_count counts a match" "$(qa_count 'mpv unresponsive, restarting player' "$LOG")" "1"
printf 'noise\nomarchy-iptv: mpv unresponsive, restarting player\n' >>"$LOG"
is "qa_count counts both matches" "$(qa_count 'mpv unresponsive, restarting player' "$LOG")" "2"
printf 'omarchy-iptv: mpv unresponsive, restarting player' >>"$LOG"   # no trailing newline
is "qa_count does not undercount an unterminated last line" \
   "$(qa_count 'mpv unresponsive, restarting player' "$LOG")" "3"

# And now the assertion D-PLY-9 killed, driven end to end: it must MOVE a
# counter in both directions.
: >"$LOG"
b=$(qa_count 'mpv unresponsive, restarting player' "$LOG")
printf 'omarchy-iptv: mpv unresponsive, restarting player\n' >>"$LOG"
is "the P11 relaunch delta is computable and correct (one relaunch)" \
   "$(( $(qa_count 'mpv unresponsive, restarting player' "$LOG") - b ))" "1"
printf 'omarchy-iptv: mpv unresponsive, restarting player\n' >>"$LOG"
is "and a SECOND relaunch makes that same expression say 2, not die" \
   "$(( $(qa_count 'mpv unresponsive, restarting player' "$LOG") - b ))" "2"

# ====================================================== sentinels (F1)

section "sentinels / F1: tooling failure must not look like a service answer"

STATE_OK="$TMP/state-ok.json"
printf '{"session":{"id":"t:live1"}}\n' >"$STATE_OK"
printf '{"favorites":[]}\n' >"$TMP/state-nosession.json"
printf 'not json at all\n' >"$TMP/state-broken.json"

is "qa_session_id reads a real record" "$(qa_session_id "$STATE_OK")" "t:live1"
is "a missing state file is NOFILE, not ''" "$(qa_session_id "$TMP/gone.json")" "NOFILE"
is "an unparseable state file is NOFILE, not ''" "$(qa_session_id "$TMP/state-broken.json")" "NOFILE"
is "a parsed file with no record is NOSESSION" "$(qa_session_id "$TMP/state-nosession.json")" "NOSESSION"

STATE_JSON='{"service":{"playing":true,"nowPlaying":{"id":"t:live1"},"failedAt":{}}}'
is "qa_field reads a value" "$(qa_field "d['nowPlaying']['id']" "$STATE_JSON")" "t:live1"
is "qa_field renders a bool as JSON" "$(qa_field "d['playing']" "$STATE_JSON")" "true"
is "an absent field is NOFIELD, not ''" "$(qa_field "d['failedAt'].get('t:live1')" "$STATE_JSON")" "NOFIELD"
is "a dead IPC (empty answer) is NOSTATE, not ''" "$(qa_field "d['playing']" "")" "NOSTATE"
is "an unparseable answer is NOSTATE, not ''" "$(qa_field "d['playing']" "garbage")" "NOSTATE"

# The P14 shape. `is "... raises no second mark" "$(svc ...)" ""` demanded
# exactly the value every failure mode of the tooling produced.
old_field() { python3 -c '
import json, sys
try: d = json.loads(sys.argv[2])["service"]
except Exception: print(""); raise SystemExit(0)
try: v = eval(sys.argv[1])
except Exception: v = None
print(json.dumps(v) if isinstance(v, bool) else ("" if v is None else v))' "$1" "$2" 2>/dev/null; }
is "the old helper answered a DEAD IPC with exactly the expected ''" \
   "$(old_field "d['failedAt'].get('t:live1')" "")" ""
ck "so the P14 assertion passed with no service behind it at all" \
   '[[ "$(old_field "d['\''failedAt'\''].get('\''t:live1'\'')" "")" == "" ]]'
ck "the same assertion against qa_field now FAILS on a dead IPC" \
   '[[ "$(qa_field "d['\''failedAt'\''].get('\''t:live1'\'')" "")" != "NOFIELD" ]]'
ck "and still PASSES when the service really answers 'no mark'" \
   '[[ "$(qa_field "d['\''failedAt'\''].get('\''t:live1'\'')" "$STATE_JSON")" == "NOFIELD" ]]'

section "qa_json_field / qa_guide_field (M2-03 CN23: the number verbs)"

# What a tree WITH the four verbs answers, and what one without them answers.
# The second shape is the whole reason these predicates exist: every field is
# null, so a check written against a bare value would read the absence as the
# answer and pass against a harness that cannot drive the feature at all.
NUM_OK='{"ok":true,"error":"","active":true,"buffer":"10","kind":"prefix","label":"101","targetName":"BBC One HD","matches":1,"ordinal":1,"scopeId":"all","cursorIndex":3,"query":"","resume":false,"hasNumbers":true}'
NUM_NOVERB='{"ok":false,"error":"no_verb","active":null,"buffer":null,"kind":null,"label":null,"targetName":null,"matches":null,"ordinal":null,"scopeId":null,"cursorIndex":null,"query":null,"resume":null,"hasNumbers":null}'
STATE_GUIDE='{"guide":{"cursorIndex":3,"hasNumbers":true,"numberEntry":{"active":false,"buffer":"","resume":true}},"service":{"playing":false}}'
STATE_NOGUIDE='{"guide":null,"service":{"playing":false}}'

is "qa_json_field reads a value"          "$(qa_json_field "d['buffer']" "$NUM_OK")" "10"
is "qa_json_field renders a bool as JSON" "$(qa_json_field "d['active']" "$NUM_OK")" "true"
is "a number the entry really reports"    "$(qa_json_field "d['cursorIndex']" "$NUM_OK")" "3"
# The no-verb answer carries `active` as a PRESENT null (the harness reports
# every field, null where the tree has nothing): NULL since round 5, and
# still not "false", which is the whole point.
is "a tree without the verb answers NULL (a present null), not false" "$(qa_json_field "d['active']" "$NUM_NOVERB")" "NULL"
is "and the error it carries is readable" "$(qa_json_field "d['error']" "$NUM_NOVERB")" "no_verb"
is "a dead IPC is NOSTATE, not ''"        "$(qa_json_field "d['active']" "")" "NOSTATE"
is "an unparseable answer is NOSTATE"     "$(qa_json_field "d['active']" "{oops")" "NOSTATE"
# The bug shape this prevents, written out: `active` null reading as inactive.
old_number_field() { python3 -c '
import json, sys
try: d = json.loads(sys.argv[2])
except Exception: print(""); raise SystemExit(0)
try: v = eval(sys.argv[1])
except Exception: v = None
print(json.dumps(v) if isinstance(v, bool) else ("" if v is None else v))' "$1" "$2" 2>/dev/null; }
ck "a bare reader answers the no-verb tree with '', which an 'is it off?' check accepts" \
   '[[ "$(old_number_field "d['\''active'\'']" "$NUM_NOVERB")" != "true" ]]'
ck "qa_json_field refuses to let that count as an answer" \
   '[[ "$(qa_json_field "d['\''active'\'']" "$NUM_NOVERB")" == "NULL" ]]'
ck "and still reports a real 'not active' as false" \
   '[[ "$(qa_json_field "d['\''active'\'']" "{\"active\":false}")" == "false" ]]'
# D-SINK-19 round 4 (the live review's P3): a key that is THERE and holds
# null, and a key that is NOT there, are two answers. The harness reports a
# service property the tree lacks as null, so one sentinel for both let
# `held:NOFIELD` read "nothing held" on a tree with no instrument at all.
is "a PRESENT null is NULL, not NOFIELD"            "$(qa_json_field "d['active']" '{"active":null}')" "NULL"
is "an ABSENT key is NOFIELD, not NULL"             "$(qa_json_field "d['active']" '{"other":1}')" "NOFIELD"
is "a key under a null parent raises, so NOFIELD"  "$(qa_json_field "d['a']['k']" '{"a":null}')" "NOFIELD"
ck "qa_value rejects NULL"                          '! qa_value "$QA_NULL"'
# The one-sentinel fold this replaces, written out: both answers read the same.
old_json_fold() { python3 -c '
import json, sys
try: d = json.loads(sys.argv[2])
except Exception: print("NOSTATE"); raise SystemExit(0)
try: v = eval(sys.argv[1])
except Exception: v = None
print(json.dumps(v) if isinstance(v, bool) else ("NOFIELD" if v is None else v))' "$1" "$2" 2>/dev/null; }
is "the one-sentinel fold could not tell a present null from an absent key (the shape replaced)" \
   "$(old_json_fold "d['active']" '{"active":null}') $(old_json_fold "d['active']" '{"other":1}')" "NOFIELD NOFIELD"

is "qa_guide_field digs into the guide half"   "$(qa_guide_field "d['cursorIndex']" "$STATE_GUIDE")" "3"
is "it reaches the nested entry"               "$(qa_guide_field "d['numberEntry']['resume']" "$STATE_GUIDE")" "true"
is "a guide that never loaded is NOSTATE"      "$(qa_guide_field "d['cursorIndex']" "$STATE_NOGUIDE")" "NOSTATE"
is "a state() answer without a guide key is NOSTATE" "$(qa_guide_field "d['cursorIndex']" '{"service":{}}')" "NOSTATE"
is "a dead IPC is NOSTATE here too"            "$(qa_guide_field "d['cursorIndex']" "")" "NOSTATE"
is "a pre-M2-03 guide answers NOFIELD for the new key" "$(qa_guide_field "d['hasNumbers']" '{"guide":{"cursorIndex":3}}')" "NOFIELD"

ck "qa_value rejects the empty string"  '! qa_value ""'
ck "qa_value rejects NOSTATE"           '! qa_value "$QA_NO_STATE"'
ck "qa_value rejects NOFIELD"           '! qa_value "$QA_NO_FIELD"'
ck "qa_value rejects NOFILE"            '! qa_value "$QA_NO_FILE"'
ck "qa_value rejects NOSESSION"         '! qa_value "$QA_NO_SESSION"'
ck "qa_value accepts a real answer"     'qa_value "t:live1"'

# ======================================================== qa_cmdline (A5)

section "qa_cmdline / A5: an empty pid used to read the KERNEL command line"

old_cmdline_of() { tr '\0' ' ' <"/proc/$1/cmdline" 2>/dev/null; }
kernel=$(old_cmdline_of "")
ck "the shipped helper with an empty pid returned the kernel command line" \
   '[[ -n "$kernel" ]]'
# The six S-03 sweeps at :253-257 against that value, verbatim in shape:
ck "so 'no URL on the command line' passed against it"        '[[ "$kernel" != *"://"* ]]'
ck "so 'no credential on the command line' passed against it" '[[ "$kernel" != *"s3cr3tpw"* ]]'
st "qa_cmdline refuses an empty pid"        1 qa_cmdline ""
st "qa_cmdline refuses a non-numeric pid"   1 qa_cmdline "abc"
st "qa_cmdline refuses a pid that is gone"  1 qa_cmdline 99999999
st "qa_cmdline reads a live process"        0 qa_cmdline "$$"
ck "and what it read is this shell's own argv" '[[ "$(qa_cmdline $$)" == *bash* ]]'

# D-SINK-102 (2026-11-15): every player this tree starts carries the relay's
# deny-all pin, `--http-proxy=http://127.0.0.1:<port>`, and player-scenario's
# P2 and P5 and tls-scenario's S5 read it as "a URL on the command line"
# (measured: P2 and P5 red in the cage on 866bf34). qa_cmdline_sans_relay_pin
# leaves out that one form and nothing else. Three sleepers of this shell's
# own, with crafted argvs, each signalled only by the pid bash handed it and
# only while its command line still reads as ours.
PIN_CODE='import time; time.sleep(30)'
python3 -c "$PIN_CODE" --input-ipc-server=/x.sock --http-proxy=http://127.0.0.1:43123 >/dev/null 2>&1 & PIN_OK=$!
python3 -c "$PIN_CODE" --http-proxy=http://iptv:0123456789abcdef0123456789abcdef@127.0.0.1:43123 >/dev/null 2>&1 & PIN_CRED=$!
python3 -c "$PIN_CODE" --http-proxy=http://127.0.0.1:043123 --http-proxy=http://10.0.0.1:80 --http-proxy=http://127.0.0.1:65536 >/dev/null 2>&1 & PIN_ODD=$!
for pin_pid in "$PIN_OK" "$PIN_CRED" "$PIN_ODD"; do
  for ((i = 0; i < 50; i++)); do [[ $(qa_cmdline "$pin_pid") == *"time.sleep(30)"* ]] && break; sleep 0.1; done
done
ck "control: qa_cmdline reads the deny-all pin as a URL" '[[ "$(qa_cmdline "$PIN_OK")" == *"://"* ]]'
ck "qa_cmdline_sans_relay_pin leaves the deny-all pin out and keeps the rest" \
   '[[ "$(qa_cmdline_sans_relay_pin "$PIN_OK")" != *"://"* && "$(qa_cmdline_sans_relay_pin "$PIN_OK")" == *"--input-ipc-server=/x.sock"* ]]'
ck "and keeps a pin that carries a credential, which the sweep then reads as a URL" \
   '[[ "$(qa_cmdline_sans_relay_pin "$PIN_CRED")" == *"iptv:0123456789abcdef"*"@127.0.0.1:43123"* ]]'
ck "and keeps a leading zero, another host and a port past 65535" \
   '[[ "$(qa_cmdline_sans_relay_pin "$PIN_ODD")" == *":043123 "*"10.0.0.1:80 "*":65536 "* ]]'
st "qa_cmdline_sans_relay_pin refuses an empty pid" 1 qa_cmdline_sans_relay_pin ""
for pin_pid in "$PIN_OK" "$PIN_CRED" "$PIN_ODD"; do
  [[ $(qa_cmdline "$pin_pid") == *"time.sleep(30)"* ]] && kill "$pin_pid" 2>/dev/null
  wait "$pin_pid" 2>/dev/null
done

# ======================================================== qa_leak_scan (A1)

section "qa_leak_scan / A1: 'redaction ok' on a capture that caught nothing"

J="$TMP/journal.txt"; Q="$TMP/qs-log.txt"
LEAK='(https?|rtsp|rtmp)://[^ ]*[@?]|password=|username='
: >"$J"; : >"$Q"
# The shipped form, verbatim in shape from qa-live.sh:186.
old_sweep() { grep -nE "$LEAK" "$J" "$Q" 2>/dev/null && echo "REDACTION FAILURE" || echo "redaction ok"; }
is "the shipped sweep called two EMPTY captures 'redaction ok'" "$(old_sweep)" "redaction ok"
st "qa_leak_scan calls that vacuous, not clean" 2 qa_leak_scan 'omarchy-iptv' "$LEAK" "$J" "$Q"

printf 'journalctl: Failed to add match: Invalid argument\n' >"$J"
is "the shipped sweep called a FAILED journalctl 'redaction ok'" "$(old_sweep)" "redaction ok"
st "qa_leak_scan still calls it vacuous" 2 qa_leak_scan 'omarchy-iptv' "$LEAK" "$J" "$Q"

st "qa_leak_scan is vacuous when a capture file is missing" \
   2 qa_leak_scan 'omarchy-iptv' "$LEAK" "$TMP/no-journal.txt" "$Q"

printf 'omarchy-shell[1]: omarchy-iptv: playlist http://host (3 channels)\n' >"$J"
printf 'omarchy-iptv: guide opened\n' >"$Q"
st "with a real capture and no leak it passes" 0 qa_leak_scan 'omarchy-iptv' "$LEAK" "$J" "$Q"

printf 'omarchy-shell[1]: omarchy-iptv: playlist http://u:p@host/x.m3u?token=1\n' >>"$J"
st "and it FAILS the moment a credential appears" 1 qa_leak_scan 'omarchy-iptv' "$LEAK" "$J" "$Q"
# F-HARNESS-96's sibling: the red names WHERE, never WHAT. Its text is the
# leak, and a caller that lets the output reach its transcript (rewind's R6,
# qa-live's REDACTION FAILURE) would copy the credential into the evidence.
is "the red prints the leaking line's location and nothing else" \
   "$(qa_leak_scan 'omarchy-iptv' "$LEAK" "$J" "$Q")" "$J:2"
# A leak on a line that is not ours is still a leak in our evidence bundle.
printf 'someone-else: http://u:p@host/x\n' >"$J"
st "a leak on an unlabelled line still fails, given a live capture" \
   1 qa_leak_scan 'omarchy-iptv' "$LEAK" "$J" "$Q"
# But with nothing of ours anywhere, there is no evidence either way.
: >"$Q"; printf 'someone-else: http://u:p@host/x\n' >"$J"
st "a capture holding none of our lines is vacuous, never 'ok'" \
   2 qa_leak_scan 'omarchy-iptv' "$LEAK" "$J" "$Q"

# =================================================== qa_leak_on_labelled (A4)

section "qa_leak_on_labelled / A4: the Sources privacy sweep"

SL="$TMP/scenario.log"
LABELS='sourceProbeFinished|sourceSwitched|updateEntryInline'
: >"$SL"
old_labelled() { ! grep -E "$LABELS" "$SL" | grep -qE "://"; }
ck "the shipped sweep PASSED on an empty log"  'old_labelled'
st "qa_leak_on_labelled calls that vacuous"    2 qa_leak_on_labelled "$LABELS" '://' "$SL"

printf 'some other line http://user:pw@host/x\n' >"$SL"
ck "the shipped sweep PASSED on a log leaking a URL on an unlabelled line" 'old_labelled'
st "qa_leak_on_labelled is still vacuous there (no labelled line to judge)" \
   2 qa_leak_on_labelled "$LABELS" '://' "$SL"

printf 'omarchy-iptv sourceSwitched {"id":"584a58e5"}\n' >>"$SL"
st "with a labelled line present and clean, it passes" 0 qa_leak_on_labelled "$LABELS" '://' "$SL"
printf 'omarchy-iptv sourceProbeFinished {"url":"http://u:p@host/x"}\n' >>"$SL"
st "and it fails when a labelled line leaks" 1 qa_leak_on_labelled "$LABELS" '://' "$SL"
is "and names the FILE's line of the labelled leak, never its text (the unlabelled line 1 is not judged)" \
   "$(qa_leak_on_labelled "$LABELS" '://' "$SL")" "$SL:3"

st "qa_answer_lacks calls an empty IPC answer vacuous" 2 qa_answer_lacks '://' ""
st "qa_answer_lacks passes a real answer with no URL"  0 qa_answer_lacks '://' '{"service":{"channels":20}}'
st "qa_answer_lacks fails a real answer carrying one"  1 qa_answer_lacks '://' '{"url":"http://h/x"}'

# =================================================== qa_json_normalized (A3)

section "qa_json_normalized / A3: 'shell.json restored' from two failed jq runs"

BEFORE="$TMP/shell.json.before"; AFTER="$TMP/shell.json"
old_restore() { diff <(jq -S . "$BEFORE" 2>/dev/null) <(jq -S . "$AFTER" 2>/dev/null) >/dev/null 2>&1 && echo "shell.json restored" || echo "differs"; }
# Both jq calls failing is the false all-clear: two empty substitutions
# compare equal and the phase reports the user's config restored.
rm -f "$BEFORE" "$AFTER"
is "the shipped diff reported 'restored' when BOTH jq runs failed" "$(old_restore)" "shell.json restored"
st "qa_json_normalized refuses a missing file"       1 qa_json_normalized "$BEFORE"
printf '{"bar": oops\n' >"$BEFORE"; printf '{"bar": oops\n' >"$AFTER"
is "the same all-clear on two MALFORMED files" "$(old_restore)" "shell.json restored"
st "qa_json_normalized refuses malformed JSON"       1 qa_json_normalized "$BEFORE"
: >"$BEFORE"; : >"$AFTER"
is "and on two EMPTY files (jq exits 0 printing nothing)" "$(old_restore)" "shell.json restored"
st "qa_json_normalized refuses an empty file"        1 qa_json_normalized "$BEFORE"
printf '{"bar":{"layout":[[{"id":"x"}]]}}\n' >"$AFTER"
cp "$AFTER" "$BEFORE"
st "qa_json_normalized accepts a real snapshot"      0 qa_json_normalized "$BEFORE"
ck "and two real snapshots compare equal"            '[[ "$(qa_json_normalized "$BEFORE")" == "$(qa_json_normalized "$AFTER")" ]]'
printf '{"bar":{"layout":[[{"id":"x"},{"id":"io.github.rmcdavid.iptv"}]]}}\n' >"$AFTER"
ck "and a real difference is still seen"             '[[ "$(qa_json_normalized "$BEFORE")" != "$(qa_json_normalized "$AFTER")" ]]'

# ================================================ qa_model_files (D-REL-5)

section "qa_model_files / D-REL-5: a seam grep over the model reads every part, or says it cannot"

MROOT="$TMP/split-tree"
mkdir -p "$MROOT/model"
printf '// header\n// Generated by scripts/split-model.mjs (D-REL-5): x\nexport {\n  a\n} from "./model/one.mjs"\nexport {} from "./model/two.mjs"\n' >"$MROOT/Model.mjs"
printf 'function a() {\n  return 1\n}\n' >"$MROOT/model/one.mjs"
printf 'function marker() {\n}\nfunction marker2() {\n}\n' >"$MROOT/model/two.mjs"
is "the aggregator first, then each part it names, in its order" \
   "$(qa_model_files "$MROOT" | sed "s#^$MROOT/##" | tr '\n' ' ')" "Model.mjs model/one.mjs model/two.mjs "
is "a part with no public name is still a part (its export {} line names it)" \
   "$(qa_model_count '^function marker' "$MROOT")" "2"
is "the count is across the parts, not one file" "$(qa_model_count '^function ' "$MROOT")" "3"
rm "$MROOT/model/two.mjs"
st "an aggregator naming a part that is not there is refused" 1 qa_model_files "$MROOT"
is "and the count prints nothing rather than a 0" "$(qa_model_count '^function ' "$MROOT")" ""
printf '// nothing generated here\n' >"$MROOT/Model.mjs"
st "an aggregator that names no part is refused" 1 qa_model_files "$MROOT"
rm "$MROOT/Model.mjs"
st "a root with no model at all is refused" 1 qa_model_files "$MROOT"
printf 'function old() {\n}\n' >"$MROOT/Model.js"
is "a tree from before the split answers with its one-file Model.js" \
   "$(qa_model_files "$MROOT" | sed "s#^$MROOT/##")" "Model.js"
is "and is counted like one" "$(qa_model_count '^function old' "$MROOT")" "1"
is "this repository's own model is the aggregator plus every part it names" \
   "$(qa_model_files "$ROOT" | wc -l | tr -d ' ')" \
   "$(( 1 + $(grep -cE '^(\}|export \{\}) from "\./model/' "$ROOT/Model.mjs") ))"

# ================================================ qa_helper_parts (D-REL-7)

section "qa_helper_parts / D-REL-7: a copy of the helper takes every part, or says it cannot"

is "on this tree it names exactly the parts scripts/helper_files.py names" \
   "$(qa_helper_parts "$ROOT" | sed "s#^$ROOT/##" | tr '\n' ' ')" \
   "$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1] + "/scripts"); import helper_files; print("".join(p + " " for p in helper_files.part_paths(sys.argv[1])), end="")' "$ROOT")"
HROOT="$TMP/helper-tree"
mkdir -p "$HROOT/bin/helper"
printf 'import sys\nHELPER_PARTS = (\n    ("01-a.py", 1, 0x00000000),\n    ("02-b.py", 12, 0x0000abcd),\n)\n' >"$HROOT/bin/omarchy-iptv"
: >"$HROOT/bin/helper/01-a.py"; : >"$HROOT/bin/helper/02-b.py"
is "the parts, in the stub's order" \
   "$(qa_helper_parts "$HROOT" | sed "s#^$HROOT/##" | tr '\n' ' ')" "bin/helper/01-a.py bin/helper/02-b.py "
rm "$HROOT/bin/helper/02-b.py"
st "a named part that is not there is refused" 1 qa_helper_parts "$HROOT"
is "and nothing is printed" "$(qa_helper_parts "$HROOT")" ""
printf 'import sys\nHELPER_PARTS = (\n)\n' >"$HROOT/bin/omarchy-iptv"
st "a block that names nothing is refused" 1 qa_helper_parts "$HROOT"
printf 'def main():\n    return 0\n' >"$HROOT/bin/omarchy-iptv"
st "a one-file helper from before the split has no parts, and that is fine" 0 qa_helper_parts "$HROOT"
is "and prints nothing" "$(qa_helper_parts "$HROOT")" ""
rm "$HROOT/bin/omarchy-iptv"
st "a root with no helper at all is refused" 1 qa_helper_parts "$HROOT"
# F-HARNESS-34. A CRLF checkout (core.autocrlf=true before .gitattributes
# existed) ends every stub line in CR, and the reader's `^HELPER_PARTS = ($`
# and `/^)$/` never matched one: on this machine's grep (ugrep in grep mode,
# which lets `$` match before a CR) the block was found and the sed range was
# not, so the shipped reader REFUSED (exit 1, nothing printed) -- a split
# helper read as one that cannot start -- and on a grep whose `$` is strict it
# reads as a ONE-FILE helper, exit 0 and no parts, so a slow tree would stage
# the stub alone. The stub itself reads its parts with CRLF as LF (D-REL-11),
# so the reader now does the same. The real tree's stub and parts, copied
# with CRLF line endings: the same parts in the same order (eleven until
# D-SINK-102 added the relay's, twelve until the recording part).
# The count the checks below expect is the python reader's, never a literal
# (J1046: the literal twelve went red when the stub took its thirteenth
# part): scripts/helper_files.py reads the stub with ast, a reader
# independent of qa_helper_parts, and the first check of this section holds
# the two to the same list. It must name more than one part, or a "0 0"
# answer below would read as agreement.
PARTS_N=$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1] + "/scripts"); import helper_files; print(len(helper_files.part_paths(sys.argv[1])))' "$ROOT")
st "the python reader names more than one part on this tree" 0 test "${PARTS_N:-0}" -gt 1
HCRLF="$TMP/helper-crlf"
mkdir -p "$HCRLF/bin/helper"
sed 's/$/\r/' "$ROOT/bin/omarchy-iptv" >"$HCRLF/bin/omarchy-iptv"
for hp in "$ROOT"/bin/helper/*.py; do sed 's/$/\r/' "$hp" >"$HCRLF/bin/helper/${hp##*/}"; done
is "a CRLF copy of the stub yields the same parts as the LF tree, in order" \
   "$(qa_helper_parts "$HCRLF" | sed "s#^$HCRLF/##" | tr '\n' ' ')" \
   "$(qa_helper_parts "$ROOT" | sed "s#^$ROOT/##" | tr '\n' ' ')"
is "and that is all $PARTS_N of them, not none" "$(qa_helper_parts "$HCRLF" | wc -l | tr -d ' ')" "$PARTS_N"
# The old reader, verbatim from a9d20f9's qa-lib.sh, against the same copy:
# whichever grep is on PATH, it does not answer the parts.
old_helper_parts() {
  local root=$1 rel
  local -a parts=()
  [[ -f $root/bin/omarchy-iptv ]] || return 1
  grep -q '^HELPER_PARTS = ($' "$root/bin/omarchy-iptv" || return 0
  mapfile -t parts < <(sed -n '/^HELPER_PARTS = ($/,/^)$/s/^    ("\([0-9][0-9]-[a-z][a-z0-9-]*\.py\)", [1-9][0-9]*, 0x[0-9a-f]\{8\}),$/\1/p' "$root/bin/omarchy-iptv")
  (( ${#parts[@]} > 0 )) || return 1
  for rel in "${parts[@]}"; do [[ -f $root/bin/helper/$rel ]] || return 1; done
  for rel in "${parts[@]}"; do printf '%s\n' "$root/bin/helper/$rel"; done
}
is "the shipped reader answered a CRLF stub with no parts at all (the shape replaced)" \
   "$(old_helper_parts "$HCRLF" | wc -l | tr -d ' ')" "0"
# F-HARNESS-50 (2026-10-26). Every caller runs this reader under `pipefail`,
# and 81853f7's shape was `tr -d '\r' <stub | grep -q '^HELPER_PARTS = ($'
# || return 0`: grep -q exits on the match, 6,294 bytes into the 9,137-byte
# stub, tr's next write takes SIGPIPE, the pipeline answers 141, and the
# reader said "a one-file helper" -- no parts, status 0 -- 5 calls in 1500
# under 2x CPU oversubscription, and a red gate. Here the writer is made
# deterministic: `tr` is shadowed, in a subshell, by one that writes 8,192
# bytes, pauses, then writes the rest -- the recheck's slow writer, the
# scheduler's bad day and nothing a real tr cannot do. LC_ALL=C makes the
# 8,192 bytes. The 81853f7 reader, verbatim, is the proof the writer bites.
old_helper_parts_pipe() {
  local root=$1 rel
  local -a parts=()
  [[ -f $root/bin/omarchy-iptv ]] || return 1
  tr -d '\r' <"$root/bin/omarchy-iptv" | grep -q '^HELPER_PARTS = ($' || return 0
  mapfile -t parts < <(tr -d '\r' <"$root/bin/omarchy-iptv" | sed -n '/^HELPER_PARTS = ($/,/^)$/s/^    ("\([0-9][0-9]-[a-z][a-z0-9-]*\.py\)", [1-9][0-9]*, 0x[0-9a-f]\{8\}),$/\1/p')
  (( ${#parts[@]} > 0 )) || return 1
  for rel in "${parts[@]}"; do [[ -f $root/bin/helper/$rel ]] || return 1; done
  for rel in "${parts[@]}"; do printf '%s\n' "$root/bin/helper/$rel"; done
}
slow_tr_parts() {   # slow_tr_parts <pipefail 0|1> <reader> <root> -> "<status> <parts>"
  ( export LC_ALL=C
    if (( $1 )); then set -o pipefail; else set +o pipefail; fi
    tr() { local d; d=$(command tr "$@") || return; printf '%s' "${d:0:8192}"; sleep 0.5; printf '%s\n' "${d:8192}"; }
    out=$("$2" "$3"); rc=$?
    n=0; [[ -n $out ]] && n=$(wc -l <<<"$out")
    printf '%s %s\n' "$rc" "$n" )
}
is "81853f7's reader under pipefail and the slow writer: a one-file helper, status 0, no parts (the defect)" \
   "$(slow_tr_parts 1 old_helper_parts_pipe "$ROOT")" "0 0"
is "the same reader and writer without pipefail finds all $PARTS_N, so it is the status and not the bytes" \
   "$(slow_tr_parts 0 old_helper_parts_pipe "$ROOT")" "0 $PARTS_N"
is "qa_helper_parts under pipefail and the slow writer names all $PARTS_N parts, status 0" \
   "$(slow_tr_parts 1 qa_helper_parts "$ROOT")" "0 $PARTS_N"
# The same reader's other masked writer failure: a stub that exists and
# cannot be READ. 81853f7 answered it as a one-file helper too (tr failed,
# grep saw nothing, `|| return 0`). Root reads a mode-000 file, so there
# the case cannot be built and both checks say so instead of passing.
HUNREAD="$TMP/helper-unread"
mkdir -p "$HUNREAD/bin/helper"
cp "$ROOT/bin/omarchy-iptv" "$HUNREAD/bin/omarchy-iptv"; chmod 000 "$HUNREAD/bin/omarchy-iptv"
if [[ -r $HUNREAD/bin/omarchy-iptv ]]; then
  bad "an unreadable stub could not be made here (running as root?); the two checks below cannot be graded"
  bad "(the second of them)"
else
  is "81853f7's reader read an unreadable stub as a one-file helper: status 0" \
     "$(old_helper_parts_pipe "$HUNREAD" >/dev/null 2>&1; echo $?)" "0"
  st "qa_helper_parts refuses a stub it cannot read (1), never a one-file helper" 1 qa_helper_parts "$HUNREAD"
fi
chmod 600 "$HUNREAD/bin/omarchy-iptv"

# ============================== qa_service_files / qa_service_text (D-REL-14)

section "qa_service_files / qa_service_text / D-REL-14: the service is the files Service.qml declares, read whole or not at all"

# Each refusal below reads a status and what was printed in one string, so a
# library without the two functions (127, nothing printed) is red there too,
# never green on a "nothing is printed" line of its own.
SVF="$ROOT/tests/fixtures/service-split"
# The shell's list against the OTHER engine's, path for path, where the list
# is not Service.qml alone (qa_service_files is python's reader behind a
# wrapper, so a check against python would only test the wrapper).
is "on the shared fixture qa_service_files names, path for path, the files tests/service-files.js names" \
   "$(qa_service_files "$SVF" | tr '\n' ' ')" \
   "$(node -e 'const SF = require(process.argv[1]); process.stdout.write(SF.serviceFiles(process.argv[2]).map(f => f + " ").join(""))' "$ROOT/tests/service-files.js" "$SVF")"
# D-REL-14 C3 (2026-11-23): this tree declares two code-behinds, the M5-01
# region's, so these two pins flipped from "Service.qml alone" and "the view
# is Service.qml, byte for byte" (true of every tree before the move) to the
# three files and the other engine's view. C4 (2026-11-24) added pip's and
# player's, so the first now names the five files; the second holds for any
# split tree and stands. Recording (M2-06, 2026-12-28) added record's.
is "and on this tree that is Service.qml and its five code-behinds, pip's, player's, record's, rewind's and sources'" \
   "$(qa_service_files "$ROOT" | sed "s#^$ROOT/##" | tr '\n' ' '; printf '%s' "${PIPESTATUS[0]}")" "Service.qml Service-pip.js Service-player.js Service-record.js Service-rewind.js Service-sources.js 0"
node -e 'process.stdout.write(require(process.argv[1]).serviceText(process.argv[2]))' "$ROOT/tests/service-files.js" "$ROOT" >"$TMP/service-view-node.txt" 2>/dev/null
ck "on this tree qa_service_text is the inline view tests/service-files.js reads, byte for byte, and not Service.qml's own text" \
   'qa_service_text "$ROOT" | cmp -s - "$TMP/service-view-node.txt" && ! cmp -s "$TMP/service-view-node.txt" "$ROOT/Service.qml"'
is "on the shared fixture it names Service.qml, then its one code-behind" \
   "$(qa_service_files "$SVF" | sed "s#^$SVF/##" | tr '\n' ' ')" "Service.qml Service-demo.js "
ck "and qa_service_text is the fixture's inline.txt, byte for byte" 'qa_service_text "$SVF" | cmp -s - "$SVF/inline.txt"'
SVT="$TMP/service-tree"
mkdir -p "$SVT" && cp "$SVF/Service.qml" "$SVF/Service-demo.js" "$SVT/"
is "a copy holding both files is read like the fixture" \
   "$(qa_service_files "$SVT" | sed "s#^$SVT/##" | tr '\n' ' '; printf '%s' "${PIPESTATUS[0]}")" "Service.qml Service-demo.js 0"
rm "$SVT/Service-demo.js"
is "a declared code-behind that is not there is refused (1), and nothing is printed" \
   "$(qa_service_files "$SVT"; printf '%s' "$?")" "1"
is "and the text is refused the same way" "$(qa_service_text "$SVT"; printf '%s' "$?")" "1"
rm "$SVT/Service.qml"
is "a root with no Service.qml at all is refused by qa_service_files" "$(qa_service_files "$SVT"; printf '%s' "$?")" "1"
is "and by qa_service_text" "$(qa_service_text "$SVT"; printf '%s' "$?")" "1"
sed 's/{ return ServiceDemo\.bump(by) }/{ return ServiceDemo.bump(by, 1) }/' "$SVF/Service.qml" >"$SVT/Service.qml"
cp "$SVF/Service-demo.js" "$SVT/"
is "a forwarder that is not exactly its function's is refused, never kept as root text" \
   "$(qa_service_text "$SVT"; printf '%s' "$?")" "1"
# F-HARNESS-34's shape: a CRLF checkout. QML reads the same imports there, so
# the files are the same and the view is inline.txt, CR for CR.
SVC="$TMP/service-crlf"
mkdir -p "$SVC"
for svf in Service.qml Service-demo.js inline.txt; do sed 's/$/\r/' "$SVF/$svf" >"$SVC/$svf"; done
is "a CRLF copy of the fixture names the same files" \
   "$(qa_service_files "$SVC" | sed "s#^$SVC/##" | tr '\n' ' ')" "Service.qml Service-demo.js "
ck "and its view is the CRLF inline.txt, CR for CR" 'qa_service_text "$SVC" | cmp -s - "$SVC/inline.txt"'
# F-HARNESS-123: a --baseline export from before D-REL-5 (2026-10-12) imports
# its one-file model as `import "Model.js" as Model`. That is the model, not
# a code-behind: on 9b80fcb's readers the import read as a declaration and
# every seam over the service read "cannot be read" (chno-scenario's
# check-tree over the pre-M2-03 export, 87a31f7).
SVO="$TMP/service-before-rel5"
mkdir -p "$SVO"
printf 'import QtQuick\nimport "Model.js" as Model\nItem {\n  function a(x) { return Model.a(x) }\n}\n' >"$SVO/Service.qml"
printf 'function a(x) {\n  return x\n}\n' >"$SVO/Model.js"
is "a tree from before D-REL-5, its model Model.js, is Service.qml alone: the model's import is no code-behind" \
   "$(qa_service_files "$SVO" | sed "s#^$SVO/##" | tr '\n' ' '; printf '%s' "${PIPESTATUS[0]}")" "Service.qml 0"
ck "and its text is its Service.qml, byte for byte" 'qa_service_text "$SVO" | cmp -s - "$SVO/Service.qml"'
# The two slow trees stage the service whole: key-scenario.sh's
# stage_slow_tree and rewind-scenario.sh's R16 tree, each taken out of its
# scenario and run over a plugin tree whose service has a code-behind (the
# fixture's two files beside this tree's model, helper and other entry
# points). On 9ed04be's scenarios, which copied Service.qml by name, the
# code-behind was left behind: "0 same differs".
STP="$TMP/stage-plugin"
mkdir -p "$STP/bin/helper" "$STP/model"
cp "$ROOT/manifest.json" "$ROOT/Guide.qml" "$ROOT/BarWidget.qml" "$STP/"
cp "$ROOT/bin/omarchy-iptv" "$STP/bin/omarchy-iptv"
while IFS= read -r svf; do cp "$svf" "$STP/${svf#"$ROOT/"}"; done < <(qa_model_files "$ROOT"; qa_helper_parts "$ROOT")
cp "$SVF/Service.qml" "$SVF/Service-demo.js" "$STP/"
staged_whole() {   # staged_whole <staged tree>: each service file's verdict
  local svf
  for svf in Service.qml Service-demo.js; do cmp -s "$STP/$svf" "$1/$svf" && printf 'same ' || printf 'differs '; done
}
KSC="$ROOT/scripts/dev-harness/key-scenario.sh"
st "stage_slow_tree is taken out of key-scenario.sh whole" 0 qa_extract "$KSC" '^stage_slow_tree\(\) \{' '^\}$'
qa_extract "$KSC" '^stage_slow_tree\(\) \{' '^\}$' >"$TMP/stage-key.sh" || : >"$TMP/stage-key.sh"
is "stage_slow_tree stages every file of the service, each byte for byte" \
   "$( ( PLUGIN_ROOT=$STP HERE=$ROOT/scripts/dev-harness; . "$TMP/stage-key.sh"; stage_slow_tree "$TMP/staged-key" >/dev/null 2>&1; printf '%s ' "$?"; staged_whole "$TMP/staged-key" ) )" \
   "0 same same "
RSC="$ROOT/scripts/dev-harness/rewind-scenario.sh"
st "R16's slow tree is taken out of rewind-scenario.sh whole" 0 qa_extract "$RSC" '^SLOW_TREE="\$WORK/slow-tree"$' '^chmod \+x "\$SLOW_TREE/bin/omarchy-iptv"'
qa_extract "$RSC" '^SLOW_TREE="\$WORK/slow-tree"$' '^chmod \+x "\$SLOW_TREE/bin/omarchy-iptv"' >"$TMP/stage-rewind.sh" || : >"$TMP/stage-rewind.sh"
mkdir -p "$TMP/rewind-work"
is "and R16's slow tree stages every file of the service, each byte for byte" \
   "$( ( PLUGIN_ROOT=$STP HERE=$ROOT/scripts/dev-harness WORK=$TMP/rewind-work; staged=0; . "$TMP/stage-rewind.sh" >/dev/null 2>&1; printf '%s ' "$(( 1 - staged ))"; staged_whole "$TMP/rewind-work/slow-tree" ) )" \
   "0 same same "

# ======================================================== qa_tree_count (A2)

section "qa_tree_count / A2: 'no writes in the plugin dir' for a dir that is not there"

PDIR="$TMP/plugin"
old_writes() { find "$PDIR" -newer "$PDIR/manifest.json" 2>/dev/null | wc -l; }
is "the shipped find printed no hits for a MISSING plugin directory" "$(old_writes)" "0"
st "qa_tree_count refuses a missing directory" 1 qa_tree_count "$PDIR"
mkdir -p "$PDIR"
printf '{}\n' >"$PDIR/manifest.json"
printf 'x\n' >"$PDIR/Model.js"
ck "qa_tree_count counts what a find would actually examine" '(( $(qa_tree_count "$PDIR") >= 3 ))'

# ========================================================= qa_same_file (C1)

section "qa_same_file / C1: a failed cp leaves the previous run's tree in place"

printf 'new tree\n' >"$TMP/src.js"
printf 'PREVIOUS RUN\n' >"$TMP/dst.js"
st "qa_same_file sees a stale copy"          1 qa_same_file "$TMP/src.js" "$TMP/dst.js"
st "qa_same_file sees a missing copy"        1 qa_same_file "$TMP/src.js" "$TMP/never.js"
cp "$TMP/src.js" "$TMP/dst.js"
st "qa_same_file accepts a good copy"        0 qa_same_file "$TMP/src.js" "$TMP/dst.js"

# ================================================= qa_ref_commit (F-HARNESS-53)

section "qa_ref_commit / F-HARNESS-53: a baseline is named by its commit, not its tag object"

REFREPO="$TMP/refrepo"
mkdir -p "$REFREPO"
refgit() {
  git -C "$REFREPO" -c user.name=qa -c user.email=qa@example.invalid \
    -c commit.gpgsign=false -c tag.gpgsign=false "$@"
}
refgit init -q
printf 'one\n' >"$REFREPO/f"
refgit add f
refgit commit -q -m one
refgit tag -a v9.9.9 -m "an annotated tag"
refgit tag light
REF_COMMIT=$(refgit rev-parse --short HEAD)
REF_TAGOBJ=$(refgit rev-parse --short v9.9.9)
REF_TREE=$(refgit rev-parse 'HEAD^{tree}')

ck "the fixture's annotated tag is an object of its own" '[[ -n $REF_TAGOBJ && $REF_TAGOBJ != "$REF_COMMIT" ]]'
# The shipped form, verbatim from the seven scenarios.
old_ref_name() { git -C "$1" rev-parse --short "$2"; }
is "the shipped form named the tag object"      "$(old_ref_name "$REFREPO" v9.9.9)" "$REF_TAGOBJ"
is "qa_ref_commit names an annotated tag's commit"  "$(qa_ref_commit "$REFREPO" v9.9.9)" "$REF_COMMIT"
is "qa_ref_commit names a lightweight tag's commit" "$(qa_ref_commit "$REFREPO" light)"  "$REF_COMMIT"
is "qa_ref_commit names HEAD's commit"              "$(qa_ref_commit "$REFREPO" HEAD)"   "$REF_COMMIT"
st "qa_ref_commit accepts a ref that names a commit" 0 qa_ref_commit "$REFREPO" v9.9.9
st "qa_ref_commit refuses a ref that does not exist" 1 qa_ref_commit "$REFREPO" no-such-ref
is "and says so rather than printing nothing"       "$(qa_ref_commit "$REFREPO" no-such-ref)" "no-commit"
st "qa_ref_commit refuses a tree"                    1 qa_ref_commit "$REFREPO" "$REF_TREE"
is "and names no object for it"                     "$(qa_ref_commit "$REFREPO" "$REF_TREE")" "no-commit"
st "qa_ref_commit refuses a directory that is no repository" 1 qa_ref_commit "$TMP/never-a-repo" HEAD

# The join: every scenario line that names a baseline's object goes through
# the function. A grep over shape (rule 15), beside the calls above.
REF_BARE=$(grep -l -- 'rev-parse --short "\$BASELINE")' "$ROOT"/scripts/dev-harness/*-scenario.sh 2>/dev/null | wc -l | tr -d ' ')
is "no scenario names a baseline by a bare rev-parse" "$REF_BARE" "0"
REF_USERS=$(grep -l -- 'baseline tree \$BASELINE (\$(qa_ref_commit "\$ROOT" "\$BASELINE"))' "$ROOT"/scripts/dev-harness/*-scenario.sh 2>/dev/null | wc -l | tr -d ' ')
# Seven until 2026-11-15, when relay-scenario.sh (D-SINK-102) joined them.
is "the eight scenarios that name a baseline's object ask qa_ref_commit" "$REF_USERS" "8"

# ================================================== qa_extract (F-HARNESS-56)

section "qa_extract / F-HARNESS-56: text taken out of a script to be run is taken whole or not at all"

XS="$TMP/extract-src.sh"
XMARK="$TMP/extract-toplevel-ran"
# A scenario in miniature: two functions, then a top level with an effect.
cat >"$XS" <<XEOF
one()  { printf 'one\n'; }
two()  { printf 'two\n'; }
after() { :; }
: >"$XMARK"
XEOF
# The same file after an edit renamed the END anchor (after -> later).
XS_MOVED="$TMP/extract-moved.sh"
sed 's/^after() /later() /' "$XS" >"$XS_MOVED"

is "qa_extract prints the range, both ends included" \
   "$(qa_extract "$XS" '^one\(\)  \{' '^after\(\)')" "$(head -n 3 "$XS")"
st "and answers 0 for it" 0 qa_extract "$XS" '^one\(\)  \{' '^after\(\)'
is "it is sed's answer where the range closes" \
   "$(qa_extract "$XS" '^one\(\)  \{' '^after\(\)')" "$(sed -n '/^one()  {/,/^after()/p' "$XS")"

# The hazard, run rather than described: the shipped form over the moved
# file hands the top level to whoever sources it.
rm -f "$XMARK"
( sed -n '/^one()  {/,/^after()/p' "$XS_MOVED" >"$TMP/x-old.sh"; . "$TMP/x-old.sh" ) >/dev/null 2>&1
ck "the shipped sed form ran the file's top level when its end anchor had moved" '[[ -e $XMARK ]]'
rm -f "$XMARK"
( qa_extract "$XS_MOVED" '^one\(\)  \{' '^after\(\)' >"$TMP/x-new.sh"; . "$TMP/x-new.sh" ) >/dev/null 2>&1
ck "qa_extract hands over nothing to run" '[[ ! -e $XMARK ]]'
is "an unclosed range prints nothing" "$(qa_extract "$XS_MOVED" '^one\(\)  \{' '^after\(\)')" ""
st "and answers 1" 1 qa_extract "$XS_MOVED" '^one\(\)  \{' '^after\(\)'
st "a start that is not there answers 1"   1 qa_extract "$XS" '^none\(\)' '^after\(\)'
is "and prints nothing"                    "$(qa_extract "$XS" '^none\(\)' '^after\(\)')" ""
st "an end that only stands BEFORE the start does not close it" 1 qa_extract "$XS" '^two\(\)' '^one\(\)'
st "an end on the start's own line does not close it"           1 qa_extract "$XS" '^: >' '^: >'
st "a range longer than the bound answers 1" 1 qa_extract "$XS" '^one\(\)  \{' '^after\(\)' 2
is "and prints nothing, not its head"        "$(qa_extract "$XS" '^one\(\)  \{' '^after\(\)' 2)" ""
st "a range of exactly the bound is taken"   0 qa_extract "$XS" '^one\(\)  \{' '^after\(\)' 3
st "a file that is not there answers 1"      1 qa_extract "$TMP/never.sh" '^one' '^after'
# Several ranges, as `seed_scratch_*` are taken: all of them or none.
XM="$TMP/extract-multi.sh"
printf 'f_a() {\n  :\n}\nmiddle=1\nf_b() {\n  :\n}\ntail=1\n' >"$XM"
is "every closed range is printed, and nothing between them" \
   "$(qa_extract "$XM" '^f_[a-z]\(\) \{' '^\}')" "$(printf 'f_a() {\n  :\n}\nf_b() {\n  :\n}')"
printf 'f_a() {\n  :\n}\nmiddle=1\nf_b() {\n  :\ntail=1\n' >"$XM"
is "one unclosed range among them withholds them all" "$(qa_extract "$XM" '^f_[a-z]\(\) \{' '^\}')" ""
st "and answers 1" 1 qa_extract "$XM" '^f_[a-z]\(\) \{' '^\}'

# ====================================================== qa_wait_nonempty (C6)

section "qa_wait_nonempty / C6: the port file read after a flat sleep"

: >"$TMP/silent.port"
st "an empty port file is a timeout, not an empty port" 1 qa_wait_nonempty "$TMP/silent.port" 1
( sleep 0.3; printf '41234\n' >"$TMP/silent.port" ) &
st "and a port that arrives late is waited for"        0 qa_wait_nonempty "$TMP/silent.port" 5
wait
is "the port read after the wait is the real one" "$(cat "$TMP/silent.port")" "41234"

# ========================================================= qa_case_arm (D1)

section "qa_case_arm / D1: a capability gate satisfied by the header comment"

RUNSH="$TMP/run.sh"
cp "$ROOT/scripts/dev-harness/run.sh" "$RUNSH"
st "the real run.sh parses --detach"  0 qa_case_arm "$RUNSH" "--detach"
st "the real run.sh parses clean"     0 qa_case_arm "$RUNSH" "clean"
# Delete the parser arm, keep the header comment that documents it.
grep -v '^ *--detach) DETACH=1; KEEP_PLAYER=1 ;;$' "$RUNSH" >"$RUNSH.cut" && mv "$RUNSH.cut" "$RUNSH"
ck "the option is GONE from the parser" '! grep -qE "^[[:space:]]*--detach\) DETACH" "$RUNSH"'
ck "but the header comment still mentions it" 'grep -q -- "--detach" "$RUNSH"'
ck "the shipped gate (bare grep) still reported it present" 'grep -q -- "--detach" "$RUNSH"'
st "qa_case_arm reports it MISSING"   1 qa_case_arm "$RUNSH" "--detach"

# ================================================= qa_defines_function (D3)

section "qa_defines_function / D3: a gate satisfied by a comment"

CMT="$TMP/commented.js"
printf '// validateSourceUrl and xtreamUrls used to live here\n' >"$CMT"
ck "the shipped gate (bare name grep) passed on the comment alone" \
   'grep -qE "validateSourceUrl|xtreamUrls" "$CMT"'
st "qa_defines_function does not"     1 qa_defines_function "$CMT" "validateSourceUrl"
printf 'function validateSourceUrl(raw) { return raw }\n' >>"$CMT"
st "and it passes on a real definition" 0 qa_defines_function "$CMT" "validateSourceUrl"

# ========================================================== qa_env_line (C2)

section "qa_env_line / C2: an environment file that re-expands what it records"

hostile='/tmp/qa $(id -u) `id -u` "q" \back'
printf 'export NASTY="%s"\n' "$hostile" >"$TMP/old.env"
# shellcheck source=/dev/null
( NASTY=""; . "$TMP/old.env"; printf '%s\n' "$NASTY" ) >"$TMP/old.out"
ck "the shipped hand-quoted line did NOT round-trip the value" \
   '[[ "$(cat "$TMP/old.out")" != "$hostile" ]]'
ck "it executed the command substitution it carried" \
   'grep -q "$(id -u)" "$TMP/old.out"'
# F4: the same data reaching `bash -c` as text. The snippets bake $SCRATCH in
# at print time, so the defence this round is to refuse a path that is code.
printf 'echo INJECTED > %s/pwned\n' "$TMP" >"$TMP/payload"
evil="$TMP/s\$(sh $TMP/payload)dir"
rm -f "$TMP/pwned"
bash -c "ls $evil >/dev/null 2>&1" 2>/dev/null || true
ck "a scratch path carrying \$(...) IS executed by the shipped sh_step shape" \
   '[[ -f "$TMP/pwned" ]]'
st "qa_safe_path refuses it"                    1 qa_safe_path "$evil"
st "qa_safe_path refuses a quote"               1 qa_safe_path "/tmp/a\"b"
st "qa_safe_path refuses a backquote"           1 qa_safe_path '/tmp/a`b'
st "qa_safe_path refuses a semicolon"           1 qa_safe_path "/tmp/a;rm -rf ."
st "qa_safe_path refuses a relative path"       1 qa_safe_path "scratch"
st "qa_safe_path accepts an ordinary scratch dir" 0 qa_safe_path "/run/user/1000/omarchy-iptv-qa-player"

qa_env_line NASTY "$hostile" >"$TMP/new.env"
# shellcheck source=/dev/null
( NASTY=""; . "$TMP/new.env"; printf '%s\n' "$NASTY" ) >"$TMP/new.out"
is "qa_env_line round-trips it byte for byte" "$(cat "$TMP/new.out")" "$hostile"

# ============================== the assertion-count floor (B4, D-PLY-9 (b))

section "the floor / B4: a check that stops executing must turn the run red"

PS="$ROOT/scripts/dev-harness/player-scenario.sh"
FRAME="$TMP/frame.sh"
# The shipped counters, extracted verbatim - not a copy of them.
# F-HARNESS-56: taken whole (both anchors found, inside 20 lines) or not at
# all, because it is sourced below.
qa_extract "$PS" '^ok\(\)  \{ printf' '^ck\(\)  \{ checks=' 20 >"$FRAME"
is "the counting frame was taken whole" "$?" "0"
is "the counting frame was extracted from the real scenario" \
   "$(qa_count '^(is|ck)\(\)' "$FRAME")" "2"

# Drive the P11 assertion, in its real shape, under BOTH helpers.
# The counters are reported from an EXIT trap, because the whole point is that
# the statement AFTER the dead expansion may not run either.
: >"$TMP/p11.log"; rm -f "$TMP/p11.count"
(
  pass=0; fail=0; checks=0
  trap 'printf "%s %s %s\n" "$checks" "$pass" "$fail" >"$TMP/p11.count"' EXIT
  # shellcheck source=/dev/null
  . "$FRAME"
  old_lc() { grep -acE "$1" "$TMP/p11.log" 2>/dev/null || echo 0; }
  before=$(old_lc 'mpv unresponsive')
  printf 'omarchy-iptv: mpv unresponsive, restarting player\n' >>"$TMP/p11.log"
  is "P11 exactly ONE relaunch" "$(( $(old_lc 'mpv unresponsive') - before ))" "1"
) >/dev/null 2>&1
is "with the shipped helper the P11 assertion moved no counter at all" \
   "$(cat "$TMP/p11.count" 2>/dev/null)" "0 0 0"

: >"$TMP/p11.log"
ran_new=$(
  pass=0; fail=0; checks=0
  # shellcheck source=/dev/null
  . "$FRAME"
  SCRATCH=$TMP
  new_lc() { qa_count "$1" "$TMP/p11.log"; }
  before=$(new_lc 'mpv unresponsive')
  printf 'omarchy-iptv: mpv unresponsive, restarting player\n' >>"$TMP/p11.log"
  is "P11 exactly ONE relaunch" "$(( $(new_lc 'mpv unresponsive') - before ))" "1" >/dev/null
  printf '%s %s\n' "$checks" "$pass"
)
is "with qa_count it executes, and passes on one relaunch" "$ran_new" "1 1"
: >"$TMP/p11.log"
ran_two=$(
  pass=0; fail=0; checks=0
  # shellcheck source=/dev/null
  . "$FRAME"
  new_lc() { qa_count "$1" "$TMP/p11.log"; }
  before=$(new_lc 'mpv unresponsive')
  printf 'omarchy-iptv: mpv unresponsive, restarting player\n' >>"$TMP/p11.log"
  printf 'omarchy-iptv: mpv unresponsive, restarting player\n' >>"$TMP/p11.log"
  is "P11 exactly ONE relaunch" "$(( $(new_lc 'mpv unresponsive') - before ))" "1" >/dev/null
  printf '%s %s\n' "$checks" "$fail"
)
is "and FAILS on a second relaunch at the healthy player" "$ran_two" "1 1"

# The floor itself: the arithmetic at the end of the scenario, in isolation.
floor_verdict=$(
  pass=0; fail=0; checks=0
  # shellcheck source=/dev/null
  . "$FRAME"
  checks=81                     # one assertion silently skipped, as D-PLY-9 did
  ran=$checks
  is "the harness ran every check it has" "$ran" "82" >/dev/null
  printf '%s\n' "$fail"
)
is "the floor turns the run RED when one check does not execute" "$floor_verdict" "1"
floor_ok=$(
  pass=0; fail=0; checks=0
  # shellcheck source=/dev/null
  . "$FRAME"
  checks=82
  ran=$checks
  is "the harness ran every check it has" "$ran" "82" >/dev/null
  printf '%s\n' "$fail"
)
is "and stays green when they all do" "$floor_ok" "0"

# And keep the floor honest: it must equal the assertions the file has. One
# grep here means a forgotten bump turns check.sh red on THIS machine rather
# than the display lane's, weeks later.
declared=$(grep -oE '^EXPECTED_CHECKS=[0-9]+' "$PS" | head -1 | cut -d= -f2)
top=$(qa_count '^(is|ck) ' "$PS")            # includes the floor's own line
inloop=$(qa_count '^[[:space:]]+(is|ck) ' "$PS")   # P14's `for again in 1 2`
is "the player floor matches the assertions that scenario actually has" \
   "$declared" "$(( top - 1 + 2 * inloop ))"

# ================== qa_delta, and the P11 assertion CL10 repointed (D-PLY-9)

section "qa_delta / CL10: the one-relaunch property, on a counter both trees have"

# The counter comes back over IPC, so it has many more ways to answer
# non-numerically than a grep has. Every one of them used to be the D-PLY-9
# shape all over again.
is "qa_delta on two readings is the difference" "$(qa_delta 7 8)" "1"
is "qa_delta counts a second relaunch as 2" "$(qa_delta 7 9)" "2"
is "qa_delta is one line" "$(qa_delta 7 9 | wc -l)" "1"
is "a NOFIELD reading is NODELTA, not an arithmetic death" "$(qa_delta NOFIELD 9)" "NODELTA"
is "an empty reading is NODELTA too" "$(qa_delta "" 9)" "NODELTA"
is "and NODELTA is not a value" "$(qa_value NODELTA && echo yes || echo no)" "no"
st "qa_delta reports VACUOUS on a non-numeric side" 2 qa_delta NOFIELD 9
# The kill, again: the naked arithmetic stops bash from running the command
# the substitution belongs to, so neither counter moves. qa_delta cannot.
ran=$( { printf 'yes:%s\n' "$(( 9 - $(printf 'NOFIELD\n') ))"; } 2>/dev/null )
is "the naked arithmetic on a NOFIELD reading skips its command entirely" "${ran:-no}" "no"
ran=$( { printf 'yes:%s\n' "$(qa_delta "$(printf 'NOFIELD\n')" 9)"; } 2>/dev/null )
is "with qa_delta the command runs and carries the sentinel" "$ran" "yes:NODELTA"

# Now the assertion itself, taken VERBATIM out of the shipped scenario rather
# than retyped here, and driven against the counter readings each tree
# produces. Wave two measured the fixed tree live three times
# (docs/QA-RESULTS.md D4): status.player.seq delta 1, player.lock seq delta 1.
# A tree that leaves the delivered relaunch queued fires a second
# `player restart` at the player it has just respawned, so both read 2.
P11SEQ="$TMP/p11-seq.sh"
grep -E '^(before11=|beforelock11=|is "P11 exactly ONE relaunch|is "P11 and the player lock)' "$PS" >"$P11SEQ"
is "the P11 seq assertion was extracted from the real scenario, all four lines" \
   "$(qa_count '.' "$P11SEQ")" "4"
is "and it reads the counter, not the journal" \
   "$(qa_count 'log_count' "$P11SEQ")" "0"

# <series file> holds the successive readings one per line; the stub pops one
# per call, which is exactly how the scenario reads it (before, then after).
p11_run() {
  local seqs=$1 locks=$2
  (
    pass=0; fail=0; checks=0
    # shellcheck source=/dev/null
    . "$FRAME"
    printf '%s\n' "$seqs" >"$TMP/seq.cursor"
    printf '%s\n' "$locks" >"$TMP/lock.cursor"
    pop() { local f=$1 v; v=$(head -1 "$f"); sed -i 1d "$f"; printf '%s\n' "$v"; }
    player_seq() { pop "$TMP/seq.cursor"; }
    lock_seq()   { pop "$TMP/lock.cursor"; }
    # shellcheck source=/dev/null
    . "$P11SEQ" >/dev/null
    printf '%s %s %s\n' "$checks" "$pass" "$fail"
  )
}
is "at this tree the counter reads one relaunch and the check PASSES" \
   "$(p11_run "$(printf '4\n5')" "$(printf '4\n5')")" "2 2 0"
is "at the older tree it reads two and the SAME check FAILS" \
   "$(p11_run "$(printf '4\n6')" "$(printf '4\n6')")" "2 0 2"
is "a shell that answers NOFIELD fails the check instead of skipping it" \
   "$(p11_run "$(printf 'NOFIELD\nNOFIELD')" "$(printf 'NOFILE\nNOFILE')")" "2 0 2"

SS="$ROOT/scripts/dev-harness/sources-scenario.sh"
sdeclared=$(grep -oE '^EXPECTED_CHECKS=[0-9]+' "$SS" | head -1 | cut -d= -f2)
is "the sources floor matches the assertions that scenario actually has" \
   "$sdeclared" "$(( $(qa_count '^check ' "$SS") + $(qa_count '^checks=[$][(][(]checks' "$SS") - 1 ))"

# M2-03's scenario, the third suite, and the first with TWO floors: it runs
# either the preflight alone (no display, no quickshell) or the preflight plus
# the live half, and a single number could not cover both. Same rule as the
# other two: one grep here means a forgotten bump turns check.sh red on this
# machine rather than on the display lane's, weeks later.
CS="$ROOT/scripts/dev-harness/chno-scenario.sh"
# Non-vacuity first. Both `is` lines below compare two computed strings, and
# two EMPTY strings are equal - so a renamed variable or a moved file would
# "pass" both. Assert the declarations exist before comparing them.
is "the chno scenario declares exactly two floors" \
   "$(qa_count '^ *EXPECTED_CHECKS=[0-9]+$' "$CS")" "2"
cdeclared_tree=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$CS" | sed -n 1p | cut -d= -f2)
cdeclared_live=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$CS" | sed -n 2p | cut -d= -f2)
# The preflight is seam lines only; the live half adds every `check` line plus
# the privacy block's two hand-written bumps (the `checks=$((checks + 1))`
# inside seam() and the floor's own bump land outside this count). The two
# recount recipes are written in the scenario's own footer; these are them.
is "the chno check-tree floor matches the preflight it actually has" \
   "$cdeclared_tree" "$(qa_count '^ *seam ' "$CS")"
is "the chno live floor matches the assertions that scenario actually has" \
   "$cdeclared_live" "$(( $(qa_count '^ *(check|seam) ' "$CS") + 2 ))"
# F-HARNESS-122: and since its check-tree half joined the gate (2026-11-22),
# check.sh's floor for it is that half's floor plus its "ran every check"
# line, as each preflight's floor in check.sh is held below.
is "check.sh's chno preflight floor matches the scenario's own" \
   "$(grep -oE 'CHNO_PREFLIGHT_MIN:-[0-9]+' "$ROOT/scripts/check.sh" | cut -d- -f2)" "$(( cdeclared_tree + 1 ))"
# A floor is only worth having if the runner it guards can be seen going red.
# The scenario's verdict is the same arithmetic the player's is, so drive it
# here with the chno numbers rather than trusting that it reads the same.
chno_floor_verdict=$(
  pass=0; fail=0; checks=0
  # shellcheck source=/dev/null
  . "$FRAME"
  ran=$(( cdeclared_live - 1 ))          # one live check silently skipped
  is "the scenario ran every check it has" "$ran" "$cdeclared_live" >/dev/null
  printf '%s\n' "$fail"
)
is "one skipped chno check turns that run RED" "$chno_floor_verdict" "1"

# F-HARNESS-21 / F-HARNESS-22 (2026-10-15): the two chno scenarios play every
# row from run.sh's fixture server, ask whose the listener is before they
# count a play, and judge R12 with a needle rule 5 can be held to. Each of
# the three predicates is driven both ways here, and the eight mutations the
# repaired checks were seen red against must still apply.
section "F-HARNESS-21/22: qa_served_fixture, qa_listener_owned, QA_URL_PAST_HOST_ERE"
SF_TPL="$ROOT/scripts/dev-harness/fixtures/harness.m3u.in"
sf_out="$TMP/served.m3u"
st "qa_served_fixture writes the served fixture" 0 qa_served_fixture "$SF_TPL" "$sf_out" 8765
is "and no row is left dead (the 1.4 s race, F-HARNESS-21)" "$(qa_count '127\.0\.0\.1:9/dead/' "$sf_out")" "0"
is "every stream row is served, one distinct URL per row (20 rows, 20 URLs)" \
   "$(qa_count '^http://127\.0\.0\.1:8765/test\.ts' "$sf_out") $(grep -E '^http://127\.0\.0\.1:8765/' "$sf_out" | sort -u | wc -l | tr -d ' ')" "20 20"
is "the template it reads has the 19 dead rows and the live one it rewrites" \
   "$(qa_count '^http://127\.0\.0\.1:9/dead/' "$SF_TPL") $(qa_count '^__LIVE__$' "$SF_TPL")" "19 1"
printf '#EXTM3U\n#EXTINF:-1,X\nhttp://example.test/x.m3u8\n' >"$TMP/nodead.m3u"
st "a template with nothing dead is refused" 1 qa_served_fixture "$TMP/nodead.m3u" "$TMP/nodead-out.m3u" 8765
is "and writes nothing" "$([[ -e $TMP/nodead-out.m3u ]] && echo written || echo none)" "none"
st "a non-numeric port is refused" 1 qa_served_fixture "$SF_TPL" "$TMP/badport.m3u" "87x5"
# Seen red: the instrument mutation the live dead-fixture runs used, applied
# to a COPY of this library. The function then leaves the dead rows, and the
# assertion above would read 19, not 0.
CM="$ROOT/scripts/dev-harness/spikes/chno-mutations"
mkdir -p "$TMP/mutlib/scripts" && cp "$HERE/qa-lib.sh" "$TMP/mutlib/scripts/qa-lib.sh"
( cd "$TMP/mutlib" && git apply "$CM/dead-fixture.patch" ) >/dev/null 2>&1
is "seen red: under dead-fixture.patch the same call leaves the 19 dead rows" \
   "$( ( . "$TMP/mutlib/scripts/qa-lib.sh"; qa_served_fixture "$SF_TPL" "$TMP/mut.m3u" 8765; printf '%s %s' "$?" "$(qa_count '127\.0\.0\.1:9/dead/' "$TMP/mut.m3u")" ) )" "0 19"
# qa_listener_owned against a real listener on a free port, its pid read
# from the listener. Bounded waits; the server is killed by the pid ss names.
lo_dir="$TMP/lo-served"; mkdir -p "$lo_dir"
lo_port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')
python3 -m http.server "$lo_port" --bind 127.0.0.1 --directory "$lo_dir" >/dev/null 2>&1 &
lo_wrapper=$!
lo_up=0
for ((i = 0; i < 50; i++)); do qa_listener_owned "$lo_port" "$lo_dir"; [[ $? != 2 ]] && { lo_up=1; break; }; sleep 0.1; done
is "a test listener came up within 5 s" "$lo_up" "1"
st "qa_listener_owned: the listener whose argv names the needle is ours" 0 qa_listener_owned "$lo_port" "$lo_dir"
st "qa_listener_owned: the same listener is someone else's for another needle" 1 qa_listener_owned "$lo_port" "$TMP/some-other-harness/fixtures"
lo_pid=$(ss -ltnpH "sport = :$lo_port" 2>/dev/null | grep -oE 'pid=[0-9]+' | head -n 1 | cut -d= -f2)
# Through a pidfd once its command line still names this test's directory
# (F-HARNESS-114): the pid is the listener's, not necessarily our child.
[[ -n $lo_pid ]] && qa_signal_named TERM "$lo_dir" "$lo_pid"
kill "$lo_wrapper" 2>/dev/null; wait "$lo_wrapper" 2>/dev/null
for ((i = 0; i < 50; i++)); do qa_listener_owned "$lo_port" "$lo_dir"; [[ $? == 2 ]] && break; sleep 0.1; done
st "qa_listener_owned: nothing listening answers 2, not 'someone else'" 2 qa_listener_owned "$lo_port" "$lo_dir"
st "qa_listener_owned: a missing needle is unusable, 2" 2 qa_listener_owned "$lo_port" ""
# The R12 needle. The bare `://` the scenarios used (old form, verbatim)
# reads rule 5's own redaction as a leak; the new needle does not, and still
# sees every way a URL can carry more than scheme and host.
redacted='{"service":{"lastError":"Failed to open http://127.0.0.1."}}'
st "old form: the bare '://' needle calls the scheme://host redaction a URL" 1 qa_answer_lacks '://' "$redacted"
st "QA_URL_PAST_HOST_ERE: the redaction itself is not a leak" 0 qa_answer_lacks "$QA_URL_PAST_HOST_ERE" "$redacted"
st "QA_URL_PAST_HOST_ERE: a path is"        1 qa_answer_lacks "$QA_URL_PAST_HOST_ERE" '{"e":"Failed to open http://127.0.0.1:8765/test.ts"}'
st "QA_URL_PAST_HOST_ERE: a query is"       1 qa_answer_lacks "$QA_URL_PAST_HOST_ERE" '{"e":"https://h.test?token=x"}'
st "QA_URL_PAST_HOST_ERE: userinfo is"      1 qa_answer_lacks "$QA_URL_PAST_HOST_ERE" '{"e":"http://user:secret@h.test"}'
st "QA_URL_PAST_HOST_ERE: a fragment is"    1 qa_answer_lacks "$QA_URL_PAST_HOST_ERE" '{"e":"rtmp://h.test#k"}'
st "QA_URL_PAST_HOST_ERE: an empty answer is still not evidence" 2 qa_answer_lacks "$QA_URL_PAST_HOST_ERE" ""
is "all eight chno-mutation patches still apply to this tree (git apply --check)" \
   "$(for cm_p in order-ignored order-always-number flip-refetches unknown-plays bar-no-number bar-ignores-setting miss-plays-cursor dead-fixture; do git -C "$ROOT" apply --check "$CM/$cm_p.patch" >/dev/null 2>&1; printf '%s ' $?; done)" "0 0 0 0 0 0 0 0 "
is "and the folder holds exactly those eight" "$(ls "$CM"/*.patch 2>/dev/null | wc -l | tr -d ' ')" "8"
# qa_reap_players, driven against stand-in players: scripts NAMED mpv (so
# `pgrep -x mpv` sees them, as it sees the real one), one ignoring TERM the
# way the stranded players did, one honouring it, one bound to ANOTHER
# harness's socket. Every pid is recorded at start and killed by pid after.
rp_bin="$TMP/rp-bin"; mkdir -p "$rp_bin" "$TMP/rp-honour"
printf '#!/bin/bash\ntrap "" TERM\nwhile :; do sleep 0.1; done\n' >"$rp_bin/mpv"
printf '#!/bin/bash\nwhile :; do sleep 0.1; done\n' >"$TMP/rp-honour/mpv"
chmod +x "$rp_bin/mpv" "$TMP/rp-honour/mpv"
rp_scr="$TMP/rp-scratch"
"$rp_bin/mpv" "--input-ipc-server=$rp_scr/runtime/omarchy-iptv/mpv.sock" >/dev/null 2>&1 & rp_deaf=$!
"$TMP/rp-honour/mpv" "--input-ipc-server=$rp_scr/runtime/omarchy-iptv/mpv.sock" >/dev/null 2>&1 & rp_kind=$!
"$rp_bin/mpv" "--input-ipc-server=$TMP/rp-other/runtime/omarchy-iptv/mpv.sock" >/dev/null 2>&1 & rp_other=$!
sleep 0.3
# The old form, run.sh's reap_player: TERM, and done. It sent that TERM by a
# `pkill -f` pattern on this socket, which reached exactly these two; they are
# this shell's own children, so it goes to their recorded pids (no pattern
# signals anything here: D-SINK-102's conformance review, 2026-11-16).
kill -TERM "$rp_deaf" "$rp_kind" 2>/dev/null
sleep 0.5
is "old form: run.sh's TERM-only reap leaves a TERM-ignoring player running" \
   "$(kill -0 "$rp_deaf" 2>/dev/null && echo alive || echo gone)" "alive"
"$TMP/rp-honour/mpv" "--input-ipc-server=$rp_scr/runtime/omarchy-iptv/mpv.sock" >/dev/null 2>&1 & rp_kind=$!
sleep 0.3
rp_err=$(qa_reap_players "$rp_scr" 2>&1 >/dev/null); rp_rc=$?
is "qa_reap_players ends both of this harness's players, the deaf one by KILL" \
   "$rp_rc $(kill -0 "$rp_deaf" 2>/dev/null && echo alive || echo gone) $(kill -0 "$rp_kind" 2>/dev/null && echo alive || echo gone)" "0 gone gone"
is "and says it had to KILL, naming the pid" "$([[ $rp_err == *"sending KILL"* && $rp_err == *"$rp_deaf"* ]] && echo said || echo "silent: $rp_err")" "said"
is "and leaves another harness's player alone" "$(kill -0 "$rp_other" 2>/dev/null && echo alive || echo gone)" "alive"
st "a relative scratch directory is refused" 2 qa_reap_players "rp-scratch"
st "nothing to reap is 0, not an error" 0 qa_reap_players "$TMP/rp-nothing"
# F-HARNESS-30 (R26h, 2026-10-16): run.sh's OWN reap, DRIVEN. Its
# reap_player was the TERM-only `pkill -f` above, and every --serve
# scenario ends through `run.sh reap` (or run.sh's exit), so a player that
# ignored TERM outlived all of them. A deaf stand-in bound to a scratch
# directory, `run.sh reap` on that directory: gone, KILL named, another
# harness's player untouched. Seen red against 1c88877's run.sh (alive).
rp_scr2="$TMP/rp-scratch2"; mkdir -p "$rp_scr2"
"$rp_bin/mpv" "--input-ipc-server=$rp_scr2/runtime/omarchy-iptv/mpv.sock" >/dev/null 2>&1 & rp_deaf2=$!
sleep 0.3
rp_err2=$(OMARCHY_IPTV_HARNESS_DIR=$rp_scr2 "$ROOT/scripts/dev-harness/run.sh" reap 2>&1 >/dev/null)
# F-HARNESS-45: the KILL may now be the helper's ladder's (reap_player goes
# through `player stop` first, which finds this deaf stand-in by its socket
# token and ends it at the kill rung) or the sweep's; either names it.
is "run.sh reap ends a TERM-ignoring player of its own harness (KILL behind the TERM), and says so" \
   "$(kill -0 "$rp_deaf2" 2>/dev/null && echo alive || echo gone) $([[ $rp_err2 == *"sending KILL"* || $rp_err2 == *"at rung kill"* ]] && echo said || echo "silent: $rp_err2")" "gone said"
is "and leaves another harness's player alone" "$(kill -0 "$rp_other" 2>/dev/null && echo alive || echo gone)" "alive"
kill -KILL "$rp_deaf" "$rp_kind" "$rp_other" "$rp_deaf2" 2>/dev/null
wait "$rp_deaf" "$rp_kind" "$rp_other" "$rp_deaf2" 2>/dev/null
# F-HARNESS-45 (2026-10-25): run.sh's reap goes through the DESIGNED door
# first -- the helper's `player stop` over this harness's socket, the
# D-LIVE-17 ladder -- and only then sweeps by pid. DRIVEN: a stand-in NAMED
# mpv that LISTENS on the harness socket and records which door ended it,
# "quit" when asked over IPC and "term" when signalled. The old reap_player
# (qa_reap_players alone) ends it with TERM; the door ends it with a quit
# and signals nobody. Red on dev 96a1487 ("term gone", and nothing said).
rd_bin="$TMP/rd-bin"; mkdir -p "$rd_bin"
cat >"$rd_bin/mpv" <<'STANDIN'
#!/usr/bin/python3 -I
import json, os, signal, socket, sys
sock = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--input-ipc-server=")][0]
marker = os.environ["FH45_MARKER"]
def ended(how):
    with open(marker, "w") as fh:
        fh.write(how + "\n")
    os._exit(0)
signal.signal(signal.SIGTERM, lambda *_: ended("term"))
os.makedirs(os.path.dirname(sock), mode=0o700, exist_ok=True)
try:
    os.unlink(sock)
except FileNotFoundError:
    pass
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.bind(sock)
s.listen(4)
open(marker + ".ready", "w").close()
while True:
    c, _ = s.accept()
    f = c.makefile("rwb", buffering=0)
    for line in f:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        rid = int(d.get("request_id", 0))
        if (d.get("command") or [None])[0] == "quit":
            f.write(('{"error":"success","request_id":%d}\n' % rid).encode())
            ended("quit")
        f.write(('{"error":"property unavailable","request_id":%d}\n' % rid).encode())
    c.close()
STANDIN
chmod +x "$rd_bin/mpv"
rd_scr="$TMP/rd-scratch"; mkdir -p "$rd_scr/runtime/omarchy-iptv"; chmod 0700 "$rd_scr/runtime/omarchy-iptv"
rd_marker="$TMP/rd-marker"
FH45_MARKER=$rd_marker "$rd_bin/mpv" "--input-ipc-server=$rd_scr/runtime/omarchy-iptv/mpv.sock" >/dev/null 2>&1 & rd_pid=$!
for ((i = 0; i < 50; i++)); do [[ -e $rd_marker.ready ]] && break; sleep 0.1; done
is "the listening stand-in is up on this harness's socket" "$([[ -e $rd_marker.ready ]] && kill -0 "$rd_pid" 2>/dev/null && echo up || echo down)" "up"
rd_err=$(OMARCHY_IPTV_HARNESS_DIR=$rd_scr "$ROOT/scripts/dev-harness/run.sh" reap 2>&1 >/dev/null)
for ((i = 0; i < 50; i++)); do kill -0 "$rd_pid" 2>/dev/null || break; sleep 0.1; done
is "run.sh reap ends a listening player through the helper's own door, a quit over IPC, and signals nobody (F-HARNESS-45)" \
   "$(tr -d '\n' <"$rd_marker" 2>/dev/null) $(kill -0 "$rd_pid" 2>/dev/null && echo alive || echo gone)" "quit gone"
is "and names the pid and the rung that ended it" "$([[ $rd_err == *"ended pid $rd_pid at rung quit"* ]] && echo said || echo "silent: $rd_err")" "said"
kill -KILL "$rd_pid" 2>/dev/null; wait "$rd_pid" 2>/dev/null
# ...and the join that makes it reach every served scenario: run.sh's reap
# and its exit both call reap_player, reap_player is qa_reap_players, and
# each of the eight scenarios that start a player ends through `run.sh reap`
# or calls qa_reap_players itself (chno and chno-entry end their run.sh by
# pid, whose exit reaps, and then reap by pid themselves).
is "run.sh's reap and its exit both end the player through reap_player, which is qa_reap_players" \
   "$(qa_count '^ *(\(\( KEEP_PLAYER \)\) \|\| )?reap_player$' "$ROOT/scripts/dev-harness/run.sh") $(awk '/^reap_player\(\) \{/,/^\}/' "$ROOT/scripts/dev-harness/run.sh" | grep -c 'qa_reap_players') $(qa_count 'pkill -f "\$\(player_pattern\)"' "$ROOT/scripts/dev-harness/run.sh")" "2 1 0"
rp_served=""
for sc in player m3 rewind pip tls text chno chno-entry; do
  rp_served="$rp_served$sc:$(qa_count '"\$RUN" reap|qa_reap_players "\$SCRATCH"' "$ROOT/scripts/dev-harness/$sc-scenario.sh" | awk '{print ($1 > 0) ? "reaps" : "NO"}') "
done
is "every --serve scenario ends through run.sh reap or qa_reap_players" "$rp_served" "player:reaps m3:reaps rewind:reaps pip:reaps tls:reaps text:reaps chno:reaps chno-entry:reaps "

# M2-03 ruling CN23's runner, the fourth suite. Same two-floor shape as the
# chno one, and the same reason for asserting it here: scripts/check.sh runs
# its check-tree half on every commit, so a forgotten bump is caught on this
# machine rather than on the display lane's.
CE="$ROOT/scripts/dev-harness/chno-entry-scenario.sh"
is "the chno-entry scenario exists and declares exactly two floors" \
   "$(qa_count '^ *EXPECTED_CHECKS=[0-9]+$' "$CE")" "2"
edeclared_tree=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$CE" | sed -n 1p | cut -d= -f2)
edeclared_live=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$CE" | sed -n 2p | cut -d= -f2)
# The recipes are written in that file's footer; these are them. The +1 is the
# run.sh option probe, which bumps `checks` by hand; the live half adds the
# privacy block's two. `model_seam` is `seam` over every file of the model
# (D-REL-5) and counts with it.
is "the chno-entry check-tree floor matches the preflight it actually has" \
   "$edeclared_tree" "$(( $(qa_count '^ *(model_)?seam ' "$CE") + 1 ))"
is "the chno-entry live floor matches the assertions that scenario actually has" \
   "$edeclared_live" "$(( $(qa_count '^ *(check|(model_)?seam) ' "$CE") + 3 ))"
# And check.sh's own floor for the preflight must match what the preflight
# prints: 20 assertions plus its "ran every check" line. A floor above what
# the runner can produce would make the gate permanently red; one below it
# would let a section stop executing.
is "check.sh's preflight floor matches the scenario's own" \
   "$(grep -oE 'CHNO_ENTRY_MIN:-[0-9]+' "$ROOT/scripts/check.sh" | cut -d- -f2)" "$(( edeclared_tree + 1 ))"

# M2-05's runner, the fifth suite. Same two-floor shape and the same reason.
PS5="$ROOT/scripts/dev-harness/pip-scenario.sh"
is "the pip scenario exists and declares exactly two floors" \
   "$(qa_count '^ *EXPECTED_CHECKS=[0-9]+$' "$PS5")" "2"
pdeclared_tree=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$PS5" | sed -n 1p | cut -d= -f2)
pdeclared_live=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$PS5" | sed -n 2p | cut -d= -f2)
# The +1 is the stub's executable probe, which bumps `checks` by hand; the
# live half adds the privacy block's two. `absent` counts with `seam`: it is
# the same kind of tree assertion, written so that an absence test proves the
# file is there first (a `seam ... 0` would pass against a deleted file).
is "the pip check-tree floor matches the preflight it actually has" \
   "$pdeclared_tree" "$(( $(qa_count '^ *(model_)?(seam|absent) ' "$PS5") + 1 ))"
is "the pip live floor matches the assertions that scenario actually has" \
   "$pdeclared_live" "$(( $(qa_count '^ *(check|(model_)?(seam|absent)) ' "$PS5") + 3 ))"
# And no absence is ever asserted with a `want` of 0, which `seam` treats as
# "at least none" and can therefore never fail. This is the fifth check-that-
# cannot-fail this project has had to remove; it is worth one line to stop
# the sixth.
is "no seam in the pip scenario asserts a count of zero" \
   "$(qa_count '^ *(model_)?seam .* 0$' "$PS5")" "0"
is "check.sh's pip preflight floor matches the scenario's own" \
   "$(grep -oE 'PIP_PREFLIGHT_MIN:-[0-9]+' "$ROOT/scripts/check.sh" | cut -d- -f2)" "$(( pdeclared_tree + 1 ))"
# And the one thing that makes the pip scenario safe to run at all: it drives
# a STUB compositor, put in front of PATH by run.sh. A scenario that lost
# that line would float, shrink and pin windows in the session of whoever ran
# it, and it would still pass.
is "the pip scenario never reaches the real compositor" \
   "$(qa_count 'ln -sfn "\$HERE/stub-hyprctl.py" "\$SCRATCH/bin/hyprctl"' "$PS5")" "2"
is "and run.sh is what puts it in front of PATH" \
   "$(qa_count 'export PATH="\$SCRATCH/bin:\$PATH"' "$ROOT/scripts/dev-harness/run.sh")" "1"

# D-PIP-6. check.sh runs the preflight and only the preflight, which is
# right: the live half starts a quickshell and a real player, and no gate may
# do that. What is NOT right is a live half that answers 63 PASS 11 FAIL in a
# file nobody runs, which is what it did. It cannot be run from here, so what
# is asserted from here is the shape that makes its silence honest.
is "the pip scenario refuses to start a live half it cannot run" \
   "$(qa_count '^requires_live\(\) \{' "$PS5")" "1"
is "and the live half is gated on that answer rather than merely offered it" \
   "$(qa_count '^ *if ! requires_live; then' "$PS5")" "1"
is "a skip says so with a status of its own, never 0" \
   "$(qa_count '^LIVE_SKIP=77$' "$PS5")" "1"
is "and a red preflight is still a failure, skip or no skip" \
   "$(qa_count 'fail == 0 \)\) \|\| exit 1' "$PS5")" "1"
# The cause D-PIP-6 turned out to be: the live half played a channel whose
# URL is a dead local port, mpv exits under --idle=once, and every check
# after P3 asserted about a player that was gone. The fixture's one channel
# with a real stream behind it is what it plays now, served by run.sh the way
# player-scenario.sh has always done it.
is "the live half plays the channel that has a real stream behind it" \
   "$(qa_count 'ipc play "t:harness.live"' "$PS5")" "1"
is "and asks run.sh to serve one, detached so a restart can be tested" \
   "$(qa_count '"\$RUN" --detach --serve' "$PS5")" "1"
is "no scenario here plays a dead URL and then asserts about the player" \
   "$(qa_count 'ipc play "t:(bbc|itv|sky|dw|arte|zdf|kids|expired)' "$PS5")" "0"

# ================================ qa_stop_pid (F-HARNESS-32)

section "qa_stop_pid / F-HARNESS-32: one recorded pid, TERM then KILL after a bound"

# The qa_reap_players ladder over a single pid, for the processes that were
# still ended with TERM alone: run.sh's foreground shell and fixture server
# (its exit cleanup and `reap`, which also carried `pkill -f` patterns), its
# detached shell (an inline copy of the ladder), and the text, tls and
# sources scenarios' servers. Driven against a stand-in that ignores TERM,
# one that honours it, a zombie child, a process that is NOT our child, and
# the old form.
sp_deaf_sh="$TMP/sp-deaf.sh"
printf '#!/bin/bash\ntrap "" TERM\n: >"$1"\nwhile :; do sleep 0.1; done\n' >"$sp_deaf_sh"
chmod +x "$sp_deaf_sh"
"$sp_deaf_sh" "$TMP/sp-deaf.ready" >/dev/null 2>&1 & sp_deaf=$!
qa_wait_nonempty "$TMP/sp-deaf.ready" 50 >/dev/null 2>&1 || sleep 0.5
# The old form, verbatim from a9d20f9's run.sh cleanup: `kill "$pid"`, done.
kill "$sp_deaf" 2>/dev/null
sleep 0.5
is "old form: TERM alone leaves a TERM-ignoring child running" \
   "$(kill -0 "$sp_deaf" 2>/dev/null && echo alive || echo gone)" "alive"
sp_err=$(qa_stop_pid "$sp_deaf" 1 "stand-in" 2>&1 >/dev/null); sp_rc=$?
is "qa_stop_pid ends it within the grace, by KILL, and reports 0" \
   "$sp_rc $(kill -0 "$sp_deaf" 2>/dev/null && echo alive || echo gone)" "0 gone"
is "and names the KILL and the pid on stderr" \
   "$([[ $sp_err == *"sending KILL"* && $sp_err == *"$sp_deaf"* && $sp_err == *"stand-in"* ]] && echo said || echo "silent: $sp_err")" "said"
ck "and the zombie is collected (a child that exited is not left for the parent to find)" \
   '! kill -0 "$sp_deaf" 2>/dev/null'
bash -c 'while :; do sleep 0.1; done' >/dev/null 2>&1 & sp_kind=$!
sleep 0.2
sp_err=$(qa_stop_pid "$sp_kind" 5 2>&1 >/dev/null); sp_rc=$?
is "a child that honours TERM is gone with no KILL and nothing on stderr" \
   "$sp_rc $(kill -0 "$sp_kind" 2>/dev/null && echo alive || echo gone) [$sp_err]" "0 gone []"
# A zombie: a process that has exited and whose parent has not waited for
# it. `kill -0` on it succeeds, so a ladder polling `kill -0` alone would
# see it alive forever and report that it survived SIGKILL. bash collects
# its own background children as they exit, so the zombie is made under a
# python parent that never waits (and sleeps until it is ended by pid).
python3 -c 'import subprocess, sys, time
p = subprocess.Popen(["true"]); time.sleep(0.3); print(p.pid, flush=True); time.sleep(60)' >"$TMP/sp-zombie.pid" 2>/dev/null & sp_zparent=$!
qa_wait_nonempty "$TMP/sp-zombie.pid" 5 || true
sp_zombie=$(tr -d ' \n' <"$TMP/sp-zombie.pid")
is "control: the exited child is a zombie, and kill -0 still answers yes" \
   "$(awk '{print $3}' "/proc/$sp_zombie/stat" 2>/dev/null) $(kill -0 "$sp_zombie" 2>/dev/null && echo yes || echo no)" "Z yes"
sp_err=$(qa_stop_pid "$sp_zombie" 1 2>&1 >/dev/null); sp_rc=$?
is "a zombie counts as gone within one poll, and nothing is sent or said" \
   "$sp_rc [$sp_err]" "0 []"
kill -KILL "$sp_zparent" 2>/dev/null; wait "$sp_zparent" 2>/dev/null
# Not our child: the detached shell `run.sh reap` ends was started by an
# earlier invocation. A grandchild whose parent has gone is the same shape.
sp_orphan=$( (bash -c 'while :; do sleep 0.1; done' "$TMP/sp-orphan" >/dev/null 2>&1 & echo $!) )
sleep 0.2
is "control: the orphan is alive and is not our child" \
   "$(kill -0 "$sp_orphan" 2>/dev/null && echo alive || echo gone) $(ps -o ppid= -p "$sp_orphan" | tr -d ' ' | awk -v me=$$ '{print ($1 == me) ? "child" : "notchild"}')" "alive notchild"
sp_err=$(qa_stop_pid "$sp_orphan" 5 2>&1 >/dev/null); sp_rc=$?
is "a process that is not our child is ended all the same, without a wait" \
   "$sp_rc $(kill -0 "$sp_orphan" 2>/dev/null && echo alive || echo gone)" "0 gone"
st "an empty pid is nothing to do, status 0" 0 qa_stop_pid ""
st "a pid that is not a number is refused with 2" 2 qa_stop_pid "12ab"
st "a pid that is already gone is 0" 0 qa_stop_pid "$sp_kind"

# qa_signal_named / qa_stop_named (D-SINK-102's conformance review):
# a pid the harness found by ancestry (a process's children) is signalled
# only through a pidfd, and only while its command line carries an item that
# begins with the run's needle. Stand-ins of this suite's own, each started
# with its marker as an argument item; a needle cannot match across items.
sn_mark="$TMP/sn-mark"
python3 -c 'import time; time.sleep(30)' "$sn_mark/one" two >/dev/null 2>&1 & sn_one=$!
python3 -c 'import time; time.sleep(30)' "$TMP/sn-other" >/dev/null 2>&1 & sn_other=$!
python3 -c 'import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(30)' "$sn_mark/deaf" >/dev/null 2>&1 & sn_deaf=$!
for ((i = 0; i < 50; i++)); do
  [[ $(tr '\0' ' ' <"/proc/$sn_one/cmdline" 2>/dev/null) == *sn-mark* && $(tr '\0' ' ' <"/proc/$sn_deaf/cmdline" 2>/dev/null) == *sn-mark* \
     && $(tr '\0' ' ' <"/proc/$sn_other/cmdline" 2>/dev/null) == *sn-other* ]] && break
  sleep 0.05
done
qa_signal_named TERM "$sn_mark/one two" "$sn_one"; sn_rc=$?
is "qa_signal_named: a needle that only matches across two command-line items is not a match, and nothing is sent" \
   "$sn_rc $(kill -0 "$sn_one" 2>/dev/null && echo alive || echo gone)" "1 alive"
qa_signal_named TERM "$sn_mark/" "$sn_other"; sn_rc=$?
is "qa_signal_named: a process whose command line does not name the run is left alone (1)" \
   "$sn_rc $(kill -0 "$sn_other" 2>/dev/null && echo alive || echo gone)" "1 alive"
qa_signal_named TERM "$sn_mark/" "$sn_one"; sn_rc=$?
wait "$sn_one" 2>/dev/null
is "qa_signal_named: one whose command line names it is signalled through its pidfd (0)" \
   "$sn_rc $(kill -0 "$sn_one" 2>/dev/null && echo alive || echo gone)" "0 gone"
st "qa_signal_named: a pid that is gone is 2" 2 qa_signal_named TERM "$sn_mark/" "$sn_one"
is "qa_signal_named refuses a signal it does not name, an empty needle and a pid that is not a number (2 2 2)" \
   "$(qa_signal_named HUP "$sn_mark/" "$sn_other"; echo -n "$? "; qa_signal_named TERM "" "$sn_other"; echo -n "$? "; qa_signal_named TERM "$sn_mark/" 12ab; echo -n "$?")" "2 2 2"
sn_err=$(qa_stop_named "$sn_deaf" "$sn_mark/" 1 "stand-in" 2>&1 >/dev/null); sn_rc=$?
is "qa_stop_named ends a TERM-ignoring process that names the run by KILL, through its pidfd, and reports 0" \
   "$sn_rc $(kill -0 "$sn_deaf" 2>/dev/null && echo alive || echo gone) $([[ $sn_err == *"sending KILL"* ]] && echo said || echo silent)" "0 gone said"
sn_err=$(qa_stop_named "$sn_other" "$sn_mark/" 1 "stand-in" 2>&1 >/dev/null); sn_rc=$?
is "qa_stop_named leaves one that does not name the run alone, says so, and reports 3" \
   "$sn_rc $(kill -0 "$sn_other" 2>/dev/null && echo alive || echo gone) $([[ $sn_err == *"left alone"* ]] && echo said || echo silent)" "3 alive said"
kill -KILL "$sn_other" 2>/dev/null; wait "$sn_other" 2>/dev/null

section "qa_signal_child / F-HARNESS-152: a pid from \$! is signalled only while it is this shell's child"
# A pid recorded from $! is free for reuse once bash reaps the child, so a
# bare kill of it can reach another process. qa_signal_child signals through
# a pidfd and only a process whose parent is the calling shell. A process
# that is NOT this shell's child stands in for the one that took the number:
# started by a subshell that has exited, so it was reparented away.
sc_mark="$TMP/sc-mark"
python3 -c 'import time; time.sleep(30)' "$sc_mark/own" >/dev/null 2>&1 & sc_own=$!
python3 -c 'import time; time.sleep(30)' "$sc_mark/two" >/dev/null 2>&1 & sc_two=$!
sc_orphan=$(python3 -c 'import time; time.sleep(30)' "$sc_mark/orphan" >/dev/null 2>&1 & echo $!)
true & sc_done=$!; wait "$sc_done" 2>/dev/null
for ((i = 0; i < 50; i++)); do
  [[ $(tr '\0' ' ' <"/proc/$sc_own/cmdline" 2>/dev/null) == *sc-mark/own* \
     && $(tr '\0' ' ' <"/proc/$sc_two/cmdline" 2>/dev/null) == *sc-mark/two* \
     && $(tr '\0' ' ' <"/proc/$sc_orphan/cmdline" 2>/dev/null) == *sc-mark/orphan* ]] && break
  sleep 0.05
done
qa_signal_child TERM "$sc_orphan"; sc_rc=$?
is "qa_signal_child: a process that is not this shell's child (the pid's next holder) is left alone (1)" \
   "$sc_rc $(kill -0 "$sc_orphan" 2>/dev/null && echo alive || echo gone)" "1 alive"
sc_sub=$(qa_signal_child TERM "$sc_own"; echo "$?")
is "qa_signal_child: called in a \$( ), whose shell is not the parent, it sends nothing (1)" \
   "$sc_sub $(kill -0 "$sc_own" 2>/dev/null && echo alive || echo gone)" "1 alive"
qa_signal_child STOP "$sc_two"; sc_rc=$?
sc_state=$(st_=$(cat "/proc/$sc_two/stat" 2>/dev/null); st_=${st_##*) }; echo "${st_%% *}")
qa_signal_child CONT "$sc_two"
is "qa_signal_child: STOP reaches this shell's own child (0, state T)" "$sc_rc $sc_state" "0 T"
qa_signal_child TERM "$sc_own"; sc_rc=$?
wait "$sc_own" 2>/dev/null
is "qa_signal_child: this shell's own live child is signalled through its pidfd (0)" \
   "$sc_rc $(kill -0 "$sc_own" 2>/dev/null && echo alive || echo gone)" "0 gone"
st "qa_signal_child: a child already reaped (its pid now free) is 2, nothing sent" 2 qa_signal_child TERM "$sc_done"
qa_signal_child TERM "$sc_two" "$sc_orphan"; sc_rc=$?
wait "$sc_two" 2>/dev/null
is "qa_signal_child: several pids are each judged, the child signalled and the stranger left alone (1)" \
   "$sc_rc $(kill -0 "$sc_two" 2>/dev/null && echo alive || echo gone) $(kill -0 "$sc_orphan" 2>/dev/null && echo alive || echo gone)" "1 gone alive"
is "qa_signal_child refuses a signal it does not name, no pid and a pid that is not a number (2 2 2)" \
   "$(qa_signal_child HUP "$sc_orphan"; echo -n "$? "; qa_signal_child TERM; echo -n "$? "; qa_signal_child TERM 12ab; echo -n "$?")" "2 2 2"
qa_signal_named KILL "$sc_mark/orphan" "$sc_orphan"
for ((i = 0; i < 50; i++)); do kill -0 "$sc_orphan" 2>/dev/null || break; sleep 0.05; done
# Every bare kill of a pid in scripts/ is either gone to qa_signal_child (or
# qa_signal_named) or carries its reason: `F-HARNESS-152` on its line or in
# the comment lines directly above it. This suite's own stand-ins are left
# out: each is killed by the test that just started it, several on purpose
# as zombies or strangers.
sc_bare=$(cd "$ROOT" && for f in $(git ls-files 'scripts/*.sh' | grep -v '^scripts/qa-lib-test\.sh$'); do
  awk -v f="$f" '/^[[:space:]]*#/ { above = above $0; next }
    { line = $0; gsub(/kill -0 /, "", line) }
    line ~ /(^|[^[:alnum:]_-])kill +(-[A-Z0-9]+ +)?"?\$/ && above !~ /F-HARNESS-152/ && $0 !~ /F-HARNESS-152/ { print f ":" FNR }
    { above = "" }' "$f"; done)
is "no bare kill of a recorded pid is left in scripts/ without its reason (F-HARNESS-152)" "${sc_bare:-none}" "none"
# F-HARNESS-151 (1): a needle names this run -- a path or a variable of the
# run -- never a program's name alone (`timeout`, `sleep`), which any other
# process of this account may carry. Every call in scripts/ outside this
# library and its suite: the needle (the word after the signal, or after the
# pid) holds a `$` or a `/` (or a printf `%q` that prints one).
sc_needle=$(cd "$ROOT" && for f in $(git ls-files 'scripts/*.sh' | grep -v -E '^scripts/qa-lib(-test)?\.sh$'); do
  awk -v f="$f" '/^[[:space:]]*#/ { next }
    { s = $0; gsub(/"\$\([^)]*\)"/, "\"$X\"", s)
      if (match(s, /qa_(signal|stop)_named +[^ ]+ +[^ ;]+/)) { split(substr(s, RSTART, RLENGTH), w, / +/)
        if (w[3] !~ /[$\/%]/) print f ":" FNR } }' "$f"; done)
is "no qa_signal_named or qa_stop_named needle in scripts/ is a program's bare name (F-HARNESS-151 (1))" "${sc_needle:-none}" "none"
# run.sh, DRIVEN: a deaf stand-in whose command line carries this scratch
# directory's fixture-server pattern, recorded in server.pid the way
# start_server records the real one; `run.sh reap` on that directory ends it
# by that pid, says it had to KILL, and a pid file naming a process that is
# NOT the server (a recycled pid) is left alone. The player half of reap is
# driven above (F-HARNESS-30).
sp_scr="$TMP/sp-scratch"; mkdir -p "$sp_scr/fixtures"
sp_pat="http.server 8765 --bind 127.0.0.1 --directory $sp_scr/fixtures"
"$sp_deaf_sh" "$TMP/sp-srv.ready" "$sp_pat" >/dev/null 2>&1 & sp_srv=$!
qa_wait_nonempty "$TMP/sp-srv.ready" 50 >/dev/null 2>&1 || sleep 0.5
printf '%s\n' "$sp_srv" >"$sp_scr/server.pid"
sp_err=$(OMARCHY_IPTV_HARNESS_DIR=$sp_scr "$ROOT/scripts/dev-harness/run.sh" reap 2>&1 >/dev/null)
is "run.sh reap ends the recorded fixture server (KILL behind the TERM), says so, and drops the pid file" \
   "$(kill -0 "$sp_srv" 2>/dev/null && echo alive || echo gone) $([[ $sp_err == *"sending KILL"* && $sp_err == *"fixture server"* ]] && echo said || echo "silent: $sp_err") $([[ -e $sp_scr/server.pid ]] && echo pidfile || echo nopidfile)" "gone said nopidfile"
bash -c 'while :; do sleep 0.1; done' >/dev/null 2>&1 & sp_other=$!
sleep 0.2
printf '%s\n' "$sp_other" >"$sp_scr/server.pid"
OMARCHY_IPTV_HARNESS_DIR=$sp_scr "$ROOT/scripts/dev-harness/run.sh" reap >/dev/null 2>&1
is "a server.pid naming a process that is not the server (a recycled pid) signals nothing" \
   "$(kill -0 "$sp_other" 2>/dev/null && echo alive || echo gone)" "alive"
# Belt and braces for a RED run: every stand-in this section started is
# ended by its recorded pid here, whatever the checks above found. The
# first red run against a9d20f9's run.sh left the deaf server stand-in
# behind (reap did not end it, and nothing else did) for twenty minutes.
kill -KILL "$sp_deaf" "$sp_kind" "$sp_srv" "$sp_other" 2>/dev/null
wait "$sp_deaf" "$sp_kind" "$sp_srv" "$sp_other" 2>/dev/null
# The orphan is not our child, and qa_stop_pid above has normally ended it,
# so its pid may be anyone's by now: signalled through a pidfd once its
# command line still carries its own marker (F-HARNESS-114).
qa_signal_named KILL "$TMP/sp-orphan" "$sp_orphan"
# The shapes, as bookkeeping (rule 14: the driven checks above are the
# proof): no `pkill -f` is left in run.sh, and every scenario server kill
# goes through the ladder behind its ownership guard.
is "run.sh ends nothing by a pkill pattern any more (code lines; its comments may say the word)" \
   "$(qa_count '^ *pkill -f' "$ROOT/scripts/dev-harness/run.sh")" "0"
# F-HARNESS-114, 2026-11-16 (the relay merge's review): the sweep that
# cleared run.sh missed two in qa-sources-scenarios.sh, so the same shape is
# now held over every shell script the repository keeps under scripts/.
pk_files=()
while IFS= read -r -d '' f; do pk_files+=("$f"); done \
  < <(find "$ROOT/scripts" -type f -name '*.sh' -print0)
is "no shell script under scripts/ ends anything by a pkill call (code lines)" \
   "$( (( ${#pk_files[@]} )) && grep -aE -- '^[[:space:]]*pkill([[:space:]]|$)' "${pk_files[@]}" | wc -l | tr -d ' ')" "0"
# [2026-11-16, D-SINK-102's conformance review: the quickshell
# under the timeout wrapper, which run.sh did not record itself, goes
# through qa_stop_named, the same ladder with each signal checked on a
# pidfd against its command line; the recorded wrapper still goes through
# qa_stop_pid. F-HARNESS-114, the same day: the detached shell, recorded by
# an EARLIER invocation, goes through qa_stop_named against its root.]
is "run.sh's cleanup, detached-shell stop and server stop all go through qa_stop_pid (or, for a shell this invocation did not start, qa_stop_named)" \
   "$(awk '/^cleanup\(\) \{/,/^\}/' "$ROOT/scripts/dev-harness/run.sh" | grep -c '^[^#]*qa_stop_\(pid\|named\) "') $(awk '/^stop_detached_shell\(\) \{/,/^\}/' "$ROOT/scripts/dev-harness/run.sh" | grep -c '^[^#]*qa_stop_named "') $(awk '/^stop_recorded_server\(\) \{/,/^\}/' "$ROOT/scripts/dev-harness/run.sh" | grep -c '^[^#]*qa_stop_pid "')" "2 1 1"
sp_scen=""
for sc in text tls sources; do
  sp_scen="$sp_scen$sc:$(qa_count 'kill "\$(SERVER_PID|OWN_CHILD|SILENT_PID)"' "$ROOT/scripts/dev-harness/$sc-scenario.sh"):$(qa_count 'qa_stop_pid "\$(SERVER_PID|OWN_CHILD|SILENT_PID)"' "$ROOT/scripts/dev-harness/$sc-scenario.sh") "
done
is "the text, tls and sources scenarios end their servers with the ladder, never a bare kill (TERM-alone sites : ladder sites)" \
   "$sp_scen" "text:0:3 tls:0:4 sources:0:1 "

section "qa_openms: the open-budget number, and the payload that could not fail"

# The condition that used to make this check pass silently, driven for real.
# Before 2026-09-25 openMs resolved the literal objectName "resultList",
# DISCARDED the result, and emitted a payload with no field naming what it had
# forced. With a second channel view on screen it would have laid out nothing
# and reported a fast number for an empty grid. So the old payload -- byte for
# byte what the instrument used to print -- must be VACUOUS here, never a pass.
OLD_PAYLOAD='{"ms":[91,88,90],"rows":1462,"logoColumn":true,"showLogos":true}'
NEW_PAYLOAD='{"ms":[91,88,90],"rows":1462,"logoColumn":true,"showLogos":true,"view":"resultList","realised":13}'
WRONG_VIEW='{"ms":[12,11,12],"rows":1462,"view":"channelWall","realised":0}'
NOTHING_FORCED='{"ms":[12,11],"rows":1462,"view":"","realised":-1}'

qa_openms "resultList" "$OLD_PAYLOAD" >/dev/null 2>&1
is "the pre-2026-09-25 payload is VACUOUS, not a number" "$?" "2"

qa_openms "resultList" "$NEW_PAYLOAD" >/dev/null 2>&1
is "a payload that names the view it forced is a pass" "$?" "0"
is "and it yields the timings and the realised delegate count" \
   "$(qa_openms 'resultList' "$NEW_PAYLOAD")" "91,88,90 13"

qa_openms "resultList" "$WRONG_VIEW" >/dev/null 2>&1
is "a real number for the WRONG screen is a failure, not a pass" "$?" "1"

qa_openms "resultList" "$NOTHING_FORCED" >/dev/null 2>&1
is "forcing nothing is vacuous even though the ms array is populated" "$?" "2"

qa_openms "resultList" 'not json' >/dev/null 2>&1
is "unreadable output is vacuous" "$?" "2"

# And the instrument itself: the two properties the predicate rests on.
SH="$ROOT/scripts/dev-harness/shell.qml"
is "layoutView returns WHICH view it forced, not a bool" \
   "$(qa_count 'return names\[i\]' "$SH")" "1"
is "and openMs USES that return rather than discarding it" \
   "$(qa_count 'forced = harness.layoutView' "$SH")" "1"
is "the old single-literal lookup is gone" \
   "$(qa_count 'findById\(g, "resultList", 0\)' "$SH")" "0"
is "the payload carries the view it measured" \
   "$(qa_count 'view: forced' "$SH")" "1"

section "qa_transcript_start / F-M3-1 (b): the evidence a run leaves behind"

# F-M3-1: a live run of m3-scenario.sh answered "17 passed, 14 failed" and
# WHICH FOURTEEN IS UNKNOWN, because the run was backgrounded and its output
# piped through `tail -n 3`. No check was missing. The evidence was discarded
# by the person running it. So the predicate under test here is not a
# comparison -- it is "the run wrote its evidence down, somewhere private, and
# said where".
#
# Each case below RUNS a throwaway scenario, because the function's whole
# effect is on a real file descriptor: a test that only read qa-lib.sh would
# be rule 14's shape exactly.

TDIR="$TMP/tr"
# scen <name> <dir> <body...> : a one-off scenario that calls the real
# function and then does what the body says. Its own stdout is discarded;
# every assertion below reads the TRANSCRIPT or the file system.
scen() {
  local name=$1 dir=$2
  shift 2
  {
    printf '#!/bin/bash\nset -uo pipefail\n. %q\n' "$HERE/qa-lib.sh"
    printf 'qa_transcript_start %q %q || exit 2\n' "$name" "$dir"
    printf '%s\n' "$@"
  } >"$TMP/scen.sh"
  bash "$TMP/scen.sh"
}

# ---- 1. it redirects for real, and the transcript holds what the run printed
rm -rf "$TDIR"
scen run1 "$TDIR" 'echo "PASS first"' 'echo "FAIL second" >&2' \
  'printf "%s\n" "$QA_TRANSCRIPT" >"'"$TMP"'/path1"' >/dev/null 2>&1
T1=$(cat "$TMP/path1" 2>/dev/null)
ck "the run named its own transcript" '[[ -n $T1 && -f $T1 ]]'
# F-HARNESS-8 is the same race one layer along, and it reddened the GATE on
# 2026-10-07: `tee` is a separate process, so a transcript grepped straight
# back after the run can be short. The scenario's own sweep was given
# qa_transcript_sync for exactly this; these three assertions never were, and
# three of them failed together in a gate run that passed 3/3 on re-run. A
# bounded wait, which reports giving up rather than looping, so a transcript
# that never arrives still fails the assertion below instead of hanging.
qa_wait_file() { local f=$1 pat=$2 n=${3:-60} i; for ((i = 0; i < n; i++)); do grep -q "$pat" "$f" 2>/dev/null && return 0; sleep 0.05; done; return 1; }
qa_wait_file "$T1" '^FAIL second$' 60 || printf 'qa-lib-test: gave up waiting for the transcript to be written\n' >&2
is "stdout reached the transcript" "$(qa_count '^PASS first$' "$T1")" "1"
is "and STDERR reached it too, which is where a scenario's diagnostics go" \
   "$(qa_count '^FAIL second$' "$T1")" "1"
is "the transcript's first line names the transcript (a file that identifies itself)" \
   "$(head -1 "$T1" | grep -c "^== transcript $T1\$")" "1"

# ---- 2. the mode. THIS is the condition that makes the transcript safe to
# exist at all: a scenario's stdout can carry a playlist URL with provider
# credentials (argv-scenario.sh drives one on purpose), so rule 5 and rule 6
# make 0600-in-0700 the only acceptable landing place. The shipped form that
# does NOT do this is one line, so it is driven here verbatim.
is "the transcript is 0600" "$(stat -c '%a' "$T1")" "600"
is "and its directory is 0700" "$(stat -c '%a' "$(dirname "$T1")")" "700"
# The control runs under an EXPLICIT umask, and that is a repair, not a
# flourish. It used to inherit the caller's, and the mode it asserts is
# `0666 & ~umask` -- so this step went red under `umask 077` (600) and under
# `umask 002` (664), reddening scripts/check.sh for a reason with nothing to do
# with the tree. check.sh does not normalise the umask. Found by the first
# review of this file, measured both ways.
old_tee_transcript() {   # tee left to create the file itself
  ( umask 022; bash -c 'exec > >(tee -a "$1"); echo hello' _ "$1" ) >/dev/null 2>&1
  local i
  for ((i = 0; i < 40; i++)); do [[ -s $1 ]] && break; sleep 0.05; done
}
rm -f "$TMP/old.out"
old_tee_transcript "$TMP/old.out"
is "a tee left to create its own file leaves the transcript WORLD-READABLE (at the common umask 022)" \
   "$(stat -c '%a' "$TMP/old.out")" "644"
ck "which is why the file is created here, under umask 077, before tee opens it" \
   '[[ $(stat -c "%a" "$T1") == 600 && $(stat -c "%a" "$TMP/old.out") == 644 ]]'
# And the property that matters is umask-INDEPENDENT, which is the whole point
# of creating the file ourselves: the explicit 0600 holds whatever the caller's
# umask is. Asserted at three, including the two that reddened the step above.
for _um in 022 077 002; do
  _umdir=$TMP/um$_um; mkdir -p "$_umdir"
  _umpath=$( ( umask "$_um"; bash -c '
    export OMARCHY_IPTV_HARNESS_DIR="$1"; source "$2"
    qa_transcript_start "umask'"$_um"'" >/dev/null 2>&1 || exit 9
    printf "%s\n" "$QA_TRANSCRIPT"' _ "$_umdir" "$HERE/qa-lib.sh" ) | tail -1 )
  is "the transcript is 0600 under umask $_um, because we create it and do not let tee" \
     "$(stat -c '%a' "$_umpath" 2>/dev/null)" "600"
done

# ---- 2b. the BROKEN PIPE, which is the failure this whole function exists to
# prevent and which nothing here could see until the first review of it. A
# `tee` whose own stdout breaks EXITS, and the transcript stops at that line --
# so `scenario | head -3` truncated the FILE as well as the terminal, and the
# harness README's "the evidence is on disk whatever happens to the terminal"
# was false. `tee -p` (GNU --output-error=warn-nopipe) is what makes it true.
# Measured here for real: a 12-line producer through `| head -3`.
_pipedir=$TMP/pipe; mkdir -p "$_pipedir"
cat >"$TMP/pipe-scn.sh" <<'PIPE_SCN'
export OMARCHY_IPTV_HARNESS_DIR="$1"
. "$2"
qa_transcript_start "pipeprobe" || exit 9
printf '%s
' "$QA_TRANSCRIPT" >"$3"
for _i in 1 2 3 4 5 6 7 8 9 10; do echo "body $_i"; sleep 0.05; done
echo "SUMMARY REACHED"
PIPE_SCN
bash "$TMP/pipe-scn.sh" "$_pipedir" "$HERE/qa-lib.sh" "$TMP/pipe-path" 2>/dev/null | head -3 >/dev/null
_pipepath=$(cat "$TMP/pipe-path" 2>/dev/null)
qa_wait_file "$_pipepath" '^SUMMARY REACHED$' 60
ck "a transcript survives a broken pipe: the run's SUMMARY is on disk although the terminal got 3 lines" \
   'grep -q "^SUMMARY REACHED$" "$_pipepath"'
is "and every body line is there too, not just the three the pipe took" \
   "$(qa_count '^body ' "$_pipepath")" "10"

# ---- 3. it REFUSES rather than writing somewhere the transcript would be
# readable. /tmp is 1777 and owned by root on every machine this runs on, so
# the chmod cannot fix it -- which is the case the mode check exists for.
# Listed BEFORE and AFTER rather than counted, because a mutation of the
# refusal makes this case write a world-readable transcript into /tmp -- the
# exposure the case is about -- and a red run must not leave it lying there.
# The difference of the two listings is the only file we may delete: a `$$`
# pattern would be wrong (the transcript carries the pid of the throwaway
# scenario's shell, not this one's) and a bare `refuse-*.out` glob is somebody
# else's file to lose.
find /tmp -maxdepth 1 -name 'refuse-*.out' 2>/dev/null | sort >"$TMP/refuse.before"
scen refuse /tmp 'echo "THIS LINE MUST NOT EXIST"' >/dev/null 2>&1
st=$?
find /tmp -maxdepth 1 -name 'refuse-*.out' 2>/dev/null | sort >"$TMP/refuse.after"
leaked=$(comm -13 "$TMP/refuse.before" "$TMP/refuse.after")
is "a directory group or other can enter is refused, with status 2" "$st" "2"
is "and no transcript was created there" "${leaked:-none}" "none"
[[ -z $leaked ]] || printf '%s\n' "$leaked" | while IFS= read -r f; do rm -f "$f"; done

# ---- 4. the name is a FILENAME, never a path, and never empty
for badname in '../escape' '/abs' 'has space' '' '.hidden'; do
  ( . "$HERE/qa-lib.sh"; qa_transcript_start "$badname" "$TDIR" ) >/dev/null 2>&1
  is "a transcript name of '${badname:-<empty>}' is refused" "$?" "2"
done
( . "$HERE/qa-lib.sh"; qa_transcript_start ok 'relative/dir' ) >/dev/null 2>&1
is "a relative directory is refused" "$?" "2"
( . "$HERE/qa-lib.sh"; qa_transcript_start ok '/tmp/a;rm -rf b' ) >/dev/null 2>&1
is "a directory carrying shell text is refused (qa_safe_path, F4/C2)" "$?" "2"

# ---- 5. a refusal must redirect NOTHING. A function that refused and left
# the shell redirected would be the worst of both: no transcript, and the
# operator's terminal silent.
out=$( { . "$HERE/qa-lib.sh"; qa_transcript_start bad/name "$TDIR" 2>/dev/null; echo "still on stdout"; } )
is "a refused start leaves stdout where it was" "$out" "still on stdout"
is "and leaves QA_TRANSCRIPT empty, so nothing downstream reads a stale path" \
   "$( . "$HERE/qa-lib.sh"; qa_transcript_start bad/name "$TDIR" >/dev/null 2>&1; printf '[%s]' "$QA_TRANSCRIPT")" "[]"

# ---- 5b. two runs never share one transcript. The stamp is second-resolution
# and $$ is one shell, so a second start in the same second resolves to the
# same path; appending one run's evidence into another's, under a filename
# that claims to name a single run, is F-M3-1's failure with extra steps.
# The stamp is PINNED, so the collision is driven rather than waited for: two
# starts in the same second is a timing event, and a check that waits for one
# passes 499 runs in 500 and reddens on the 500th for no reason. (Measured the
# flaky way first, and it duly flaked.)
rm -rf "$TDIR/twice"
( export QA_TRANSCRIPT_STAMP=pinned
  scen twice "$TDIR/twice" 'echo "PASS the first run"' \
    'qa_transcript_start twice "'"$TDIR"'/twice"; printf "%s" "$?" >"'"$TMP"'/twicest"' \
    >/dev/null 2>&1 )
is "a second start onto the same path is refused" "$(cat "$TMP/twicest" 2>/dev/null)" "2"
is "the pinned stamp made both calls choose one path (control)" \
   "$(ls "$TDIR"/twice/twice-pinned-*.out 2>/dev/null | wc -l)" "1"
is "and the first run's transcript still holds its own evidence" \
   "$(qa_count '^PASS the first run$' "$(ls "$TDIR"/twice/twice-pinned-*.out 2>/dev/null | head -1)")" "1"
is "there is exactly one transcript, not two sharing a name" \
   "$(ls "$TDIR"/twice/*.out 2>/dev/null | wc -l)" "1"

# ---- 6. THE JOIN THE NAMING CARRIES. rewind-scenario.sh's R18 sweeps the
# transcript for leaked URLs with the ERE below, and `/rewind/` is one of its
# alternatives. A transcript at transcripts/rewind/<file> would therefore make
# the file's OWN PATH a leak hit and turn a privacy check red on itself -- a
# join by name between a filename pattern in qa-lib.sh and an ERE in a
# scenario. So it is asserted by running R18's real predicate over a real
# transcript written under the real name.
#
# ONE assertion defends that join -- the `0` below -- and its counter-case. A
# mutation that interposes a per-scenario subdirectory reddens four checks here
# (measured: 229 passed, 4 failed), but three of the four are the `twice`
# collision case above losing its `ls .../twice/twice-pinned-*.out` glob, which
# says nothing about the join. Recorded because the opposite was written down:
# the count was read as four assertions defending it.
R18_LEAK='://|127\.0\.0\.1:8771|live\.m3u8|/rewind/'
rm -rf "$TDIR/r18"
scen rewind "$TDIR/r18" 'echo "PASS R1 back 10"' \
  'printf "%s\n" "$QA_TRANSCRIPT" >"'"$TMP"'/path18"' >/dev/null 2>&1
T18=$(cat "$TMP/path18" 2>/dev/null)
ck "a transcript was written under the name rewind" '[[ -n $T18 && -f $T18 ]]'
# F-HARNESS-141: the same race as section 1's F-HARNESS-8, one section on:
# `tee` is a separate process, so the sweep below can read the transcript
# before its PASS line lands, and qa_leak_scan answers 2 for a file with no
# PASS or FAIL line (904 of 905 once, 2026-12-02). Bounded, as section 1's.
qa_wait_file "$T18" '^PASS R1 back 10$' 60 || printf 'qa-lib-test: gave up waiting for the R18 transcript to be written\n' >&2
qa_leak_scan 'PASS|FAIL' "$R18_LEAK" "$T18" >/dev/null 2>&1
is "R18's own sweep reads it as CLEAN: the transcript's path is not a leak hit" "$?" "0"
# And the counter-case, so the assertion above is not passing for want of a
# sweep: the same ERE over the same file with one URL in it is a FAILURE.
printf 'PASS something http://user:secret@127.0.0.1:8771/a/live.m3u8\n' >>"$T18"
qa_leak_scan 'PASS|FAIL' "$R18_LEAK" "$T18" >/dev/null 2>&1
is "and the same sweep over the same transcript DOES catch a real URL" "$?" "1"

# ---- 7. nothing lands in the repository. The gate runs three scenarios in
# check-tree mode on every commit; a transcript under $ROOT would show up as
# untracked in the git status the next release depends on.
# The DEFAULT, so the suite owns its environment: the variable is unset
# inside this subshell, not by whoever runs the suite. A bare run of this
# file right after a scenario run with OMARCHY_IPTV_HARNESS_DIR exported
# read the scenario's directory here and went red over a green tree (the
# round-6 live lens: 440 / 1 standalone, green only through check.sh's
# `env -u`, which stays as belt and braces).
D=$( unset OMARCHY_IPTV_HARNESS_DIR; . "$HERE/qa-lib.sh"; qa_transcript_dir )
ck "the default transcript directory is absolute" '[[ $D == /* ]]'
ck "and is not inside the repository ($D)" '[[ $D != "$ROOT"/* ]]'
ck "it is under the harness scratch, which run.sh clean does not remove" \
   '[[ $D == */omarchy-iptv-harness/transcripts ]]'
is "OMARCHY_IPTV_HARNESS_DIR moves it, the way it moves every other scratch path" \
   "$(OMARCHY_IPTV_HARNESS_DIR=/run/user/0/elsewhere bash -c '. "$1/qa-lib.sh"; qa_transcript_dir' _ "$HERE")" \
   "/run/user/0/elsewhere/transcripts"

section "qa_transcript_sync: the sweep that read a file tee had not finished"

# MEASURED 2026-10-06, 30 runs per case. A line printed and then read back by
# a bash BUILTIN was absent 30 of 30 times: the transcript is written by a tee
# on the far side of a pipe and the shell does not wait for it. Read back
# through a `grep` -- where the fork is itself the delay -- it was present
# 12 of 12 idle and absent 6 of 30 with the cores oversubscribed twice over.
# rewind-scenario.sh's R18 sweeps its own transcript at the end of the run,
# which is exactly that shape: under load it swept a file short of its most
# recent lines, so a URL printed just before the sweep could go unseen by the
# check that exists to see it.
#
# The builtin-read case is the deterministic one, so it is what is driven
# here: WITHOUT the barrier the line is absent, WITH it the line is there.
rm -rf "$TDIR/sync"
scen sync "$TDIR/sync" \
  'printf "NO-BARRIER-MARKER\n"' \
  'l=""; read -r l <"$QA_TRANSCRIPT" 2>/dev/null; printf "%s" "$l" >"'"$TMP"'/nobarrier"' \
  'qa_transcript_sync 5; printf "%s" "$?" >"'"$TMP"'/syncst"' \
  'l=""; while read -r x; do l=$x; done <"$QA_TRANSCRIPT"; printf "%s" "$l" >"'"$TMP"'/withbarrier"' \
  >/dev/null 2>&1
is "without the barrier the just-printed line is NOT on disk yet" \
   "$(cat "$TMP/nobarrier" 2>/dev/null)" ""
is "qa_transcript_sync answers 0" "$(cat "$TMP/syncst" 2>/dev/null)" "0"
ck "and after it the transcript has caught up, marker and all ($(cat "$TMP/withbarrier" 2>/dev/null))" \
   '[[ $(cat "'"$TMP"'/withbarrier" 2>/dev/null) == *transcript-sync-* ]]'

# A sync with no transcript is VACUOUS, never 0. The whole library exists
# because "clean" was being reported over nothing at all.
( . "$HERE/qa-lib.sh"; qa_transcript_sync 1 ) >/dev/null 2>&1
is "a sync with no transcript started is vacuous (2), not a pass" "$?" "2"
: >"$TMP/never-written.out"
( . "$HERE/qa-lib.sh"; QA_TRANSCRIPT="$TMP/never-written.out"; qa_transcript_sync 1 ) >/dev/null 2>&1
is "a sync whose marker never lands gives up with 1, bounded (rule 3)" "$?" "1"
is "and says so rather than looping on" \
   "$( . "$HERE/qa-lib.sh"; QA_TRANSCRIPT="$TMP/never-written.out"; qa_transcript_sync 1 2>&1 >/dev/null | grep -c 'gave up')" "1"
# The marker itself must not be able to trip a leak sweep: it goes INTO the
# transcript every time, on a file R18 then sweeps.
MARKERS=$( . "$HERE/qa-lib.sh"; QA_TRANSCRIPT="$TMP/never-written.out"; qa_transcript_sync 1 2>/dev/null )
is "the sync marker carries nothing R18's sweep would match" \
   "$(printf '%s\n' "$MARKERS" | grep -cE "$R18_LEAK")" "0"

section "F-M3-1 (b): EVERY scenario writes a transcript, not just the one"

# This is the half the defect row is about. The pattern existed in exactly ONE
# scenario -- rewind-scenario.sh, as its own local habit -- and the run that
# lost its evidence was m3-scenario.sh. A rule that lives in one file is a
# rule the next file is written without, which is why this counts the
# POPULATION rather than asserting the shape of any one file.
SCEN_FILES=( "$ROOT"/scripts/dev-harness/*-scenario.sh )
is "there are scenarios to check (control: the glob resolved)" \
   "$(( ${#SCEN_FILES[@]} > 0 ? 1 : 0 ))" "1"
missing=""
late=""
unsourced=""
for f in "${SCEN_FILES[@]}"; do
  n=$(qa_count '^ *qa_transcript_start [A-Za-z0-9._-]+ \|\| exit 2$' "$f")
  [[ $n == 1 ]] || missing="$missing ${f##*/}($n)"
  # A call is not a call unless the definition is reachable from it. Three of
  # these scenarios did not source the library at all, and `qa_transcript_start
  # m3 || exit 2` in one of them is `command not found` followed by `exit 2`:
  # the scenario refuses to run, and it refuses with a message about a missing
  # command rather than about a missing transcript. Caught here while writing
  # this, which is the whole argument for counting the population.
  src=$(grep -nE '^ *\. +"\$ROOT/scripts/qa-lib\.sh"' "$f" | head -1 | cut -d: -f1)
  call=$(grep -nE '^ *qa_transcript_start ' "$f" | head -1 | cut -d: -f1)
  [[ -n $src && -n $call && $src -lt $call ]] || unsourced="$unsourced ${f##*/}"
  # In a scenario with a check-tree mode the call must sit BELOW the `live|""`
  # label: scripts/check.sh runs the check-tree halves on every commit, and a
  # gate step may neither print a path nobody asked for nor leave a file
  # behind. Scenarios with no such mode have no label and are not in scope.
  lbl=$(grep -nE '^ *live\|"" *\)' "$f" | head -1 | cut -d: -f1)
  if [[ -n $lbl ]]; then
    call=$(grep -nE '^ *qa_transcript_start ' "$f" | head -1 | cut -d: -f1)
    [[ -n $call && $call -gt $lbl ]] || late="$late ${f##*/}"
  fi
done
is "every scenario opens a transcript, exactly once, and exits if it cannot" \
   "${missing:-none}" "none"
is "and sources qa-lib.sh ABOVE the call, so the call resolves to a function" \
   "${unsourced:-none}" "none"
is "and in a check-tree scenario the call sits on the live arm only" \
   "${late:-none}" "none"
# F-HARNESS-18, as bookkeeping by shape (rule 14: the proof is a display
# lane's TERM at N s and INT leaving no cage, shell, socket or work dir, the
# clip method). A scenario that traps EXIT and detaches something is
# stranded by a signal while it waits on a child, because a signal runs no
# EXIT trap and an exit does; the two lines that turn INT and TERM into
# exits lived in eight scenarios and not the other eight. This is what goes
# red when a seventeenth scenario is written without them.
untrapped=""
for f in "${SCEN_FILES[@]}"; do
  [[ $(qa_count '^trap cleanup EXIT$' "$f") == 1 ]] || { untrapped="$untrapped ${f##*/}(no-EXIT-trap)"; continue; }
  [[ $(qa_count "^trap 'exit 130' INT$" "$f") == 1 && $(qa_count "^trap 'exit 143' TERM$" "$f") == 1 ]] || untrapped="$untrapped ${f##*/}"
done
is "every scenario that traps EXIT also turns INT and TERM into exits (F-HARNESS-18)" "${untrapped:-none}" "none"
# F-M3-18 (b), DRIVEN: with nothing on PATH every scenario reaches its own
# SKIP line and exit 77 -- `command -v`, `[[ ]]` and `echo` are builtins, and
# HERE is resolved from BASH_SOURCE with builtins -- rather than dying on
# `dirname: command not found` before a refusal it could have given. Twelve
# of sixteen died that way on a9d20f9 (exit 2, the shell's own message).
# `env -i` empties the environment too, so nothing a scenario reads from it
# (the harness directory, HOME) can reach a real path before the refusal.
# Bounded: a scenario that got PAST its preamble with no PATH could not
# start anything, and `timeout` ends it anyway.
nopath=""
for f in "${SCEN_FILES[@]}"; do
  np_out=$(env -i PATH= /bin/bash "$f" 2>&1); np_rc=$?
  np_name=${f##*/}; np_name=${np_name%.sh}
  [[ $np_rc == 77 && $np_out == "SKIP $np_name"* && $np_out == *"is not on PATH"* && $np_out != *"command not found"* ]] \
    || nopath="$nopath ${f##*/}(rc=$np_rc)"
done
is "with an empty PATH every scenario answers its own SKIP line and exit 77, not 'command not found'" "${nopath:-none}" "none"
is "and no scenario resolves its directory with dirname (a code line; comments may say the word)" \
   "$(cat "${SCEN_FILES[@]}" | grep -c '^[^#]*dirname "\$0"')" "0"
# The four the gate runs, named, because those are the ones where a stray
# transcript would land on every commit. The list is literal and so it
# drifts: logo-scenario.sh joined the gate on 2026-10-11 and this loop did
# not learn it until a review read the two lists side by side.
for g in chno-entry pip id-rotate logo clip key relay; do
  lbl=$(grep -nE '^ *live\|"" *\)' "$ROOT/scripts/dev-harness/$g-scenario.sh" | head -1 | cut -d: -f1)
  ck "$g-scenario.sh (run by check.sh in check-tree mode) has a live arm to gate on" '[[ -n $lbl ]]'
done
# The logo scenario's floor, joined to check.sh's the way the chno-entry and
# pip floors are above, and to its own recipe: the column-zero ck calls plus
# the P loop, whose one indented ck runs once per bomb in BOMBS. A floor
# that does not reproduce from the recipe is the off-by-one the scenario's
# footer warns about, and a check.sh floor that is not the scenario's plus
# one is a gate that is either permanently red or quietly short.
LS="$ROOT/scripts/dev-harness/logo-scenario.sh"
ldeclared=$(grep -oE '^EXPECTED_CHECKS=[0-9]+' "$LS" | head -1 | cut -d= -f2)
lbombs=$(sed -n '/^BOMBS=(/,/)$/p' "$LS" | grep -oE '[a-z0-9-]+\.(jpg|png|gif|webp)' | wc -l | tr -d ' ')
is "the logo scenario's floor matches its recipe (column-zero ck lines + one per bomb)" \
   "$ldeclared" "$(( $(qa_count '^ck "?[A-Z]' "$LS") + lbombs ))"
is "check.sh's logo preflight floor matches the scenario's own" \
   "$(grep -oE 'LOGO_PREFLIGHT_MIN:-[0-9]+' "$ROOT/scripts/check.sh" | cut -d- -f2)" "$(( ldeclared + 1 ))"
# The live arm's W segment (F-M3-18's open half, 2026-10-25): its `ck "W<n>`
# lines are indented inside two_source_segment so the column-zero recipe
# above does not count them, and the live floor is the check-tree floor plus
# exactly that many. Both halves, or a live run is permanently red by the
# count of a check someone added, or quietly short by one that stopped.
is "the logo live floor adds exactly the W segment's ck lines to the check-tree floor" \
   "$(grep -oE '^\[\[ \$MODE == live \]\] && EXPECTED_CHECKS=\$\(\(EXPECTED_CHECKS \+ [0-9]+\)\)$' "$LS" | grep -oE '\+ [0-9]+' | tr -d '+ ')" \
   "$(qa_count '^ *ck "W[0-9]' "$LS")"
# D-CLIP-1's scenario (clip-scenario.sh, joined the gate 2026-10-11): the
# same two joins, and its own recipe -- every assertion is one `ck "P<n>` or
# `ck "L<n>` line, none in a loop, the probe arm being the P lines.
CLS="$ROOT/scripts/dev-harness/clip-scenario.sh"
is "the clip scenario declares exactly two floors" \
   "$(qa_count '^ *EXPECTED_CHECKS=[0-9]+$' "$CLS")" "2"
cl_tree=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$CLS" | sed -n 1p | cut -d= -f2)
cl_live=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$CLS" | sed -n 2p | cut -d= -f2)
is "the clip check-tree floor matches its recipe (the P lines)" \
   "$cl_tree" "$(qa_count '^ *ck "P[0-9]' "$CLS")"
is "the clip live floor matches its recipe (the P and L lines)" \
   "$cl_live" "$(qa_count '^ *ck "[PL][0-9]' "$CLS")"
is "check.sh's clip preflight floor matches the scenario's own" \
   "$(grep -oE 'CLIP_PREFLIGHT_MIN:-[0-9]+' "$ROOT/scripts/check.sh" | cut -d- -f2)" "$(( cl_tree + 1 ))"
# A --baseline run asserts one check fewer: L5 (the stall) is reported there
# and not asserted (DR-B2), so the floor steps down by one on that path and
# the reported line exists. Both halves, or a baseline run is permanently
# red by one or silently short by one.
is "the clip live floor steps down by one on a baseline" \
   "$(qa_count '^ *\[\[ -n \$BASELINE \]\] && EXPECTED_CHECKS=\$\(\(EXPECTED_CHECKS - 1\)\)$' "$CLS")" "1"
is "because L5 is reported there, not asserted" \
   "$(qa_count '^ *echo "   L5 reported, not asserted, on a baseline:' "$CLS")" "1"
# The offer size by mode (DR-B1, the lead's numbers): 25 MB in the gate so
# the editable probe's transient stays under 100 MB on a machine short of
# memory, 100 MB live (the maintainer's number). Pinned so neither drifts
# without this line moving with it, and the selector that joins them to the
# mode, so a pinned number is the one the run uses.
is "the clip scenario offers 25 MB in check-tree (DR-B1)" \
   "$(grep -oE '^OFFER_MB_CHECK_TREE=[0-9]+' "$CLS" | cut -d= -f2)" "25"
is "and 100 MB live" \
   "$(grep -oE '^OFFER_MB_LIVE=[0-9]+' "$CLS" | cut -d= -f2)" "100"
is "and selects between them by mode" \
   "$(qa_count '^ *\[\[ \$MODE == check-tree \]\] && OFFER_MB=\$OFFER_MB_CHECK_TREE \|\| OFFER_MB=\$OFFER_MB_LIVE$' "$CLS")" "1"
# The console-sink sweep (L12) names every letter the scenario offers as a
# payload of 64 bytes or more: the producer's default letter, every letter
# handed to producer_start, and every inline `write("X" * N)` with N at
# least 64. A payload letter the sweep does not know is a sink it cannot
# see; derived from the offers, not copied from the sweep.
cl_letters=$( {
  grep -oE 'letter=\$\{2:-[A-Z]\}' "$CLS" | grep -oE '[A-Z]\}' | tr -d '}'
  grep -oE '^ *producer_start [^#]* [A-Z]$' "$CLS" | grep -oE '[A-Z]$'
  grep -oE 'write\("[A-Z]" \* [0-9]+\)' "$CLS" | awk -F'"' '{ split($3, n, " "); if (n[2] + 0 >= 64) print $2 }'
} | sort -u | tr -d '\n')
cl_swept=$(grep -oE "qa_count '([A-Z]\{64\}\|?)+' \"\\\$SCRATCH/harness.log\"" "$CLS" | grep -oE '[A-Z]\{64\}' | tr -d '{64}' | sort -u | tr -d '\n')
is "the clip console-sink sweep names every payload letter the scenario offers" \
   "$cl_swept" "$cl_letters"
is "and that derivation found the offers (non-vacuity)" "${#cl_letters}" "3"
# D-SINK-19's scenario (key-scenario.sh, joined the gate 2026-10-11): the
# same joins -- two floors, each to its recipe (every assertion is one
# `ck "<letter><n>` line, none in a loop; the instrument arm is the I and S
# lines) and check.sh's floor to the check-tree one plus one. And the
# instrument itself, DRIVEN rather than grepped: harness-lib.js is loaded
# from node with the repository's model (the first file qa_model_files
# names, Model.mjs since D-REL-5), so a copy of the function pasted
# back into shell.qml beside the import would still pass S1 (a seam) but the
# lifted body is what these three cases call. The three cases are the
# ruling's three clauses, each seen red against the body it rules out:
# `sourceKey` first (f275bde's body hashed the URL alone and reads the
# URL's key where the mirror names another source), the URL hash second
# (an entry with no mirror), named candidates only (the first repair, never
# merged, iterated every own value and reads "deadbeef" off mpvArgs).
KS="$ROOT/scripts/dev-harness/key-scenario.sh"
is "the key scenario declares exactly two floors" \
   "$(qa_count '^ *EXPECTED_CHECKS=[0-9]+$' "$KS")" "2"
k_tree=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$KS" | sed -n 1p | cut -d= -f2)
k_live=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$KS" | sed -n 2p | cut -d= -f2)
is "the key check-tree floor matches its recipe (the I and S lines)" \
   "$k_tree" "$(qa_count '^ *ck "[IS][0-9]' "$KS")"
is "the key live floor matches its recipe (every lettered line)" \
   "$k_live" "$(qa_count '^ *ck "[A-Z][0-9]' "$KS")"
is "check.sh's key preflight floor matches the scenario's own" \
   "$(grep -oE 'KEY_PREFLIGHT_MIN:-[0-9]+' "$ROOT/scripts/check.sh" | cut -d- -f2)" "$(( k_tree + 1 ))"
# R27f (2026-10-20, D-PERF-1): the open instrument's floor, joined the same
# way -- the check-tree count is its instrument-arm lines, and check.sh's
# floor is that plus the scenario's own "ran every check" line. R28d moved
# the arm to D (openDrawnSet), E (openDrawnSettle) and S (the seam).
OS_SCEN="$ROOT/scripts/dev-harness/open-scenario.sh"
o_tree=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$OS_SCEN" | sed -n 1p | cut -d= -f2)
is "the open check-tree floor matches its recipe (the D, E and S lines)" \
   "$o_tree" "$(qa_count '^ *ck "[DES][0-9]' "$OS_SCEN")"
is "check.sh's open preflight floor matches the scenario's own" \
   "$(grep -oE 'OPEN_PREFLIGHT_MIN:-[0-9]+' "$ROOT/scripts/check.sh" | cut -d- -f2)" "$(( o_tree + 1 ))"
k_probe=$(node -e '
const M = require(process.argv[1]); const H = require(process.argv[2])
const url = "/tmp/qa-lib-test/a.m3u", other = "/tmp/qa-lib-test/b.m3u"
const key = M.sourceKey(M.normalizeSourceUrl(url, { origin: "cli" }))
const otherKey = M.sourceKey(M.normalizeSourceUrl(other, { origin: "cli" }))
const r = [
  H.entryKey(M, { id: "x", sourceKey: otherKey, playlistUrl: url }) === otherKey ? "key-first" : "url-first",
  H.entryKey(M, { id: "x", playlistUrl: url }) === key ? "url-second" : "no-url",
  H.entryKey(M, { id: "x", mpvArgs: "deadbeef", label: "0123abcd", activeKey: "cafebabe", key: "12345678" }) === "" ? "named-only" : "any-value"
]
process.stdout.write(r.join(" "))' "$(qa_model_files "$ROOT" | head -n 1)" "$ROOT/scripts/dev-harness/harness-lib.js" 2>/dev/null)
is "the instrument reads sourceKey first, the URL hash second, named candidates only (driven)" \
   "$k_probe" "key-first url-second named-only"
is "and shell.qml stages nothing of its own: entryKey is the lifted function" \
   "$(qa_count '^ *return HarnessLib\.entryKey\(Model, HarnessLib\.hostEntryOf\(barConfig, harness\.hostSections, harness\.pluginId\)\)$' "$ROOT/scripts/dev-harness/shell.qml")" "1"
# INT and TERM trapped into an exit, beside the EXIT trap, in every scenario
# that detaches a shell and has been PROVEN to clean up on a signal (clip:
# `timeout -s TERM` after L3 and in the probe arm, and `-s INT`, measured
# 2026-10-11 leaving no cage, shell, socket or work directory; the three
# others carried the lines first). bash runs no EXIT trap for a signal that
# kills it while it waits on a foreground child, so a scenario with the EXIT
# trap alone strands what it detached (the review's finding against
# clip-scenario.sh). Rule 15: argv-, chno-, chno-entry-, id-rotate-, m3-,
# pip-, sources- and text-scenario.sh also detach and carry the EXIT trap
# alone; they are not in this list because none has been signalled mid-run
# and proven, and a list of the proven is what this asserts.
# key: a TERM sent to the scenario's own pid inside its O window with the
# slow helper asleep in `state init` (KEY_SLOW_MS=30000), inside its D
# window with the real helper's children running, and inside its N
# window, measured 2026-10-11 leaving no cage, shell, helper child, nested
# socket or work directory. The first proof landed in M, where no slow
# helper exists, and the round-2 live lens then landed one in O and found
# the sleeping child stranded for the rest of its sleep: only the O
# segment's own recording, taken just before its deliberate SIGKILL, fed
# ORPHANS. cleanup() now records the shell's children by PARENT pid while
# the shell is alive, before `reap`, and the pin below is that seam). One
# window is outside that seam and is covered by something else: a TERM in
# the ~100 ms between `h --detach` returning and qs.pid being read finds
# SHELL_STARTED 0 (stop_shell cleared it at the previous segment's end),
# so cleanup() runs no `reap` and SHELL_PID names the previous, dead
# shell; the freshly detached quickshell dies because cleanup() ends the
# nested compositor it is a client of, measured by the round-3 review
# (alive at the TERM, gone 0.2 s after, with cage, work directory and
# socket). The first account of that window said `reap` handled it; it
# does not, and nothing needs it to.
# D-HOST-4's lever (round 7): run.sh --host echo makes the fake host publish
# what it stores at once (#15082), and key-scenario's U5..U7 run on it. A
# typo must not silently run the lagging host, so the value is refused at
# the parse, before anything is created; and the lever reaches the shell
# through ONE exported variable that last-start.env records, so a
# restart-shell keeps the host it was started with.
hh=$(OMARCHY_IPTV_HARNESS_DIR="$TMP/host-lever" bash "$ROOT/scripts/dev-harness/run.sh" start --host lagging 2>&1 >/dev/null; echo "rc:$?")
is "run.sh --host refuses anything but lag or echo, before it creates anything" \
   "$(printf '%s' "$hh" | grep -c 'takes lag or echo') ${hh##*rc:} $([[ -e $TMP/host-lever ]] && echo made || echo none)" "1 2 none"
is "run.sh exports the host lever once and records it in last-start.env; shell.qml reads that variable alone" \
   "$(qa_count '^ *export OMARCHY_IPTV_HARNESS_HOST="\$HOST_MODE"$' "$ROOT/scripts/dev-harness/run.sh") $(qa_count '^ *qa_env_line OMARCHY_IPTV_HARNESS_HOST +"\$OMARCHY_IPTV_HARNESS_HOST"$' "$ROOT/scripts/dev-harness/run.sh") $(qa_count 'Quickshell\.env\("OMARCHY_IPTV_HARNESS_HOST"\) === "echo"' "$ROOT/scripts/dev-harness/shell.qml")" "1 1 1"
for sc in clip player rewind tls key; do
  is "$sc-scenario.sh traps INT and TERM into an exit beside its EXIT trap" \
     "$(qa_count "^trap cleanup EXIT$" "$ROOT/scripts/dev-harness/$sc-scenario.sh") $(qa_count "^trap 'exit 130' INT$" "$ROOT/scripts/dev-harness/$sc-scenario.sh") $(qa_count "^trap 'exit 143' TERM$" "$ROOT/scripts/dev-harness/$sc-scenario.sh")" "1 1 1"
done
is "key-scenario.sh's cleanup records the live shell's children by parent pid (never a pattern) before it reaps" \
   "$(qa_count '^ +if \(\( SHELL_STARTED \)\) && \[\[ -n \$SHELL_PID \]\] && kill -0 "\$SHELL_PID" 2>/dev/null; then$' "$KS") $(qa_count '^ +ORPHANS="\$ORPHANS \$\(pgrep -P "\$SHELL_PID" 2>/dev/null \| tr ' "$KS")" "1 1"
# Round 4 (R15, the round-3 review's P2 against D3): the service's plain
# ignored total is satisfied by the own-write echo after every start, so a
# check reading it cannot go red for the chmod reload it names. The
# scenario reads the per-reason counter for the reason it means, and no
# lettered check reads the total; shell.qml's pointerState reports that
# object and does NOT report `lastSaveText`, the service's copy of the
# state.json text (URLs included) that sits beside it.
# Three reads of the per-reason counter (D3, W3, W6; a got-string sits on
# the line after its `ck "<letter><n>`), and the only reads of the plain
# total are the two informational `echo` lines beside D and N.
is "key-scenario D3 and W read the per-reason counter (save-parked), and only informational lines read the ignored total" \
   "$(qa_count 'save-parked:\$\(reason_some save-parked\)' "$KS") $(qa_count '\$\(pf "\[.stateReloadsIgnored.\]"\)' "$KS") $(qa_count '^ *echo .*\$\(pf "\[.stateReloadsIgnored.\]"\)' "$KS")" "3 2 2"
# Round 6 (the round-5 live lens's P2): pointerState is now
# HarnessLib.pointerStateOf, DRIVEN here with fake services and read back
# through qa_json_field, the reader key-scenario uses. It used to fold
# `undefined` to null on every field, so a tree LACKING pendingEntryKey
# published a present null and `held:NULL` was green on f275bde: the
# reader's NULL/NOFIELD split never saw an absence. Seen red with the fold
# put back into pointerStateOf (the first pin reads NULL).
ps_probe() { node -e '
const H = require(process.argv[1])
const which = process.argv[2]
const svc = { userState: { activeKey: "abcd1234", sources: [{}, {}] }, stateLoaded: true, dirsReady: true, stateSavePending: false,
              stateReloadsByReason: { "own-write": 1 }, lastSaveText: "{\"sources\":[{\"url\":\"http://u:p4ss@h.test/x\"}]}" }
if (which === "held-null") svc.pendingEntryKey = null
if (which === "held-key") svc.pendingEntryKey = "d990c2e4"
const out = which === "bare" ? H.pointerStateOf({}) : which === "none" ? H.pointerStateOf(null) : H.pointerStateOf(svc)
process.stdout.write(JSON.stringify(out))' "$ROOT/scripts/dev-harness/harness-lib.js" "$1" 2>/dev/null; }
is "pointerState OMITS a property the service lacks, so a tree without pendingEntryKey reads NOFIELD (driven)" \
   "$(qa_json_field "d['pendingEntryKey']" "$(ps_probe lacking)")" "NOFIELD"
is "and a service holding nothing reads NULL, one holding a key reads the key" \
   "$(qa_json_field "d['pendingEntryKey']" "$(ps_probe held-null)") $(qa_json_field "d['pendingEntryKey']" "$(ps_probe held-key)")" "NULL d990c2e4"
is "a bare service answers ok and nothing else: none of the twelve fields, no memory key, no count, is reported as null" \
   "$(ps_probe bare)" '{"ok":true}'
is "no service at all is no_service, as before" "$(qa_json_field "d['error']['code']" "$(ps_probe none)")" "no_service"
is "pointerState reports stateReloadsByReason and never the service's lastSaveText or a URL in it" \
   "$(qa_json_field "d['stateReloadsByReason']['own-write']" "$(ps_probe held-null)") $(ps_probe held-null | grep -c 'lastSaveText\|p4ss\|://')" "1 0"
# Round 11 (R21): pointerState DERIVES whether the migration marker is in the
# state the service saw land (`landedMigrated`) and in memory
# (`memoryMigrated`), and reports the session's refusals as names and
# reasons -- never `landedState` itself, which carries every source URL.
# Driven over a fake service whose landed state holds a credentialed URL.
ps_mig() { node -e '
const H = require(process.argv[1])
const svc = { userState: { activeKey: "abcd1234", sources: [{}], entryMigrated: true },
              landedState: { entryMigrated: true, sources: [{ url: "http://u:p4ss@h.test/x" }] },
              entryInputReports: [{ setting: "playlistUrl", reason: "retired" }] }
const which = process.argv[2]
if (which === "unlanded") svc.landedState = null
process.stdout.write(JSON.stringify(H.pointerStateOf(svc)))' "$ROOT/scripts/dev-harness/harness-lib.js" "$1" 2>/dev/null; }
is "pointerState derives landedMigrated and memoryMigrated, reports the refusals by name and reason, and never publishes landedState or a URL in it (R21, driven)" \
   "$(qa_json_field "d['landedMigrated']" "$(ps_mig landed)") $(qa_json_field "d['landedMigrated']" "$(ps_mig unlanded)") $(qa_json_field "d['memoryMigrated']" "$(ps_mig landed)") $(qa_json_field "d['entryInputReports'][0]['reason']" "$(ps_mig landed)") $(ps_mig landed | grep -c 'landedState\|p4ss\|://')" \
   "true false true retired 0"
is "shell.qml answers pointerState with the lifted function and reads no service field itself" \
   "$(qa_count '^      return JSON\.stringify\(HarnessLib\.pointerStateOf\(serviceLoader\.item\)\)$' "$ROOT/scripts/dev-harness/shell.qml") $(qa_count 's\.lastSaveText|s\.pendingEntryKey' "$ROOT/scripts/dev-harness/shell.qml")" "1 0"
# sources-scenario.sh's already-stored check (round-2 live lens, fixed in
# round 4): the stored side is seeded with the KEY the switch will mirror,
# and the host's `!dirty` line is what the check waits for -- a
# `playlistUrl` seed could never make the host hold a D-SINK-19 write, and
# the check then passed on `ok` alone.
is "sources-scenario seeds sourceKey on the stored side and waits for the host's already-stored line" \
   "$(qa_count '^ipc setStored sourceKey "\$K2" >/dev/null$' "$SS") $(qa_count '^ipc setStored playlistUrl' "$SS") $(qa_count 'wait_for "\$\(\(n_already \+ 1\)\)" 5 already_stored' "$SS")" "1 0 1"
# Round 5 (R16 and the round-4 live review's four rig remarks). The joins
# are by shape (rule 13); the criteria are the live transcripts the
# scenario's header counts, never these greps (rule 14).
# A held key that is null is a PRESENT null: every `held:` want says NULL
# (W3, F2, F5), and none says NOFIELD, which a tree with no pendingEntryKey
# at all would also have satisfied.
is "key-scenario's held wants mean a present null: NULL, never NOFIELD" \
   "$(qa_count 'held:NULL' "$KS") $(qa_count 'held:NOFIELD' "$KS")" "3 0"
# cleanup() gives the state directory its mode back on every exit: a TERM
# inside F left it 0500 and `rm -rf` of the harness directory then failed
# on state.json (round-4 live review P3). Inside cleanup's body, not merely
# somewhere in the file.
is "key-scenario's cleanup restores the state directory's mode on every exit" \
   "$(awk '/^cleanup\(\) \{/,/^\}/' "$KS" | grep -cE 'chmod 0700 "\$\(dirname "\$STATE"\)" 2>/dev/null$')" "1"
# F counts the switch's lines from the switch's OWN mark and L the toggle's
# from its own (F5's `left:yes` used to be pre-satisfied by F2's drop line):
# two bare `log_mark` lines between the F banner and the U banner (U, round
# 7, sets its own before the toggle it counts: one more up to the P banner).
# Round 9: Y sets its own mark before EACH of its two in-app toggles (Y1
# counts each toggle's write from its own mark): 1 + 2 = 3 up to P. Round
# 10: Y4 counts its two toggles in a row from ONE mark of its own: 4.
# Round 12: B5 starts its shell by hand (a state that never loads never
# settles start_shell) and sets the mark B6 counts entry writes from: 5.
# Round 13: B10, the no-write start B11/B12 read and B14 each start their
# shell by hand and mark first (B10 counts the watchdog's line, B12 the
# entry writes): 8. Round 14: B15's no-write start and B17's TERM-ignoring
# init start by hand and mark first (B17 counts the watchdog's and the
# KILL's lines): 10.
is "F and L each set their own log mark before the call they count, U and Y before each toggle, B5 before the start B6 counts, B10, B11 and B14 before theirs, and B15 and B17 before theirs" \
   "$(awk '/^  echo "== F:/,/^  echo "== U:/' "$KS" | grep -cE '^  log_mark$') $(awk '/^  echo "== U:/,/^  echo "== P:/' "$KS" | grep -cE '^  log_mark$')" "2 10"
# L drives the toggle through the guide's own key path (shell.qml's
# sourcesKey calls the guide's handlers; no keystroke), and both restarts
# that follow a failed or interrupted write (O and F) reseed the key the
# entry was OBSERVED to carry, never a constant. Round 7: U drives the same
# key path (3 more) and restarts twice over the observed entry (2 more).
# Round 8: Z restarts once over the observed entry after its remove (1 more).
# Round 9: Y1 drives the key path three more times (enter, g, g), and Y3 and
# H restart over the observed entry (2 more). Round 10: Y4 drives it twice
# more (g + confirm on one line, then g). Round 13: B12 drives it three
# more (enter, g, confirm) in the no-write mode. Round 14: B15 opens Sources
# the same way in that mode (enter: 1 more; its `a` is not a setShowLogos
# key and is not counted). Round 15: B22 opens Sources in a MID-session
# block the same way (enter: 1 more). D-SRC-87 (2026-12-18): B51 opens
# Sources from the repair head the same way (enter: 1 more; its `e` and
# `o` are not setShowLogos keys and are not counted).
is "L, U and Y reach setShowLogos through the guide's Sources key path, and F, U, Z, Y and H restart over the observed key as O does" \
   "$(qa_count '^  ipc sourcesKey (enter|g|confirm) >/dev/null' "$KS") $(qa_count '^  start_shell "\$\{seed_args\[@\]\}" \|\| true$' "$KS")" "17 7"
# D-LOGO-28 (2026-12-24, J714): the consent's count arrives from a helper
# run, so every `g` that is followed by a confirm waits for it first --
# consent_wait, bounded, on state's logoConsentReady or a dialog that is no
# longer up -- at L, U, Y4 and B12, and no `g` is followed by a confirm
# after a bare sleep. The readout it waits on is the dev harness's own,
# asked for first (F-HARNESS-19): over a staged tree from before the
# round it is null, and the wait is the 0.3 s that tree's scenario made.
is "key-scenario waits for the logo consent's count before each of its four confirms, by the harness's logoConsentReady readout" \
   "$(qa_count '^  ipc sourcesKey g >/dev/null; consent_wait \|\| true(; ipc sourcesKey confirm >/dev/null)?$' "$KS") $(qa_count '^  ipc sourcesKey confirm >/dev/null' "$KS") $(qa_count 'sourcesKey g >/dev/null; sleep' "$KS") $(qa_count '^consent_wait\(\) \{$' "$KS") $(qa_count 'logoConsentReady: g\.logoConsent === undefined \|\| typeof Model\.logoConsentReady !== "function" \? null : Model\.logoConsentReady\(g\.logoConsent, g\.logoConsentDir\),$' "$ROOT/scripts/dev-harness/shell.qml") $(qa_count '^    if \[\[ \$r == NULL \]\]; then sleep 0\.3; return 0; fi$' "$KS")" "4 3 0 1 1 1"
# F-HARNESS-175, J732 (2026-12-24, the settle of D-LOGO-28's review): the
# wait itself, DRIVEN -- key-scenario's own consent_wait, cut from its text,
# over states shaped as the dev harness's readout shapes them (the guide's
# confirmKind is `logos` while the consent dialog is up and `remove` at
# every other time, never ""), with `ipc` answering from a list. Five runs.
# Three return, and are run with a `sleep` that waits for nothing: the
# count arrives at the third read; the dialog has closed itself (one read
# -- the function this replaces asked for confirmKind "" there, which no
# real guide reads, and waited the whole bound out: 200 reads and "gave
# up"); and a staged tree from before the round (the null readout, one
# read). Two give up, and SAY so: a dialog that counts for ever, behind a
# state that could not be read at first, and a readout with neither field.
# Those two are asked for a bound of one second with a real half second
# between reads, so the bound is seen to be wall time: by the clock no
# more than three reads fit, printed as `by-time` (four or fewer), where
# the old loop made ten reads for a one-second bound however long each
# took. The bound is the scenario's own clock, bash's, read and never set:
# this check's first form moved that clock from its stubbed sleep, and
# tests/test_harness_shader_seed.py refuses, in every harness script, an
# assignment to a name bash owns (the gate's first run on the settle found
# it; about 2 s of real wait is the price of not setting it).
cw_run() {
  ( secs=$1 nap=$2; shift 2
    d=$(mktemp -d "$TMP/cw.XXXXXX") || exit 1
    eval "$(awk '/^consent_wait\(\) \{/,/^\}/' "$KS")"
    n=0; for st in "$@"; do printf '%s' "$st" >"$d/s$n"; n=$((n + 1)); done
    : >"$d/reads"
    ipc() { local k; k=$(wc -l <"$d/reads"); echo x >>"$d/reads"; (( k >= n )) && k=$((n - 1)); cat "$d/s$k"; }
    sleep() { [[ $nap == 0 ]] || command sleep "$nap"; }
    out=$(consent_wait "$secs"); rc=$?
    reads=$(wc -l <"$d/reads")
    [[ $nap != 0 ]] && (( reads <= 4 )) && reads=by-time
    printf 'rc:%s reads:%s%s' "$rc" "$reads" "$([[ $out == *"gave up waiting ${secs}s"* ]] && echo ' gave-up')" )
}
CW_COUNTING='{"guide":{"logoConsentReady":false,"confirmKind":"logos"}}'
is "key-scenario's consent_wait, driven: it returns when the count is ready, when the consent dialog is no longer up as the REAL guide reads that (confirmKind remove), and at once over a tree from before the round; a state that cannot be read or holds neither field is waited out; and it gives up, saying so, by wall time" \
   "$(cw_run 20 0 "$CW_COUNTING" "$CW_COUNTING" '{"guide":{"logoConsentReady":true,"confirmKind":"logos"}}') | $(cw_run 20 0 '{"guide":{"logoConsentReady":false,"confirmKind":"remove"}}') | $(cw_run 20 0 '{"guide":{"logoConsentReady":null,"confirmKind":"logos"}}') | $(cw_run 1 0.5 'not json' "$CW_COUNTING") | $(cw_run 1 0.5 '{"guide":{}}')" \
   "rc:0 reads:3 | rc:0 reads:1 | rc:0 reads:1 | rc:1 reads:by-time gave-up | rc:1 reads:by-time gave-up"
# Round 10 (Y4): the stored entry's showLogos is read through hostEntry's
# storedShowLogos, which HarnessLib.storedOwnedValue answers for the two
# OWNED keys only -- a retired URL key reads null through it -- and Y4 is
# the check that reads it. Driven, not grepped: the function itself.
is "HarnessLib.storedOwnedValue reads an owned key as stored and never a retired URL key, and key-scenario's Y4 reads it" \
   "$(node -e '
const L = require(process.argv[1])
const e = { showLogos: false, sourceKey: "12e22d28", playlistUrl: "http://u:p@h/x", epgUrl: "http://h/g" }
console.log([L.storedOwnedValue(e, "showLogos"), L.storedOwnedValue(e, "sourceKey"), L.storedOwnedValue(e, "playlistUrl"), L.storedOwnedValue(e, "epgUrl"), L.storedOwnedValue({}, "showLogos")].map(String).join(" "))
' "$ROOT/scripts/dev-harness/harness-lib.js" 2>&1) $(qa_count "qa_json_field \"d\['storedShowLogos'\]\"" "$KS")" "false 12e22d28 null null null 1"
# F-HARNESS-86 (2026-11-01): since D-SINK-48 a new source's key is random,
# so key-scenario LEARNS a key from the record holding a URL rather than
# predicting key_of(URL) -- in memory (shell.qml's keyOfUrl) and in
# state.json (its file_key), both through HarnessLib.sourceKeysByUrl -- and
# grades a new key by HarnessLib.newKeyKind. Both driven here with the
# repository's model: the lookup normalizes the URL as an entry's is (the
# whitespace-wrapped and file:// forms find the bare path's record), matches
# the whole URL (a record for a longer path is not it), answers [] for none
# and for no list; the kind tells a random key from the URL's hash (with
# and without a -N suffix), a missing one and a malformed one. Seen red
# with the lookup comparing the raw URL (`|||`: neither the wrapped nor the
# file:// form finds its record) and with the kind comparing the
# un-normalized URL (`random random hash ...`: the wrapped URL's own hash
# read as random).
# rc-keyfix (2026-11-01, the recheck): the lookup also finds a record whose
# OWN url is a wrapped form of the URL (the model failed to normalize it),
# so a count of "no record for B" cannot be met by one; the kind answers
# "reused" for a key the caller names as already held (the seeds'), and
# "hash" still wins over it. Seen red on lane-keyfix's harness-lib
# (`aaaaaaaa|bbbbbbbb|||`: the wrapped record unseen; `... malformed random
# hash`: the mirror's key read as a new random one).
is "HarnessLib.sourceKeysByUrl answers the keys of the records holding a URL, normalized as an entry's is, and nothing else (F-HARNESS-86, driven)" \
   "$(node -e '
const M = require(process.argv[1]); const H = require(process.argv[2])
const src = [{ key: "aaaaaaaa", url: "/tmp/qa-lib-test/a.m3u" }, { key: "bbbbbbbb", url: "/tmp/qa-lib-test/b.m3u" }, { key: "cccccccc", url: "/tmp/qa-lib-test/a.m3u.bak" }, null, { key: "dddddddd", url: "  /tmp/qa-lib-test/c.m3u\t" }]
console.log([H.sourceKeysByUrl(M, src, "  /tmp/qa-lib-test/a.m3u "), H.sourceKeysByUrl(M, src, "file:///tmp/qa-lib-test/b.m3u"), H.sourceKeysByUrl(M, src, "/tmp/qa-lib-test/none.m3u"), H.sourceKeysByUrl(M, undefined, "/tmp/qa-lib-test/a.m3u"), H.sourceKeysByUrl(M, src, "/tmp/qa-lib-test/c.m3u")].map(function (k) { return k.join(",") }).join("|"))
' "$(qa_model_files "$ROOT" | head -n 1)" "$ROOT/scripts/dev-harness/harness-lib.js" 2>&1)" "aaaaaaaa|bbbbbbbb|||dddddddd"
is "HarnessLib.newKeyKind tells a new random key from the URL's hash, a missing key and a malformed one (F-HARNESS-86, driven)" \
   "$(node -e '
const M = require(process.argv[1]); const H = require(process.argv[2])
const url = "/tmp/qa-lib-test/a.m3u"; const hash = M.sourceKey(M.normalizeSourceUrl(url, { origin: "cli" }))
const other = (hash[0] === "0" ? "1" : "0") + hash.slice(1)
console.log([H.newKeyKind(M, other, url), H.newKeyKind(M, hash, " " + url + " "), H.newKeyKind(M, hash + "-2", url), H.newKeyKind(M, "", url), H.newKeyKind(M, "NOTAKEY", url), H.newKeyKind(M, other, url, [hash, other]), H.newKeyKind(M, hash, url, [hash])].join(" "))
' "$(qa_model_files "$ROOT" | head -n 1)" "$ROOT/scripts/dev-harness/harness-lib.js" 2>&1)" "random hash hash none malformed reused hash"
# Round 9 (Q): the slow listener holding the probe open is the scenario's
# own, its pid read from the LISTENER (ss -ltnp on its port, never `$!`, the
# rule the round-2 live pass learned), and cleanup() kills that pid on every
# exit. R27c (2026-10-20) adds B37's, the same shape: 1 -> 2 readers.
# [Amended 2026-12-05, F-HARNESS-114's rule-15 sibling (lane-h148): the
# expectation "2 1" is unchanged. OLD: cleanup's line was counted as
# `kill -TERM "$SLOW_PID"`, which TERMed the pid the listener names
# unchecked. NEW: it is counted as `kill_slow "${SLOW_PID:-}"`, which TERMs
# it only through qa_signal_named against `$WORK/slow`; tests/test_cage_stop.py
# (ListenerStops) drives kill_slow and the cleanup against a stranger and a
# named stand-in.]
is "key-scenario's Q and B37 read their slow listener's pid from ss -ltnp and cleanup kills that pid" \
   "$(qa_count '^  SLOW_PID=""; for \(\(i = 0; i < 50; i\+\+\)\); do SLOW_PID=\$\(ss -ltnp 2>/dev/null \| grep ":\$SLOW_PORT "' "$KS") $(awk '/^cleanup\(\) \{/,/^\}/' "$KS" | grep -cE 'kill_slow "\$\{SLOW_PID:-\}"')" "2 1"
# The two one-decision mutations the round-4 checks were seen red against
# are PATCH FILES under spikes/key-mutations/ (the lead's ruling: never a
# branch that can be merged by accident). Each must still APPLY to this
# tree -- `git apply --check` is the call -- and the header cites them by
# file, not by the deleted branch names.
KM="$ROOT/scripts/dev-harness/spikes/key-mutations"
# Round 13 adds two: r23a-no-rearm.patch, the lift's notice re-arm deleted,
# which B9 and the R23a node pins were seen red against, and
# r23e-editable-field.patch, a form field made editable, which B13's
# editable-input census was seen red against.
# Round 14 adds r24g-no-kill.patch, the start-up watchdog's KILL deleted,
# which B17 and the R24g node pins were seen red against (F-HARNESS-24),
# and re-made d3-save-parked and r14-no-return for R24a's new shape of the
# same two decisions.
# Round 15 adds six (R25a, R25b, R25d / F-HARNESS-26): r25a-keep-landed
# and r25a-clear-every-saved (the own-write record kept past a landed save,
# and cleared mid-burst), r25b-silent-drop (a cap drop not told), and the
# round-14 lens's two survivors as patches, r25d-a5-base-not-moved and
# r25d-a7-no-inflight-half, and r25d-no-reload-on-change (stateFile deaf
# to a change: B21's red).
# R26 (2026-10-16) adds four, the decisions B23..B31 and the R26 node pins
# were seen red against: r26a-no-read (the read before a write deleted),
# r26b-no-defer (a save asked for inside a handler written there),
# r26a-no-verb-recheck (a source verb's re-read of a liftable no-write mode
# deleted) and r26d-periodic-reload (the 2 s reload R26d refused, B31's
# idle half: no tree before it reloads while idle); and re-made r25a-keep-landed and r25a-clear-every-saved, whose
# hunks R26b's handler-depth count re-indented -- the same two decisions.
# F4 (2026-10-16, lane-clean-f1) adds two, the read's 2 s bound the review
# found nothing observing: r26a-watchdog-20ms (`interval: 2000` made 20)
# and r26a-watchdog-no-interval (the line deleted: Qt's default 1000 ms),
# which the node pin "the read's bound is 2 s" was seen red against.
# R27a (2026-10-20, lane-sweep-a1) adds two: r27a-no-wait (the plan's wait
# put back to R26's skipped read) and r27a-wait-never-released (the held
# save never asked again), which B33 and the R27a node pins were seen red
# against; and re-made r25a-keep-landed, r26a-no-read, r26b-no-defer and
# r26d-periodic-reload, whose hunks R27a's lines moved -- the same decisions.
# P23 lane A (2026-10-24, lane-p23-state) re-made r25a-clear-every-saved,
# r25b-silent-drop, r25d-a5-base-not-moved and r25d-a7-no-inflight-half,
# whose hunks D-SRC-39's outcome call and D-SRC-33 / D-SRC-43's lines in
# mergeForeignText moved -- the same four decisions.
# P23 lane A2 (2026-10-24, lane-p23-state) re-made r25d-a7-no-inflight-half,
# whose context carried the lastPersistFailure clear that lane A2 removed
# from mergeForeignText (D-SRC-67, lane A's second finding: a write-only
# property) -- the same decision.
# D-SINK-103 (2026-11-14, dsink103) re-made r25a-keep-landed, r26a-no-read
# and r27a-no-wait, whose context the `state private` step before every
# write moved -- the same decisions. The two that skip the READ now send the
# write through `state private` as the read's finish does, so each still
# removes the read and nothing else (node over each, QA-RESULTS
# "D-SINK-103").
# D-STATE-11 (2026-11-21, the lead at merge) re-made r25a-keep-landed and
# r25d-a7-no-inflight-half, whose context the statePrivateTold clear moved
# -- the same decisions (node over each: 24 failures and 0, as before).
# D-REL-16 (2026-11-25, lane-l3b) adds l3-bar-no-report, the bar's report
# of its build stamp deleted, which B44 (the BUILD segment) is to be seen
# red against in the display lane's run.
# D-A11Y-15 (2026-11-28, the daily run) re-made l3-bar-no-report, whose
# context the bar's onServiceChanged block moved -- the same decision
# (tests/test_bar_shown_names.py over it: the reported map is empty).
# D-SRC-90 (2026-12-16, the daily run) re-made r25a-keep-landed,
# r25b-silent-drop and r25d-a5-base-not-moved, whose context the owed
# migration notices' tell moved -- the same one-line decisions, byte for
# byte (git apply --check over each).
is "all twenty key-mutation patches still apply to this tree (git apply --check)" \
   "$(for km_p in d3-save-parked r14-no-return r23a-no-rearm r23e-editable-field r24g-no-kill r25a-keep-landed r25a-clear-every-saved r25b-silent-drop r25d-a5-base-not-moved r25d-a7-no-inflight-half r25d-no-reload-on-change r26a-no-read r26b-no-defer r26a-no-verb-recheck r26d-periodic-reload r26a-watchdog-20ms r26a-watchdog-no-interval r27a-no-wait r27a-wait-never-released l3-bar-no-report; do git -C "$ROOT" apply --check "$KM/$km_p.patch" >/dev/null 2>&1; printf '%s ' $?; done)" "0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 "
is "and the key-mutations folder holds exactly those twenty" "$(ls "$KM"/*.patch 2>/dev/null | wc -l | tr -d ' ')" "20"
# 2 -> 3 on 2026-10-16: R26's --baseline footer sentence cites
# d3-save-parked.patch too (its 76 / 53 since every save reads first).
is "key-scenario and the README cite the patch files and no mutation branch" \
   "$(qa_count 'd3-save-parked\.patch|r14-no-return\.patch' "$KS") $(qa_count 'mut-(d3-save-parked|r14-no-return)' "$KS") $(qa_count 'mut-(d3-save-parked|r14-no-return)' "$ROOT/scripts/dev-harness/README.md")" "3 0 0"
# run.sh clean on the directory a signalled F leaves: DRIVEN. The old
# `rm -rf` stopped on the 0500 directory's state.json and left it.
km_clean=$TMP/clean0500; mkdir -p "$km_clean/state/omarchy-iptv"; echo '{}' >"$km_clean/state/omarchy-iptv/state.json"
chmod 0500 "$km_clean/state/omarchy-iptv"
OMARCHY_IPTV_HARNESS_DIR=$km_clean "$ROOT/scripts/dev-harness/run.sh" clean >/dev/null 2>&1; km_rc=$?
is "run.sh clean removes a state directory a signalled F left 0500" \
   "$km_rc $([[ -e $km_clean/state ]] && echo left || echo gone)" "0 gone"
chmod -R u+rwX "$km_clean" 2>/dev/null; rm -rf "$km_clean"
# DQ-B17 (round 6): an rm that fails for a reason the chmod does not reach
# -- here the harness directory itself 0500, which clean deliberately
# never chmods -- is REPORTED, with a non-zero exit, and `cleaned` is not
# printed. The old verb printed `[run.sh] cleaned` with rc 0 and left it.
km_clean=$TMP/clean-parent; mkdir -p "$km_clean/state/omarchy-iptv"; chmod 0500 "$km_clean"
km_out=$(OMARCHY_IPTV_HARNESS_DIR=$km_clean "$ROOT/scripts/dev-harness/run.sh" clean 2>&1); km_rc=$?
is "run.sh clean reports an rm it could not complete and exits non-zero (never 'cleaned')" \
   "$km_rc $(grep -c 'cleaned' <<<"$km_out") $(grep -c 'could not remove' <<<"$km_out") $([[ -e $km_clean/state ]] && echo left || echo gone)" "1 0 1 left"
chmod -R u+rwX "$km_clean" 2>/dev/null; rm -rf "$km_clean"
# DQ-B14 (round 4): a background writer's `>` racing a reader that trusts a
# non-empty file. sources-scenario clears silent.port before its listener
# starts (f54f408); rewind-scenario's fixture directory under the SHARED
# harness directory is cleared before anything writes into it, at column
# zero (the indented one is cleanup's).
is "rewind-scenario clears its fixture directory before its listener and ffmpeg write into it" \
   "$(qa_count '^rm -rf "\$FIX"$' "$ROOT/scripts/dev-harness/rewind-scenario.sh") $(qa_count '^rm -f "\$SCRATCH/silent\.port" "\$SCRATCH/silent\.err"$' "$SS")" "1 1"
# Its 77 path, DRIVEN rather than grepped: with the cage binary pointed at
# nothing it must refuse with 77 from both modes, name the tool as its first
# line out, start nothing, and leave no transcript -- the refusal sits above
# qa_transcript_start, and this is what observes that.
CLT=$TMP/clip77; mkdir -p "$CLT"
cl_out=$(CLIP_CAGE_BIN=/nonexistent/cage OMARCHY_IPTV_HARNESS_DIR="$CLT/h" "$CLS" check-tree 2>&1); cl_st=$?
is "a machine without cage answers 77 from clip check-tree, never 0" "$cl_st" "77"
is "and names the tool it lacks as the first line out" \
   "$(printf '%s\n' "$cl_out" | head -1)" "SKIP clip-scenario: /nonexistent/cage is not on PATH"
cl_out=$(CLIP_CAGE_BIN=/nonexistent/cage OMARCHY_IPTV_HARNESS_DIR="$CLT/h" "$CLS" live 2>&1); cl_st=$?
is "and the same 77 from live, above the transcript" "$cl_st" "77"
is "so a run that observed nothing leaves no transcript behind" \
   "$([[ -d $CLT/h/transcripts ]] && ls "$CLT/h/transcripts" | wc -l | tr -d ' ' || echo 0)" "0"
# And the one that lost its evidence, by name, so this cannot be refactored
# into a rule that happens to exclude it again.
is "m3-scenario.sh, the run F-M3-1 happened to, writes one" \
   "$(qa_count '^qa_transcript_start m3 \|\| exit 2$' "$ROOT/scripts/dev-harness/m3-scenario.sh")" "1"
# rewind-scenario.sh's R18 must sweep the SHARED transcript now, not the
# $WORK/run.out its own cleanup() deletes.
RW="$ROOT/scripts/dev-harness/rewind-scenario.sh"
is "R18 sweeps the shared transcript" "$(qa_count 'qa_leak_scan .PASS\|FAIL. .*"\$QA_TRANSCRIPT"' "$RW")" "1"
is "and the run.out it used to sweep, which cleanup deletes, is gone" \
   "$(qa_count 'RUNOUT' "$RW")" "0"
is "R18 syncs before it sweeps" "$(qa_count '^if qa_transcript_sync ' "$RW")" "1"

# ============================================================== the floor

# ================================ the focus guard's decision table (F-M3-1 a)

section "qa_target_nested: the desk is the socket its signature's own lock names (F-HARNESS-47)"

# One predicate decides where a harness is pointed, for run.sh's harness_env
# (what the shell, helper and player may inherit) and for qa_key_skippable
# (whether a refused key is the display's doing). Driven over a runtime
# directory built here: a Hyprland lock in the shape 0.56.2 writes (pid,
# then the session's Wayland socket name), so nothing reads the owner's.
TN="$TMP/tn"; mkdir -p "$TN/hypr/tnsig"
printf '4242\nwayland-tn\n' >"$TN/hypr/tnsig/hyprland.lock"
tn() {   # [TNSIG=<sig>] [TNWLR=<renderer>] tn <wayland-display> -> the predicate's status
  ( unset WLR_BACKENDS WLR_RENDERER HYPRLAND_INSTANCE_SIGNATURE
    [[ -n ${TNSIG:-} ]] && export HYPRLAND_INSTANCE_SIGNATURE=$TNSIG
    [[ -n ${TNWLR:-} ]] && export WLR_RENDERER=$TNWLR
    qa_target_nested "$1" "$TN"; echo $? )
}
is "the socket the signature's lock names is the session's own (1)" "$(TNSIG=tnsig tn wayland-tn)" "1"
is "and so is that socket's absolute path" "$(TNSIG=tnsig tn "$TN/wayland-tn")" "1"
is "another socket, the same signature inherited, is NESTED (0): the F-HARNESS-47 case" "$(TNSIG=tnsig tn wayland-cage)" "0"
is "no signature: nothing shows the target is the session's, so nested" "$(tn wayland-tn)" "0"
is "a signature that names no instance is nested" "$(TNSIG=nosuch tn wayland-tn)" "0"
is "a signature that is a path is never followed out of hypr/" "$(TNSIG=../hypr/tnsig tn wayland-tn)" "0"
is "a cage's child (WLR_RENDERER inherited) is nested whatever socket it names" "$(TNSIG=tnsig TNWLR=pixman tn wayland-tn)" "0"

section "run.sh key/type: the focus guard, decided from a stubbed reply"

# The first review of the guard found that NOTHING in the gate could go red for
# any of it: the lane's red proofs were real but lived in a rig that left with
# the lane, so the next author to delete the `open` check or swap `activeFocus`
# for `focus` would get a green gate. This section is that gap closed.
#
# What it exercises is run.sh's own DECISION from a reply, not whether
# focusSnapshot measures the reply correctly -- `qs` is stubbed, so the
# transport is not under test here. The live half (a real Quickshell answering
# focusState) is in docs/QA-RESULTS.md with the day's measurements; it cannot
# run in the gate, which holds no display.
#
# run.sh derives its ROOT from its own path, so the REAL file is executed and
# only the two programs it shells out to are stubbed on PATH. Nothing here can
# reach the live install or a harness the operator has running: the scratch
# directory is this test's $TMP.
FG=$TMP/fg; mkdir -p "$FG/bin" "$FG/h/root"; : >"$FG/h/root/shell.qml"
cat >"$FG/bin/wtype" <<'FG_WTYPE'
#!/bin/bash
echo "$@" >>"$WTYPE_LOG"
FG_WTYPE
chmod +x "$FG/bin/wtype"

# F-HARNESS-85: the host's own lock query, stubbed. Omarchy 4 locks with the
# shell, not hyprlock, and run.sh asks `omarchy-hyprland-session-locked` when
# the keys go to the session's own Hyprland. The stub answers what
# $FG/lock.rc holds (1, "unlocked", unless a case says otherwise) and logs
# each call, so a desk case below never reaches the real host's query.
cat >"$FG/bin/omarchy-hyprland-session-locked" <<FG_LOCKQ
#!/bin/bash
echo asked >>"$FG/lock.calls"
rc=\$(cat "$FG/lock.rc" 2>/dev/null || echo 1)
[[ \$rc == hang ]] && { sleep 30; exit 1; }
exit "\$rc"
FG_LOCKQ
chmod +x "$FG/bin/omarchy-hyprland-session-locked"
echo 1 >"$FG/lock.rc"

# $1 = what the stub qs writes to stdout, $2 = a line for stderr ("" for none),
# $3 = the stub's exit code. Writes the reply, then runs the verb. Every call
# the stub receives is logged, so the ROUTING (which config root was asked) is
# observable and not just the verdict.
fg_stub() {
  { printf '#!/bin/bash\n'
    printf 'printf "%%s\\n" "$*" >>%q\n' "$FG/qs.argv"
    [[ -n $2 ]] && printf 'echo %q >&2\n' "$2"
    printf 'cat <<%s\n%s\nSTUB_EOF\n' "'STUB_EOF'" "$1"
    printf 'exit %s\n' "$3"
  } >"$FG/bin/qs"
  chmod +x "$FG/bin/qs"
}
# Runs `run.sh <verb...>` against the stub and echoes "<exit> <wtype-calls>".
# fg_run starts from an UNPRIMED shell (F-HARNESS-1's per-shell state);
# fg_run_keep leaves whatever the previous call left, which is how the primer's
# bookkeeping across two invocations is observed.
fg_run_keep() {
  : >"$FG/wtype.log"
  : >"$FG/qs.argv"
  WTYPE_LOG=$FG/wtype.log PATH="$FG/bin:$PATH" OMARCHY_IPTV_HARNESS_DIR=$FG/h \
    timeout 20 "$ROOT/scripts/dev-harness/run.sh" "$@" >"$FG/out" 2>&1
  printf '%s %s\n' "$?" "$(wc -l <"$FG/wtype.log")"
}
fg_run() {
  rm -f "$FG"/h/primed*
  fg_run_keep "$@"
}
FG_OPEN='{"ok":true,"error":"","open":true,"keyboard":true,"role":"catcher","item":"PanelKeyCatcher","blocked":false,"window":"layer","scanned":326,"exhausted":false,"windowActive":true,"windowVisible":true}'
# The two integers in that reply are the lead's live reading of the real guide
# on 2026-10-06 (220 visits closed, 326 open), not invented ones -- but nothing
# in this section MEASURES them: `qs` is a stub, so every field here is a value
# this file chose. Read them as the inputs to a decision, never as evidence
# about the guide's tree.

# A focused guide passes, and the key reaches wtype. Two calls, not one: the
# F-HARNESS-1 shift primer is the first, the caller's key the second.
fg_stub "$FG_OPEN" "" 0
is "a focused guide passes and the key reaches wtype" "$(fg_run key j)" "0 2"
is "and the argv is passed through untouched" "$(tail -1 "$FG/wtype.log")" "j"

# THE P1 REGRESSION. The guard used to read stdout and stderr together, so one
# diagnostic line from qs made every key refuse -- invisibly, because every
# call site drops the status. This is the check that goes red if the streams are
# ever merged again.
fg_stub "$FG_OPEN" "QSDIAG: a diagnostic on stderr" 0
is "a diagnostic on qs's STDERR does not turn a focused guide into a refusal" "$(fg_run key j)" "0 2"

fg_stub "${FG_OPEN/\"open\":true/\"open\":false}" "" 0
is "a CLOSED guide refuses and types nothing" "$(fg_run key j)" "3 0"
ck "and the refusal says which of the two it was" 'grep -q "the guide is CLOSED" "$FG/out"'

fg_stub "${FG_OPEN/\"keyboard\":true/\"keyboard\":false}" "" 0
is "an open guide whose keyboard is elsewhere refuses" "$(fg_run key j)" "3 0"
ck "and says so, rather than naming the closed case" 'grep -q "ANOTHER SURFACE holds the keyboard" "$FG/out"'

# F-M3-24: an item inside the guide holding focus is not the guide holding the
# keyboard. Under a headless cage the guide's layer window never maps, its
# catcher still read activeFocus true, and this table passed it: the reply
# below is the one measured there (keyboard true, windowActive false), and on
# b43c4a4's run.sh it answered "0 2" -- a primer and the key, typed into
# whatever cage had focused. Refused now, tagged with the class a scenario
# may SKIP, and the tag is the shared name, read from qa-lib.sh here.
fg_stub "${FG_OPEN/\"windowActive\":true/\"windowActive\":false}" "" 0
is "an open guide whose WINDOW is inactive refuses, though its catcher holds focus" "$(fg_run key j)" "3 0"
ck "and says the compositor has not given the window the keyboard, with the shared tag" \
   'grep -q "has not given the guide.s WINDOW the keyboard" "$FG/out" && grep -qF "($QA_KEY_WINDOW_INACTIVE)" "$FG/out"'
is "type refuses the inactive window up front, nothing typed" "$(fg_run type sky)" "3 0"
is "--to-compositor still sends past an inactive window, the chord only" "$(fg_run key --to-compositor -k Escape)" "0 1"
# F-HARNESS-54 (1): the refusal's words, by window kind, keyboard and where
# the keys go. The `--window floating` hint is advice for ONE case -- the
# production layer window on a nested compositor, which cannot map it -- and
# was printed for a guide already floating and for a desk FAIL as well. The
# target is the hermetic runtime above (the session's socket wayland-tn, a
# cage at wayland-cage, the signature inherited either way), and a stand-in
# NAMED mpv bound to this harness's socket is the player that takes the
# keyboard when it maps (QA-RESULTS "F-M3-24"). On e243c29's run.sh every
# one of these carried the cage hint and none named a player.
fg_word() {   # fg_word <desk|cage> <reply> -> "<exit> <wtype calls>", the refusal in $FG/out
  fg_stub "$2" "" 0
  HYPRLAND_INSTANCE_SIGNATURE=tnsig XDG_RUNTIME_DIR=$TN WAYLAND_DISPLAY=wayland-${1/desk/tn} fg_run key j
}
FG_FLOAT_LOST=${FG_OPEN/\"keyboard\":true/\"keyboard\":false}
FG_FLOAT_LOST=${FG_FLOAT_LOST/\"window\":\"layer\"/\"window\":\"floating\"}
FG_FLOAT_LOST=${FG_FLOAT_LOST/\"windowActive\":true/\"windowActive\":false}
is "the layer window on a nested compositor: refused" "$(fg_word cage "${FG_OPEN/\"windowActive\":true/\"windowActive\":false}")" "3 0"
ck "with the cage hint, the tag and the item that still holds focus" \
   'grep -q "start the harness with --window floating there" "$FG/out" && grep -qF "($QA_KEY_WINDOW_INACTIVE)" "$FG/out" && grep -q "whatever item inside the guide holds focus" "$FG/out"'
is "a FLOATING window whose keyboard was taken: refused" "$(fg_word cage "$FG_FLOAT_LOST")" "3 0"
ck "without the cage hint (it is already floating), naming no player when none is up" \
   '! grep -q -- "--window floating" "$FG/out" && grep -q "no player of this harness is up" "$FG/out" && grep -q "no item inside the guide holds focus either" "$FG/out" && grep -qF "($QA_KEY_WINDOW_INACTIVE)" "$FG/out"'
fw_bin="$TMP/fw-bin"; mkdir -p "$fw_bin"
printf '#!/bin/bash\nwhile :; do sleep 0.1; done\n' >"$fw_bin/mpv"; chmod +x "$fw_bin/mpv"
"$fw_bin/mpv" "--input-ipc-server=$FG/h/runtime/omarchy-iptv/mpv.sock" >/dev/null 2>&1 & fw_player=$!
for ((fw_i = 0; fw_i < 50; fw_i++)); do [[ $(qa_cmdline "$fw_player" 2>/dev/null) == *input-ipc-server* ]] && break; sleep 0.1; done
is "and with this harness's player up: refused" "$(fg_word cage "$FG_FLOAT_LOST")" "3 0"
ck "naming the surface that holds the keyboard: the player, by pid" \
   'grep -q "this harness.s player is up (mpv pid $fw_player)" "$FG/out" && ! grep -q -- "--window floating" "$FG/out"'
kill "$fw_player" 2>/dev/null; wait "$fw_player" 2>/dev/null
is "the layer window on the session's OWN compositor (a desk FAIL): refused" "$(fg_word desk "${FG_OPEN/\"windowActive\":true/\"windowActive\":false}")" "3 0"
ck "with no cage hint: the guide is named as failing to take the keyboard" \
   '! grep -q -- "--window floating" "$FG/out" && grep -q "this is the guide failing to take it, not the display" "$FG/out" && grep -qF "($QA_KEY_WINDOW_INACTIVE)" "$FG/out"'
# F-HARNESS-60: on the desk the guide's layer window turns active up to a
# second AFTER the guide reports open (read on the owner's Hyprland,
# 2026-10-27: false at the first reply with open true, true 1.1 s later), and
# the guard asked once, so a key sent in that gap was refused and, on the
# desk, graded FAIL. The guard now asks again for a bounded time while the
# keyboard is the guide's and its window inactive, on the session's own
# compositor only: under a cage that reading never changes and is the SKIP.
# fg_stub_late's qs answers $2 for its first $1 focusState calls and $3 from
# then on, and counts them, so "it waited" is the stub's own count and not a
# clock. On f2668e3's run.sh the first case reads "3 0 1": refused at once.
fg_stub_late() {   # fg_stub_late <early calls> <early reply> <late reply>
  echo 0 >"$FG/late.n"
  { printf '#!/bin/bash\n'
    printf 'printf "%%s\\n" "$*" >>%q\n' "$FG/qs.argv"
    printf 'n=$(cat %q); n=$((n + 1)); echo "$n" >%q\n' "$FG/late.n" "$FG/late.n"
    printf 'if (( n <= %s )); then cat <<%s\n%s\nSTUB_EOF\n' "$1" "'STUB_EOF'" "$2"
    printf 'else cat <<%s\n%s\nSTUB_EOF\nfi\n' "'STUB_EOF'" "$3"
    printf 'exit 0\n'
  } >"$FG/bin/qs"
  chmod +x "$FG/bin/qs"
}
fg_late() {   # fg_late <desk|cage> <settle tenths or ""> <verb...> -> "<exit> <wtype calls> <focusState asks>"
  local where=$1 tenths=$2 out; shift 2
  if [[ -n $tenths ]]; then
    out=$(HYPRLAND_INSTANCE_SIGNATURE=tnsig XDG_RUNTIME_DIR=$TN WAYLAND_DISPLAY=wayland-${where/desk/tn} \
          OMARCHY_IPTV_FOCUS_SETTLE_TENTHS=$tenths fg_run "$@")
  else   # run.sh's own default bound
    out=$(unset OMARCHY_IPTV_FOCUS_SETTLE_TENTHS
          HYPRLAND_INSTANCE_SIGNATURE=tnsig XDG_RUNTIME_DIR=$TN WAYLAND_DISPLAY=wayland-${where/desk/tn} fg_run "$@")
  fi
  printf '%s %s\n' "$out" "$(cat "$FG/late.n")"
}
FG_INACTIVE=${FG_OPEN/\"windowActive\":true/\"windowActive\":false}
fg_stub_late 2 "$FG_INACTIVE" "$FG_OPEN"
is "the desk, the window active at the third ask: the guard waits, then the key is sent" \
   "$(fg_late desk "" key j)" "0 2 3"
fg_stub_late 2 "$FG_INACTIVE" "$FG_OPEN"
is "under a cage the same replies refuse at the first ask: no wait where the window cannot map" \
   "$(fg_late cage "" key j)" "3 0 1"
fg_stub_late 2 "$FG_INACTIVE" "$FG_OPEN"
is "the wait is a lever: at 0 tenths the desk refuses at the first ask too" \
   "$(fg_late desk 0 key j)" "3 0 1"
fg_stub_late 2 "${FG_INACTIVE/\"keyboard\":true/\"keyboard\":false}" "$FG_OPEN"
is "no item of the guide holds focus: nothing to wait for, refused at the first ask" \
   "$(fg_late desk "" key j)" "3 0 1"
fg_stub_late 2 "${FG_INACTIVE/\"open\":true/\"open\":false}" "$FG_OPEN"
is "a closed guide is not waited for either" "$(fg_late desk "" key j)" "3 0 1"
fg_stub_late 2 "${FG_OPEN/\"windowActive\":true/\"windowActive\":null}" "$FG_OPEN"
is "nor a window whose state the harness could not read: only an observed false is the gap" \
   "$(fg_late desk "" key j)" "3 0 1"
fg_stub_late 9999 "$FG_INACTIVE" "$FG_OPEN"
fh60_t0=${EPOCHREALTIME/[.,]/}
fh60_got=$(fg_late desk 6 key j)
fh60_ms=$(( (${EPOCHREALTIME/[.,]/} - fh60_t0) / 1000 ))
ck "a window that never turns active is refused once the bound is over, asked more than once (got '$fh60_got' in $fh60_ms ms)" \
   '[[ ${fh60_got% *} == "3 0" ]] && (( ${fh60_got##* } > 1 )) && (( fh60_ms >= 600 && fh60_ms < 15000 ))'
ck "and the refusal says how long it waited, with the desk's words and the tag" \
   'grep -q "still inactive after 0.6 s of asking" "$FG/out" && grep -q "this is the guide failing to take it, not the display" "$FG/out" && grep -qF "($QA_KEY_WINDOW_INACTIVE)" "$FG/out"'
fg_stub_late 2 "$FG_INACTIVE" "${FG_OPEN/\"open\":true/\"open\":false}"
is "the last reply is the one judged: a guide that closed while the guard waited refuses" \
   "$(fg_late desk "" key j)" "3 0 3"
ck "as closed" 'grep -q "the guide is CLOSED" "$FG/out"'
fg_stub_late 2 "$FG_INACTIVE" "$FG_OPEN"
# type's read-back is not stubbed here, so it ends 1 ("not what was typed");
# what is read is that the guard no longer refuses it up front with 3.
fh60_type=$(fg_late desk "" type sky)
ck "type waits the same way up front: past the guard, its keys sent (got '$fh60_type')" \
   '[[ ${fh60_type%% *} != 3 ]] && ! grep -q "REFUSED: the compositor has not given" "$FG/out" && grep -q sky "$FG/wtype.log"'

# A reply that does not say is not a yes: a harness from before this field,
# or a null the snapshot could not read. Refused as "cannot tell", UNtagged,
# so no scenario can turn it into a SKIP.
fg_stub "${FG_OPEN/,\"windowActive\":true/}" "" 0
is "a reply with no windowActive refuses (fail closed)" "$(fg_run key j)" "3 0"
ck "as 'cannot tell', without the SKIP tag" 'grep -q "so I cannot tell" "$FG/out" && ! grep -qF "($QA_KEY_WINDOW_INACTIVE)" "$FG/out"'
fg_stub "${FG_OPEN/\"windowActive\":true/\"windowActive\":null}" "" 0
is "and so does a null one" "$(fg_run key j)" "3 0"

# F-HARNESS-85 (2026-11-16): the lock guard asks the host. Until this day the
# guard was `pgrep -x hyprlock` alone, which on Omarchy 4 can never fire, and
# every case below but the unlocked one typed: "0 2" where "3 0" stands. The
# target is fg_word's hermetic runtime; the reply is a focused guide, so the
# lock is the only thing that can refuse.
fg_lock() {   # fg_lock <desk|cage> <stub answer> <verb...> -> "<exit> <wtype calls> <host asked 0|1>"
  local where=$1 out; echo "$2" >"$FG/lock.rc"; shift 2
  : >"$FG/lock.calls"
  fg_stub "$FG_OPEN" "" 0
  out=$(HYPRLAND_INSTANCE_SIGNATURE=tnsig XDG_RUNTIME_DIR=$TN WAYLAND_DISPLAY=wayland-${where/desk/tn} fg_run "$@")
  echo 1 >"$FG/lock.rc"
  printf '%s %s\n' "$out" "$([[ -s $FG/lock.calls ]] && echo 1 || echo 0)"
}
is "the desk, the host says unlocked: the key is sent, and the host WAS asked" "$(fg_lock desk 1 key j)" "0 2 1"
is "the desk, the host says a session lock is held: refused, nothing typed" "$(fg_lock desk 0 key j)" "3 0 1"
ck "and the refusal says LOCKED, with no escape hatch" 'grep -q "key REFUSED: the screen is LOCKED" "$FG/out" && grep -q "no escape hatch" "$FG/out"'
is "--to-compositor does not pass a lock" "$(fg_lock desk 0 key --to-compositor -k Escape)" "3 0 1"
is "type refuses a lock too" "$(fg_lock desk 0 type sky)" "3 0 1"
ck "worded as type's" 'grep -q "type REFUSED: the screen is LOCKED" "$FG/out"'
is "the host's own 'undetermined' (2) is a refusal, never an unlocked" "$(fg_lock desk 2 key j)" "3 0 1"
ck "and it says it cannot tell, not that it is locked" 'grep -q "I cannot tell whether the screen is locked" "$FG/out" && ! grep -q "the screen is LOCKED" "$FG/out"'
is "any other answer from the host is a refusal" "$(fg_lock desk 7 key j)" "3 0 1"
is "a host query that does not answer is a refusal, inside its 5 s bound" "$(fg_lock desk hang key j)" "3 0 1"
is "toward a nested compositor the desk's lock is not asked, and the key is sent" "$(fg_lock cage 0 key j)" "0 2 0"
# No host query at all. The real one sits in /usr/bin beside every tool
# run.sh needs (and under the host's own bin), so a directory cannot simply
# be dropped from PATH: PATH becomes a mirror of /usr/bin, links to
# everything there but the query and hyprlock, and OMARCHY_PATH names an
# empty tree. The only copies left are the ones a case installs.
mkdir -p "$FG/mirror"
find /usr/bin -maxdepth 1 -mindepth 1 ! -name omarchy-hyprland-session-locked ! -name hyprlock -exec ln -s -t "$FG/mirror" {} +
fl_path=$FG/mirror
mkdir -p "$FG/nohost" "$FG/old/bin"
mv "$FG/bin/omarchy-hyprland-session-locked" "$FG/lockq.kept"
is "the desk, no host query and no hyprlock installed: refused, it cannot tell" \
   "$(PATH=$fl_path OMARCHY_PATH=$FG/nohost fg_lock desk 1 key j)" "3 0 0"
ck "worded as cannot tell" 'grep -q "I cannot tell whether the screen is locked" "$FG/out"'
printf '#!/bin/bash\nexit 0\n' >"$FG/old/bin/hyprlock"; chmod +x "$FG/old/bin/hyprlock"
is "the desk, no host query but hyprlock INSTALLED and not running (a host before 4): the key is sent" \
   "$(PATH=$FG/old/bin:$fl_path OMARCHY_PATH=$FG/nohost fg_lock desk 1 key j)" "0 2 0"
mkdir -p "$FG/nohost/bin"; cp "$FG/lockq.kept" "$FG/nohost/bin/omarchy-hyprland-session-locked"
is "a query found only under OMARCHY_PATH is asked, and its lock refuses" \
   "$(PATH=$fl_path OMARCHY_PATH=$FG/nohost fg_lock desk 0 key j)" "3 0 1"
rm -f "$FG/nohost/bin/omarchy-hyprland-session-locked"
mv "$FG/lockq.kept" "$FG/bin/omarchy-hyprland-session-locked"
# hyprlock itself, by NAME, wherever the keys go: a stand-in process named
# hyprlock (a script, so its comm is the file's name), ended by its own pid.
fl_bin="$TMP/fl-bin"; mkdir -p "$fl_bin"
printf '#!/bin/bash\nwhile :; do sleep 0.1; done\n' >"$fl_bin/hyprlock"; chmod +x "$fl_bin/hyprlock"
"$fl_bin/hyprlock" >/dev/null 2>&1 & fl_pid=$!
for ((fl_i = 0; fl_i < 50; fl_i++)); do [[ $(cat "/proc/$fl_pid/comm" 2>/dev/null) == hyprlock ]] && break; sleep 0.1; done
is "a running hyprlock refuses toward a nested compositor too, the host not asked" "$(fg_lock cage 1 key j)" "3 0 0"
kill "$fl_pid" 2>/dev/null; wait "$fl_pid" 2>/dev/null
# The REAL host query, when this machine has one, over a stub hyprctl: the
# three answers the predicate reads are the three the host's script gives, and
# a lock it reports stops run.sh's key. The unlocked fixture is the owner's
# desk as read on 2026-11-16 (one monitor, WINDOWED and CANDIDATE). No real
# lock was observed: that needs the display (the row says so).
fl_host=${OMARCHY_PATH:-/usr/share/omarchy}/bin/omarchy-hyprland-session-locked
if [[ -x $fl_host ]] && command -v jq >/dev/null 2>&1; then
  mkdir -p "$FG/hq"
  fl_real() {   # fl_real <monitors json | FAIL> -> the real host query's exit status
    if [[ $1 == FAIL ]]; then printf '#!/bin/bash\nexit 1\n' >"$FG/hq/hyprctl"
    else printf '#!/bin/bash\ncat <<%s\n%s\nHQ_EOF\n' "'HQ_EOF'" "$1" >"$FG/hq/hyprctl"; fi
    chmod +x "$FG/hq/hyprctl"
    PATH="$FG/hq:$PATH" "$fl_host" >/dev/null 2>&1; echo $?
  }
  FL_LOCKED='[{"name":"eDP-1","solitaryBlockedBy":["LOCK","WINDOWED"]}]'
  is "the real host query: a monitor blocked by LOCK is 0, locked" "$(fl_real "$FL_LOCKED")" "0"
  is "the real host query: the desk as read unlocked is 1" "$(fl_real '[{"name":"eDP-1","solitaryBlockedBy":["WINDOWED","CANDIDATE"]}]')" "1"
  is "the real host query: a monitor it could not read past WORKSPACE is 2" "$(fl_real '[{"name":"eDP-1","solitaryBlockedBy":["WORKSPACE"]}]')" "2"
  is "the real host query: a hyprctl that fails is 2" "$(fl_real FAIL)" "2"
  fl_real "$FL_LOCKED" >/dev/null
  mv "$FG/bin/omarchy-hyprland-session-locked" "$FG/lockq.kept"; ln -s "$fl_host" "$FG/bin/omarchy-hyprland-session-locked"
  fg_stub "$FG_OPEN" "" 0
  is "run.sh key over the REAL host query reporting a lock: refused, nothing typed" \
     "$(PATH="$FG/hq:$PATH" HYPRLAND_INSTANCE_SIGNATURE=tnsig XDG_RUNTIME_DIR=$TN WAYLAND_DISPLAY=wayland-tn fg_run key j)" "3 0"
  rm -f "$FG/bin/omarchy-hyprland-session-locked"; mv "$FG/lockq.kept" "$FG/bin/omarchy-hyprland-session-locked"
else
  echo "NOTE the host's omarchy-hyprland-session-locked (or jq) is not installed here: its five checks are counted without being run"
  for fl_i in 1 2 3 4 5; do ck "host query absent on this machine (not run)" 'true'; done
fi

# qa_unlocked, the scenarios' one-line form, called here: true for the host's
# "unlocked" alone. And the copies are gone: no harness script asks for
# hyprlock by name itself any more (a sibling sweep, rule 15, kept as a check
# so a sixth copy is refused; what the predicate DOES is held above).
fl_unlocked() { echo "$1" >"$FG/lock.rc"; HYPRLAND_INSTANCE_SIGNATURE=tnsig PATH="$FG/bin:$PATH" qa_unlocked wayland-tn "$TN" && echo yes || echo no; echo 1 >"$FG/lock.rc"; }
is "qa_unlocked: the host's unlocked is yes" "$(fl_unlocked 1)" "yes"
is "qa_unlocked: a lock is no" "$(fl_unlocked 0)" "no"
is "qa_unlocked: cannot tell is no" "$(fl_unlocked 2)" "no"
is "no harness script asks pgrep for hyprlock itself: qa_screen_locked is the one place" \
   "$(grep -l 'pgrep[^|;&]*hyprlock' "$ROOT"/scripts/dev-harness/*.sh "$ROOT"/scripts/*.sh 2>/dev/null | grep -v '/qa-lib-test\.sh$' | sed 's|.*/||' | tr '\n' ' ')" "qa-lib.sh "

# A focused Sources field is still the guide: role is reported, never refused on.
fg_stub "${FG_OPEN/\"role\":\"catcher\"/\"role\":\"other\"}" "" 0
is "a focused form field is still the guide and passes" "$(fg_run key j)" "0 2"

fg_stub '{"ok":false,"error":"no_guide","open":false,"keyboard":false}' "" 0
is "no loaded guide refuses" "$(fg_run key j)" "3 0"

fg_stub 'not json at all' "" 0
is "an unreadable reply fails CLOSED" "$(fg_run key j)" "3 0"

fg_stub '' "QSFAIL: no running instances" 255
is "a transport failure refuses" "$(fg_run key j)" "3 0"
ck "and the diagnostic is still shown, not swallowed" 'grep -q "QSFAIL: no running instances" "$FG/out"'

# A walk that GAVE UP is not a walk that found nothing. keyboard=false with
# exhausted=true must not be rendered as the confident "another surface has
# it": the bound was hit, so the honest answer is "I cannot tell". Both halves
# of the message are asserted, because the two cases differ only in the words.
fg_stub "${FG_OPEN/\"keyboard\":true,\"role\":\"catcher\",\"item\":\"PanelKeyCatcher\",\"blocked\":false,\"window\":\"layer\",\"scanned\":326,\"exhausted\":false/\"keyboard\":false,\"role\":\"none\",\"item\":\"\",\"blocked\":null,\"window\":\"layer\",\"scanned\":326,\"exhausted\":true}" "" 0
is "a walk that EXHAUSTED its bound refuses" "$(fg_run key j)" "3 0"
ck "and says it cannot tell, not that another surface has the keyboard" \
   'grep -q "the focus walk gave up" "$FG/out" && ! grep -q "ANOTHER SURFACE" "$FG/out"'

# The escape hatch skips the FOCUS check only, and it is positional: wtype's
# own `--` means the rest is text, so our flag may only lead.
fg_stub "${FG_OPEN/\"open\":true/\"open\":false}" "" 0
is "a --to-compositor AFTER -- is text to be typed, not a flag" "$(fg_run key -- --to-compositor)" "3 0"

# ...and the hatch skips the F-HARNESS-1 PRIMER too, which is the point rather
# than an optimisation. The hatch aims a chord at whatever holds the keyboard,
# which is by definition not the guide's fresh surface; the primer used to fire
# into it anyway AND record the shell as primed, so the next legitimate key into
# the guide skipped priming -- F-HARNESS-1's compensation spent without ever
# having reached the surface it compensates for. ONE wtype call, not two, and
# the next real key still pays for the primer. The three run in sequence and
# the middle one reads the state the first left.
is "--to-compositor sends although the guide is closed, and sends ONLY the chord" \
   "$(fg_run key --to-compositor -k Escape)" "0 1"
ck "the hatch leaves the shell UNPRIMED, so the priming is not burnt" '[[ ! -f $FG/h/primed ]]'
fg_stub "$FG_OPEN" "" 0
is "so the next real key into the guide still primes (primer + key)" "$(fg_run_keep key j)" "0 2"

# WHICH INSTANCE the guard asks about. Only the environment variable routes
# these verbs; `--instance` is a `start` option and is parsed nowhere else.
# The comment above require_guide_focus used to read as if the flag worked
# here, which is the claim these three drive.
mkdir -p "$FG/h/root2"; : >"$FG/h/root2/shell.qml"
fg_stub "$FG_OPEN" "" 0
is "OMARCHY_IPTV_HARNESS_INSTANCE routes the guard and the key goes through" \
   "$(OMARCHY_IPTV_HARNESS_INSTANCE=2 fg_run key j)" "0 2"
is "and it is the SECOND config root that was asked about focus" \
   "$(grep -c -- "-p $FG/h/root2 call harness focusState" "$FG/qs.argv")" "1"
is "--instance before the verb is a usage error, not a routed guard" "$(fg_run --instance 2 key j)" "2 0"
ck "and it says which word it could not place" 'grep -q "unknown option: key" "$FG/out"'
is "--instance AFTER key is wtype's text, like every other word there" \
   "$(fg_run key --instance 2 j; tail -1 "$FG/wtype.log")" "0 2
--instance 2 j"

# `type` refuses UP FRONT, so a steal cannot cost two sends into a foreign
# surface and a message blaming the first-keystroke race. The stub is set HERE
# rather than inherited from the case above: every case in this table states
# its own reply, so inserting one cannot silently change another's input.
fg_stub "${FG_OPEN/\"open\":true/\"open\":false}" "" 0
is "type refuses before its retry loop, so nothing is sent twice" "$(fg_run type sky)" "3 0"

# And a steal AFTER the front check ends on the GUARD's verdict. The inner
# `"$0" key` refusal used to be dropped on the loop body, so `type` fell
# through to the two-attempt message that run.sh's own comment calls the wrong
# diagnosis, and exited 1 -- so a scenario grading exit 3 as "refused" could
# not see a focus refusal at all. The stub answers focused for the FRONT check
# and stolen for every call after it.
{ printf '#!/bin/bash\n'
  printf 'printf "%%s\\n" "$*" >>%q\n' "$FG/qs.argv"
  printf 'n=$(cat %q 2>/dev/null || echo 0); n=$((n + 1)); printf "%%s" "$n" >%q\n' "$FG/n" "$FG/n"
  printf 'if (( n > 1 )); then cat <<%s\n%s\nSTUB_EOF\nelse cat <<%s\n%s\nSTUB_EOF\nfi\n' \
    "'STUB_EOF'" "${FG_OPEN/\"keyboard\":true/\"keyboard\":false}" "'STUB_EOF'" "$FG_OPEN"
} >"$FG/bin/qs"
chmod +x "$FG/bin/qs"
rm -f "$FG/n"
is "a steal after the front check refuses with 3 and types nothing" "$(fg_run type sky)" "3 0"
ck "and the diagnosis is the guard's, not the two-attempt message" \
   'grep -q "type REFUSED" "$FG/out" && ! grep -q "did not arrive after two attempts" "$FG/out"'

# F-HARNESS-12: `shot` asks the same question `key` does, and refuses the same
# way. The capture itself is stubbed -- `hyprctl monitors -j` answers one
# focused output, `grim` records its argv and writes the file -- so what is
# observed is run.sh's DECISION and whether a file appeared, never a pixel.
# Seen red on a9d20f9's run.sh: a closed guide was captured (exit 0, a file).
cat >"$FG/bin/hyprctl" <<'FG_HYPR'
#!/bin/bash
echo '[{"name":"STUB-OUT","focused":true},{"name":"STUB-OTHER","focused":false}]'
FG_HYPR
cat >"$FG/bin/grim" <<'FG_GRIM'
#!/bin/bash
echo "$@" >>"$GRIM_LOG"
: >"${@: -1}"
FG_GRIM
chmod +x "$FG/bin/hyprctl" "$FG/bin/grim"
export GRIM_LOG="$FG/grim.log"
fg_shot() { : >"$GRIM_LOG"; rm -rf "$FG/h/shots"; fg_run "$@" | cut -d' ' -f1; printf '%s %s\n' "$(wc -l <"$GRIM_LOG" | tr -d ' ')" "$([[ -e $FG/h/shots/${2:-guide}.png || -e $FG/h/shots/${3:-guide}.png ]] && echo file || echo nofile)"; }
fg_stub "${FG_OPEN/\"open\":true/\"open\":false}" "" 0
is "shot refuses with 3 while the guide is CLOSED: no grim call, no file" "$(fg_shot shot guide | tr '\n' ' ')" "3 0 nofile "
ck "and the refusal is worded as key's is" 'grep -q "shot REFUSED: the guide is CLOSED" "$FG/out"'
fg_stub "${FG_OPEN/\"keyboard\":true/\"keyboard\":false}" "" 0
is "and while ANOTHER SURFACE holds the keyboard" "$(fg_shot shot guide | tr '\n' ' ')" "3 0 nofile "
fg_stub "${FG_OPEN/\"windowActive\":true/\"windowActive\":false}" "" 0
is "and while the guide's WINDOW is inactive (F-M3-24)" "$(fg_shot shot guide | tr '\n' ' ')" "3 0 nofile "
fg_stub "$FG_OPEN" "" 0
# [F-HARNESS-58: the output is named only on the desk, so this capture runs
# toward the socket the stand-in signature's lock names (qa_target_nested's
# section above built it); the gate itself runs with no signature, where the
# same shot is a nested one and names no output.]
is "a focused guide is captured, once, and the path is printed" "$( ( unset WLR_BACKENDS WLR_RENDERER; export XDG_RUNTIME_DIR="$TN" HYPRLAND_INSTANCE_SIGNATURE=tnsig WAYLAND_DISPLAY=wayland-tn; fg_shot shot guide | tr '\n' ' ' ) ) $(grep -c "^$FG/h/shots/guide.png$" "$FG/out")" "0 1 file  1"
is "on the FOCUSED output" "$(tail -1 "$GRIM_LOG")" "-o STUB-OUT $FG/h/shots/guide.png"
fg_stub "${FG_OPEN/\"open\":true/\"open\":false}" "" 0
is "--any-surface is the deliberate shot of whatever is up, guide closed" "$(fg_shot shot --any-surface player | tr '\n' ' ')" "0 1 file "
ck "and says the guard was skipped" 'grep -q "shot --any-surface: focus guard SKIPPED" "$FG/out"'
is "--any-surface AFTER the name is a name, not a flag" "$(fg_shot shot guide --any-surface | tr '\n' ' ')" "3 0 nofile "
ck "and no shot ever primes the shell (a shot is not a keystroke)" '[[ ! -f $FG/h/primed ]]'
# The one caller: m3-scenario.sh used to send both of `shot`'s streams to
# /dev/null and force its status to 0, so a refusal would have been as
# invisible as the wrong surface. Its wrapper turns exit 3 into a FAIL line,
# and since F-M3-24 the window-inactive class off the desk into a SKIP.
# F-HARNESS-54 (3): this was pinned by a grep for `rc == 3.*fail "shot`,
# which stayed green when the wrapper was mutated to skip EVERY refused
# shot. Now the wrapper itself runs: its text, extracted from m3-scenario.sh
# (the start and the end of the function both found, or the case says so),
# over the REAL run.sh and the stubbed qs/hyprctl/grim above, with m3's own
# counters. Each case prints "<pass> <fail> <skip> <grim calls>".
m3_shot_fn=$(sed -n '/^shot() {$/,/^}$/p' "$ROOT/scripts/dev-harness/m3-scenario.sh")
m3_shot() {   # m3_shot <desk|cage> <shots 0|1> <reply>
  fg_stub "$3" "" 0
  : >"$GRIM_LOG"; rm -rf "$FG/h/shots"
  ( PASS=0; FAIL=0; SKIP=0; SHOTS=$2; RUN="$ROOT/scripts/dev-harness/run.sh"; QA_KEY_SKIP_INACTIVE=1
    pass() { PASS=$((PASS+1)); }; fail() { FAIL=$((FAIL+1)); }; skip() { SKIP=$((SKIP+1)); }
    export HYPRLAND_INSTANCE_SIGNATURE=tnsig XDG_RUNTIME_DIR=$TN WAYLAND_DISPLAY=wayland-${1/desk/tn}
    export PATH="$FG/bin:$PATH" OMARCHY_IPTV_HARNESS_DIR=$FG/h
    # Evaluated only when it is the function and nothing past it: a range
    # whose end is missing would hand eval m3's top level, which starts a
    # harness (the held F-HARNESS-46 test's lesson, tests/test_harness_gpu_sw_check.py).
    [[ $(head -n 1 <<<"$m3_shot_fn") == "shot() {" && $(tail -n 1 <<<"$m3_shot_fn") == "}" && $(wc -l <<<"$m3_shot_fn") -lt 20 ]] \
      || { echo "m3-scenario.sh's shot() was not extracted whole"; exit 0; }
    eval "$m3_shot_fn"
    declare -F shot >/dev/null || { echo "no shot() in m3-scenario.sh"; exit 0; }
    shot m3-test >/dev/null 2>&1
    printf '%s %s %s %s\n' "$PASS" "$FAIL" "$SKIP" "$(wc -l <"$GRIM_LOG" | tr -d ' ')" )
}
ck "m3's shot() is extracted whole: it starts and ends where the function does" \
   '[[ $(head -n 1 <<<"$m3_shot_fn") == "shot() {" && $(tail -n 1 <<<"$m3_shot_fn") == "}" && $(wc -l <<<"$m3_shot_fn") -lt 20 ]]'
is "m3's shot(): a guide that holds the keyboard is captured, nothing counted against it" \
   "$(m3_shot cage 1 "$FG_OPEN")" "0 0 0 1"
is "m3's shot(): the window-inactive refusal under a cage is a SKIP" \
   "$(m3_shot cage 1 "${FG_OPEN/\"windowActive\":true/\"windowActive\":false}")" "0 0 1 0"
is "m3's shot(): the same refusal on the desk is a FAIL" \
   "$(m3_shot desk 1 "${FG_OPEN/\"windowActive\":true/\"windowActive\":false}")" "0 1 0 0"
is "m3's shot(): any OTHER refusal (the guide closed) is a FAIL, under a cage too" \
   "$(m3_shot cage 1 "${FG_OPEN/\"open\":true/\"open\":false}")" "0 1 0 0"
is "m3's shot(): without --shots nothing is captured and nothing counted" \
   "$(m3_shot cage 0 "${FG_OPEN/\"open\":true/\"open\":false}")" "0 0 0 0"

# F-HARNESS-54 (2): m3's T5 chain, driven. A key the guard refuses SKIPs the
# rest of the chain, and the trackClose fallback after it closes the picker
# T5 would have closed -- but only when `t5` is set, and T5d's refusal did not
# set it: with T5a-c sent and T5d refused, the picker T5b reopened stayed open
# into T6b. The block's own text (from `t5=""` to the `fi` that closes the
# fallback) runs here over stubs: gf answers a picker that the keys open and
# close, key_sent answers each call from a list (0 sent, 1 window-inactive),
# ipc counts trackClose. Each case prints its counters. On e243c29's
# m3-scenario.sh the T5d case read "closes=0 open=true".
m3_t5_block=$(awk '/^t5=""$/ { on = 1 } on { print } on && /ipc trackClose/ { seen = 1 } on && seen && /^fi$/ { exit }' "$ROOT/scripts/dev-harness/m3-scenario.sh")
m3_t5() {   # m3_t5 <key_sent answers...> -> "pass= fail= skip= closes= open= keys="
  local out
  out=$( PASS=0; FAIL=0; SKIP=0; QA_KEY_SKIP_REASON="refused ($QA_KEY_WINDOW_INACTIVE)"
    INTR=true CUR=2 KI=0 CLOSES=0; KEYS=("$@")
    pass() { PASS=$((PASS+1)); }; fail() { FAIL=$((FAIL+1)); }; skip() { SKIP=$((SKIP+1)); }
    sleep() { :; }; wait_sf() { return 0; }
    gf() { case $1 in 'g["inTracks"]') echo "$INTR" ;; 'g["mode"]') echo '"list"' ;; 'g["trackCursor"]') echo "$CUR" ;; *) echo NOSTATE ;; esac; }
    key_sent() {
      local rc=${KEYS[KI]:-0}; KI=$((KI+1))
      (( rc == 0 )) || return "$rc"
      case "$*" in
        "-k Escape") INTR=false ;;
        t) if [[ $INTR == true ]]; then INTR=false; else INTR=true; CUR=2; fi ;;
        j) CUR=4 ;;
      esac
      return 0
    }
    ipc() { [[ ${1-} == trackClose ]] && { CLOSES=$((CLOSES+1)); INTR=false; }; return 0; }
    # As for shot() above: only the block, never the rest of the file.
    [[ $(head -n 1 <<<"$m3_t5_block") == 't5=""' && $(tail -n 1 <<<"$m3_t5_block") == fi && $(wc -l <<<"$m3_t5_block") -lt 60 ]] \
      || { echo "m3-scenario.sh's T5 block was not extracted whole"; exit 0; }
    eval "$m3_t5_block" >/dev/null
    printf 'pass=%s fail=%s skip=%s closes=%s open=%s keys=%s\n' "$PASS" "$FAIL" "$SKIP" "$CLOSES" "$INTR" "$KI" )
  printf '%s\n' "${out##*$'\n'}"
}
ck "m3's T5 block is extracted whole: from t5=\"\" through the trackClose fallback's fi" \
   '[[ $(head -n 1 <<<"$m3_t5_block") == "t5=\"\"" && $(tail -n 1 <<<"$m3_t5_block") == "fi" && $m3_t5_block == *"ipc trackClose"* && $(wc -l <<<"$m3_t5_block") -lt 60 ]]'
is "T5 with every key sent: four passes, nothing closed behind it" \
   "$(m3_t5 0 0 0 0)" "pass=4 fail=0 skip=0 closes=0 open=false keys=4"
is "T5 with T5d alone refused: the fallback closes the picker T5b reopened" \
   "$(m3_t5 0 0 0 1)" "pass=3 fail=0 skip=1 closes=1 open=false keys=4"
is "T5 with T5a refused: the rest unsent, the picker T4 left open closed by the fallback" \
   "$(m3_t5 1)" "pass=0 fail=0 skip=4 closes=1 open=false keys=1"
is "T5 with T5b refused: the picker T5a closed stays closed, nothing for the fallback" \
   "$(m3_t5 0 1)" "pass=1 fail=0 skip=3 closes=0 open=false keys=2"

# F-HARNESS-59: m3's H6 chain, driven the same way. With H6a's x sent and
# H6b's alone refused, Religious stayed hidden into P1, with no IPC door
# behind it as T5 has trackClose. The block's own text (from the `# H6:`
# comment to the `fi` at column 0 that closes it) runs over stubs: gf
# answers the hidden list the keys and the IPC door change, key_sent answers
# each call from a list, ipc records what it was asked. On fbeb5b8's
# m3-scenario.sh the second case read "... hidden=[\"Religious\"] ipc=".
m3_h6_block=$(awk '/^# H6: the real key/ { on = 1 } on { print } on && /^fi$/ { exit }' "$ROOT/scripts/dev-harness/m3-scenario.sh")
m3_h6() {   # m3_h6 <does x hide: 1|0> <key_sent answers...> -> "pass= fail= skip= hidden= ipc= keys="
  local out
  out=$( PASS=0; FAIL=0; SKIP=0; QA_KEY_SKIP_REASON="refused ($QA_KEY_WINDOW_INACTIVE)"
    WORKS=$1; shift
    HID='[]' SCOPE=g:Religious KI=0 IPC=""; KEYS=("$@")
    pass() { PASS=$((PASS+1)); }; fail() { FAIL=$((FAIL+1)); }; skip() { SKIP=$((SKIP+1)); }
    sleep() { :; }
    gf() { case $1 in 'g["hiddenGroups"]') echo "$HID" ;; *) echo NOSTATE ;; esac; }
    toggle() { if [[ $HID == '[]' ]]; then HID='["Religious"]'; else HID='[]'; fi; }
    key_sent() {
      local rc=${KEYS[KI]:-0}; KI=$((KI+1))
      (( rc == 0 )) || return "$rc"
      [[ $* == x && $WORKS == 1 ]] && toggle
      return 0
    }
    # The door is the guide's own: `remove` toggles the group the SCOPE is
    # on, so a fallback that skips the setScope is seen when the scope moved.
    ipc() {
      IPC="$IPC${IPC:+,}$*"
      case ${1-} in
        setScope) SCOPE=$2 ;;
        remove) [[ $SCOPE == g:Religious ]] && toggle ;;
      esac
      return 0
    }
    [[ $(head -n 1 <<<"$m3_h6_block") == '# H6: the real key'* && $(tail -n 1 <<<"$m3_h6_block") == fi && $(wc -l <<<"$m3_h6_block") -lt 40 ]] \
      || { echo "m3-scenario.sh's H6 block was not extracted whole"; exit 0; }
    [[ ${M3_H6_SCOPE-} ]] && SCOPE=$M3_H6_SCOPE
    eval "$m3_h6_block" >/dev/null
    printf 'pass=%s fail=%s skip=%s hidden=%s ipc=%s keys=%s\n' "$PASS" "$FAIL" "$SKIP" "$HID" "$IPC" "$KI" )
  printf '%s\n' "${out##*$'\n'}"
}
ck "m3's H6 block is extracted whole: from its comment through the fi that closes the chain" \
   '[[ $(head -n 1 <<<"$m3_h6_block") == "# H6: the real key"* && $(tail -n 1 <<<"$m3_h6_block") == "fi" && $m3_h6_block == *"H6b and a second real x unhides"* && $(wc -l <<<"$m3_h6_block") -lt 40 ]]'
is "H6 with both keys sent: two passes, the IPC door not used" \
   "$(m3_h6 1 0 0)" 'pass=2 fail=0 skip=0 hidden=[] ipc= keys=2'
is "H6 with H6b alone refused: Religious is unhidden through the IPC door" \
   "$(m3_h6 1 0 1)" 'pass=1 fail=0 skip=1 hidden=[] ipc=setScope g:Religious,remove keys=2'
is "and the door is asked for the group by name, whatever scope the guide is on" \
   "$(M3_H6_SCOPE=all m3_h6 1 0 1)" 'pass=1 fail=0 skip=1 hidden=[] ipc=setScope g:Religious,remove keys=2'
is "H6 with H6a refused: nothing was hidden, so nothing is sent and nothing unhidden" \
   "$(m3_h6 1 1)" 'pass=0 fail=0 skip=2 hidden=[] ipc= keys=1'
is "H6a sent and hiding nothing, H6b refused: a FAIL and a SKIP, and no remove, which would HIDE the group" \
   "$(m3_h6 0 0 1)" 'pass=0 fail=1 skip=1 hidden=[] ipc= keys=2'

# F-HARNESS-83: player-scenario's P8 read the second shell after a fixed
# `sleep 4`. Its block's own text (from its banner to the check after the
# second shell leaves) and the scenario's own until_eq run over stubs: the
# second shell answers NOFIELD for its first $1 reads and the channel from
# then on, and `sleep` only counts. On 6a398e0's player-scenario.sh a
# shell ready at its 60th read gives "pass=3 fail=1": the false FAIL.
ps_p8_block=$(awk '/^echo "== P8 a second service/ { on = 1 } on { print } on && /^is "P8 the second shell leaving/ { exit }' "$ROOT/scripts/dev-harness/player-scenario.sh")
ps_until_eq=$(awk '/^until_eq\(\) \{$/ { on = 1 } on { print } on && /^\}$/ { exit }' "$ROOT/scripts/dev-harness/player-scenario.sh")
ps_p8() {   # ps_p8 <reads before the second shell answers> -> "pass= fail= reads= waited="
  local out
  out=$( P=0; F=0; READS=0; SLEPT=0; READY=$1; LOG=/dev/null; FIX=/nonexistent
    RUN=true
    is() { if [[ $2 == "$3" ]]; then P=$((P+1)); else F=$((F+1)); fi; }
    sleep() { SLEPT=$((SLEPT+1)); }
    player_count() { echo 1; }; windows_named() { echo 1; }
    # np2 runs inside $( ), so its count lives in a file.
    : >"$TMP/p8.reads"
    np2() { echo r >>"$TMP/p8.reads"; if (( $(wc -l <"$TMP/p8.reads") > READY )); then echo "t:live2"; else echo NOFIELD; fi; }
    [[ $(head -n 1 <<<"$ps_p8_block") == 'echo "== P8 '* && $(wc -l <<<"$ps_p8_block") -lt 20 && $(head -n 1 <<<"$ps_until_eq") == 'until_eq() {' ]] \
      || { echo "player-scenario.sh's P8 block was not extracted whole"; exit 0; }
    eval "$ps_until_eq"
    eval "$ps_p8_block" >/dev/null
    printf 'pass=%s fail=%s reads=%s\n' "$P" "$F" "$(wc -l <"$TMP/p8.reads")" )
  printf '%s\n' "${out##*$'\n'}"
}
ck "player-scenario's P8 block and until_eq are extracted whole" \
   '[[ $(head -n 1 <<<"$ps_p8_block") == "echo \"== P8 "* && $(tail -n 1 <<<"$ps_p8_block") == "is \"P8 the second shell leaving"* && $(wc -l <<<"$ps_p8_block") -lt 20 && $(tail -n 1 <<<"$ps_until_eq") == "}" ]]'
is "P8 with the second shell answering at once: four passes, read twice" \
   "$(ps_p8 0)" "pass=4 fail=0 reads=2"
is "P8 with the second shell answering at its 61st read: waited for, four passes" \
   "$(ps_p8 60)" "pass=4 fail=0 reads=62"
is "P8 with a second shell that never answers: the wait ends at its bound and the check FAILs" \
   "$(ps_p8 100000)" "pass=3 fail=1 reads=201"

# ======== qa_key: the window-inactive refusal is a SKIP only where opted in

section "qa_key: which refusal a scenario may SKIP (F-M3-24)"

# Driven end to end: the REAL run.sh over the stubbed qs above, through the
# real qa_key, so the join between run.sh's refusal text and qa_key's match
# is a call and not two strings. Each case runs in a subshell so the counters
# start at zero; it prints "<status> skips=<n> refusals=<n> wtype=<calls>"
# and then qa_key's own line. On b43c4a4 the inactive reply was SENT, "0 ...
# wtype=2", which is the H6a/H6b shape of F-M3-24 in one line.
# Every case runs with NO Hyprland instance in its environment, as a cage rig
# does, unless FGQK_HIS names one: the SKIP class is off on the session's own
# Hyprland, and this suite's own caller usually has the owner's signature
# set. With FGQK_HIS the runtime is the hermetic one qa_target_nested's
# section built (F-HARNESS-47), and the keys go to FGQK_WL: wayland-tn, the
# socket that signature's lock names (the desk), unless the case says
# otherwise. [2026-12-05, F-HARNESS-145: without FGQK_HIS the keys go to
# wayland-cage in that same runtime, a socket no lock names, as a cage rig's
# do. Until then that branch kept the caller's own display and runtime with
# the signature dropped, which is one of the mistaken calls qa_off_desk now
# reads as the desk: run from the desk's terminal those cases asked about
# the desk itself, and passed only because the bare predicate misread it.]
fg_qa_key() {   # [FGQK_HIS=<sig>] [FGQK_WL=<display>] fg_qa_key <opt-in 0|1> <wtype args...>
  local opt=$1; shift
  rm -f "$FG"/h/primed*; : >"$FG/wtype.log"
  ( QA_KEY_SKIPS=0; QA_KEY_REFUSALS=0; QA_KEY_SKIP_REASON=""; QA_KEY_SKIP_INACTIVE=$opt
    if [[ -n ${FGQK_HIS:-} ]]; then
      export HYPRLAND_INSTANCE_SIGNATURE=$FGQK_HIS XDG_RUNTIME_DIR=$TN WAYLAND_DISPLAY=${FGQK_WL:-wayland-tn}
    else
      unset HYPRLAND_INSTANCE_SIGNATURE
      export XDG_RUNTIME_DIR=$TN WAYLAND_DISPLAY=${FGQK_WL:-wayland-cage}
    fi
    export WTYPE_LOG=$FG/wtype.log PATH="$FG/bin:$PATH" OMARCHY_IPTV_HARNESS_DIR=$FG/h
    # Not $( ): the counters must move in THIS shell, not in a copy of it.
    qa_key "$ROOT/scripts/dev-harness/run.sh" "$@" >"$FG/qk.out"; rc=$?
    printf '%s skips=%s refusals=%s wtype=%s\n%s\n%s\n' "$rc" "$QA_KEY_SKIPS" "$QA_KEY_REFUSALS" \
      "$(wc -l <"$FG/wtype.log" | tr -d ' ')" "$(cat "$FG/qk.out")" "$QA_KEY_SKIP_REASON" )
}
fg_stub "${FG_OPEN/\"windowActive\":true/\"windowActive\":false}" "" 0
QK=$(fg_qa_key 1 x)
is "opted in, an inactive window is refused and counted as a SKIP, not a refusal" "$(sed -n 1p <<<"$QK")" "3 skips=1 refusals=0 wtype=0"
ck "its line is KEY-REFUSED, which no PASS/FAIL/SKIP counter reads, and names the tag" \
   '[[ $(sed -n 2p <<<"$QK") == "KEY-REFUSED run.sh key x (exit 3, $QA_KEY_WINDOW_INACTIVE) -- "* ]]'
ck "and the reason a dependent SKIP will quote is the guard's own sentence" \
   '[[ $(sed -n 3p <<<"$QK") == "the compositor has not given the guide'"'"'s WINDOW the keyboard ($QA_KEY_WINDOW_INACTIVE)"* ]]'
is "NOT opted in, the same refusal is still a FAIL and a counted refusal" "$(fg_qa_key 0 x | sed -n 1p)" "3 skips=0 refusals=1 wtype=0"
is "and its line is the FAIL it always was" "$(fg_qa_key 0 x | sed -n 2p | cut -c1-34)" "FAIL run.sh key x was REFUSED (exi"
# Recheck of F-M3-24 (2026-10-26): under Hyprland the compositor has
# layer-shell, so an inactive guide window is the guide failing to take the
# keyboard -- what m3 grades on the desk, and a FAIL under the old guard
# ("ANOTHER SURFACE", or H6a red). On lane-fm324's d4f653c this read
# "3 skips=1 refusals=0": a broken desk run would have SKIPped and exited 77.
QK=$(FGQK_HIS=tnsig fg_qa_key 1 x)
is "opted in, but on the session's OWN Hyprland an inactive window is a FAIL, not a SKIP" "$(sed -n 1p <<<"$QK")" "3 skips=0 refusals=1 wtype=0"
is "and its line is the FAIL line" "$(sed -n 2p <<<"$QK" | cut -c1-34)" "FAIL run.sh key x was REFUSED (exi"
# F-HARNESS-47: the signature is not the target. A cage rig that inherits the
# owner's signature sends its keys to the CAGE, which has no layer-shell, so
# its inactive guide window is the display's doing and a SKIP -- on e243c29's
# qa-lib.sh, which asked only "is the signature set", it read as a desk FAIL.
QK=$(FGQK_HIS=tnsig FGQK_WL=wayland-cage fg_qa_key 1 x)
is "opted in, a signature INHERITED but the keys aimed at a cage: a SKIP, not a desk FAIL" "$(sed -n 1p <<<"$QK")" "3 skips=1 refusals=0 wtype=0"
# [2026-12-05, F-HARNESS-145 (lane-fh145; this bracket is the lead's settle):
# the first subshell below targets wayland-cage in the suite's runtime folder
# ($TN) with the signature unset. It used to unset only the signature and
# inherit the runner's display, so run from the desk's terminal it asked
# about the desk with the signature dropped, one of the four mistaken calls.
# Its expectation is unchanged.]
ck "the predicate m3's shot wrapper calls says the same: skippable off the desk, not on it" \
   '( QA_KEY_SKIP_INACTIVE=1; unset HYPRLAND_INSTANCE_SIGNATURE; XDG_RUNTIME_DIR=$TN WAYLAND_DISPLAY=wayland-cage; qa_key_skippable 3 "x ($QA_KEY_WINDOW_INACTIVE) y" ) && ( QA_KEY_SKIP_INACTIVE=1; HYPRLAND_INSTANCE_SIGNATURE=tnsig XDG_RUNTIME_DIR=$TN WAYLAND_DISPLAY=wayland-tn; ! qa_key_skippable 3 "x ($QA_KEY_WINDOW_INACTIVE) y" ) && ( QA_KEY_SKIP_INACTIVE=1; HYPRLAND_INSTANCE_SIGNATURE=tnsig XDG_RUNTIME_DIR=$TN WAYLAND_DISPLAY=wayland-cage; qa_key_skippable 3 "x ($QA_KEY_WINDOW_INACTIVE) y" )'
fg_stub "${FG_OPEN/\"open\":true/\"open\":false}" "" 0
is "opted in, a CLOSED guide is still a FAIL: only the window class may skip" "$(fg_qa_key 1 x | sed -n 1p)" "3 skips=0 refusals=1 wtype=0"
fg_stub "${FG_OPEN/,\"windowActive\":true/}" "" 0
is "opted in, a reply that cannot tell is a FAIL, never a SKIP" "$(fg_qa_key 1 x | sed -n 1p)" "3 skips=0 refusals=1 wtype=0"
fg_stub "$FG_OPEN" "" 0
is "opted in, a guide that holds the keyboard sends: no SKIP is possible there" "$(fg_qa_key 1 x | sed -n 1p)" "0 skips=0 refusals=0 wtype=2"

# ============ shell.qml focusWalk: the two bounds, driven for real (F-M3-1 a)

section "shell.qml focusWalk: a bound that gives up says so"

# The guard's verdict above is decided from a REPLY. This decides the reply.
# focusWalk is plain JavaScript inside a QML object, so it cannot be reached
# from a bash predicate and it cannot be reached from the qml spec either (that
# runs the plugin's Model.js, not the harness shell). What can be done without a
# display is to take the function's own TEXT out of shell.qml and run it -- the
# shipping characters, not a copy of its decisions -- over trees built here.
# Both bounds are read out of the file the same way, so a bound that moves moves
# the test with it; a bound that is RENAMED fails the extraction loudly rather
# than passing vacuously.
#
# What this catches: `exhausted` is what tells run.sh "I gave up" apart from
# "nothing is focused", and run.sh renders the second as the confident "ANOTHER
# SURFACE holds the keyboard". The depth bound used to return without setting it
# while the comment above it promised that could not happen.
cat >"$TMP/focuswalk.js" <<'FW_JS'
var fs = require('fs');
var src = fs.readFileSync(process.argv[2], 'utf8');
var start = src.indexOf('\n  function focusWalk(');
if (start < 0) { console.log('EXTRACT-FAIL function focusWalk'); process.exit(0); }
var end = src.indexOf('\n  }\n', start);
if (end < 0) { console.log('EXTRACT-FAIL focusWalk body'); process.exit(0); }
var body = src.slice(start + 1, end + 4);
// The bound as a named property, or -- for a tree that still spells it inline --
// the literal in the condition, so this runs against before-code as well.
function bound(name, inlineRe) {
  var m = src.match(new RegExp('readonly\\s+property\\s+int\\s+' + name + ':\\s*(\\d+)'));
  if (m) return parseInt(m[1], 10);
  m = body.match(inlineRe);
  if (m) return parseInt(m[1], 10);
  console.log('EXTRACT-FAIL bound ' + name);
  process.exit(0);
}
var harness = { focusScanBudget: bound('focusScanBudget', /scanned\s*>=\s*(\d+)/),
                focusDepthCap: bound('focusDepthCap', /depth\s*>\s*(\d+)/) };
harness.focusWalk = eval('(' + body.trim() + ')');
function chain(n) {   // n nested Items, only the deepest with activeFocus
  var node = { activeFocus: true, children: [] };
  for (var i = 1; i < n; i++) node = { activeFocus: false, children: [node] };
  return node;
}
function walk(root) {
  return harness.focusWalk(root, 0, { leaf: null, depth: -1, scanned: 0, exhausted: false });
}
var s = walk(chain(8));
console.log('SHALLOW leaf=' + (s.leaf !== null) + ' depth=' + s.depth + ' exhausted=' + s.exhausted);
var d = walk(chain(harness.focusDepthCap + 5));
console.log('DEEP leaf=' + (d.leaf !== null) + ' exhausted=' + d.exhausted);
var n = walk({ activeFocus: false, children: [null, null], item: null, contentItem: null });
console.log('NULLS leaf=' + (n.leaf !== null) + ' exhausted=' + n.exhausted);
var wide = { activeFocus: false, children: [] };
for (var i = 0; i < harness.focusScanBudget + 10; i++) wide.children.push({ activeFocus: false, children: [] });
var b = walk(wide);
console.log('BUDGET exhausted=' + b.exhausted + ' scanned=' + b.scanned);
FW_JS
FW=$(node "$TMP/focuswalk.js" "$ROOT/scripts/dev-harness/shell.qml" 2>&1)
fwline() { printf '%s\n' "$FW" | grep "^$1 " | head -1; }
is "the real guide path (8 levels) finds the leaf and did NOT give up" \
   "$(fwline SHALLOW)" "SHALLOW leaf=true depth=7 exhausted=false"
is "a leaf past the DEPTH cap reports exhausted, so 'I gave up' is not 'nothing is focused'" \
   "$(fwline DEEP)" "DEEP leaf=false exhausted=true"
is "a branch that simply ENDS is not giving up (a null child must not set exhausted)" \
   "$(fwline NULLS)" "NULLS leaf=false exhausted=false"
is "and the NODE budget reports it too, at the budget" \
   "$(fwline BUDGET)" "BUDGET exhausted=true scanned=$(grep -oE 'focusScanBudget: [0-9]+' "$ROOT/scripts/dev-harness/shell.qml" | grep -oE '[0-9]+')"

# ======== shell.qml focusSnapshot: the window bit reaches the reply (F-M3-24)

section "shell.qml focusSnapshot: windowActive is the leaf's window, read for real"

# The same method as focusWalk above: the shipping TEXT of focusSnapshot and
# the four functions it calls, run by node over trees built here. What this
# can show is the wiring -- that the reply's windowActive is the attached
# Window.active of the item that would take the key, falls back to the guide
# window's content item, and is null (never true) when unreadable. Whether
# Qt's Window.active follows the compositor is the cage measurement's to say
# (QA-RESULTS "F-M3-24"), not this. Red on b43c4a4's shell.qml: there is no
# windowFocus, and its reply carries no windowActive at all.
cat >"$TMP/focussnap.js" <<'FS_JS'
var fs = require('fs');
var src = fs.readFileSync(process.argv[2], 'utf8');
function fn(name) {
  var start = src.indexOf('\n  function ' + name + '(');
  if (start < 0) { console.log('EXTRACT-FAIL function ' + name); process.exit(0); }
  var end = src.indexOf('\n  }\n', start);
  return eval('(' + src.slice(start + 1, end + 4).trim() + ')');
}
var harness = { focusScanBudget: 20000, focusDepthCap: 60 };
['focusWalk', 'typeToken', 'windowHost', 'windowFocus', 'focusSnapshot'].forEach(function (n) { harness[n] = fn(n); });
function win(active) { return { active: active, window: { visible: true } }; }
function guide(leafWin, hostWin) {
  var leaf = { activeFocus: true, children: [] };
  if (typeof leafWin === 'function') Object.defineProperty(leaf, 'Window', { get: leafWin });
  var content = { activeFocus: false, children: [] };
  if (typeof hostWin === 'function') Object.defineProperty(content, 'Window', { get: hostWin });
  return { opened: true, hostWindow: { contentItem: content }, children: [leafWin === null ? { activeFocus: false, children: [] } : leaf] };
}
function show(r) { return 'keyboard=' + r.keyboard + ' windowActive=' + r.windowActive + ' windowVisible=' + r.windowVisible; }
console.log('CAGE ' + show(harness.focusSnapshot(guide(function () { return win(false); }))));
console.log('HELD ' + show(harness.focusSnapshot(guide(function () { return win(true); }))));
console.log('NOLEAF ' + show(harness.focusSnapshot(guide(null, function () { return win(true); }))));
console.log('THROWS ' + show(harness.focusSnapshot(guide(function () { throw new Error('no attached Window'); }))));
console.log('NOGUIDE ' + show(harness.focusSnapshot(null)));
FS_JS
FS=$(node "$TMP/focussnap.js" "$ROOT/scripts/dev-harness/shell.qml" 2>&1)
fsline() { printf '%s\n' "$FS" | grep "^$1 " | head -1; }
is "the cage's shape: a focused catcher in an INACTIVE window reports windowActive false" \
   "$(fsline CAGE)" "CAGE keyboard=true windowActive=false windowVisible=true"
is "a focused catcher in an active window reports true" "$(fsline HELD)" "HELD keyboard=true windowActive=true windowVisible=true"
is "with no focused item, the guide window's own content item answers" "$(fsline NOLEAF)" "NOLEAF keyboard=false windowActive=true windowVisible=true"
is "an unreadable attached Window is null, never true" "$(fsline THROWS)" "THROWS keyboard=true windowActive=null windowVisible=null"
is "no guide at all is null" "$(fsline NOGUIDE)" "NOGUIDE keyboard=false windowActive=null windowVisible=null"

# =========== qa_transcript_start: the directory mode the REFUSAL actually sees

section "qa_transcript_start: the directory-mode mask, group and other apart"

# The refusal reads `(( 0$dmode & 077 ))`, and qa-lib.sh's comment and the
# harness README both state the property as "refuses a directory group OR other
# can enter". Only /tmp was driven, which is 1777 and trips every candidate
# mask, so two thirds of that sentence had nothing behind it: weakening the mask
# to `& 007` (the group half deleted) or `& 002` (only world-WRITABLE refused,
# so a 0750 directory belonging to someone else is accepted) left this file at
# 213 passed, 0 failed. Rule 14's shape inside a privacy check. Found by the
# first review of this function.
#
# The case the mask is for is a directory we cannot TIGHTEN -- our own is
# chmod 0700'd two lines above the check, which is why /tmp was the only case
# anyone could reach. So `chmod` is shadowed by a function that fails, which is
# exactly what the real chmod does on a directory we do not own, and stricter
# than it in every other way (rule 10). The mode is then genuinely read by
# `stat` and genuinely judged by the shipping condition.
cat >"$TMP/mode-probe.sh" <<'MODE_PROBE'
#!/bin/bash
set -uo pipefail
. "$1"
chmod() { return 1; }   # a directory this run cannot tighten
qa_transcript_start probe "$2" >/dev/null 2>&1
printf '%s %s\n' "$?" "$(ls -A "$2" | wc -l)"
MODE_PROBE
mode_probe() {   # mode_probe <octal-mode> -> "<status> <files-in-dir>"
  local d=$TMP/dm$1
  rm -rf "$d"; mkdir -p "$d"; command chmod "0$1" "$d"
  bash "$TMP/mode-probe.sh" "$HERE/qa-lib.sh" "$d"
}
is "a 0750 directory we cannot tighten is refused, and nothing is written there" \
   "$(mode_probe 750)" "2 0"
is "a 0705 directory we cannot tighten is refused too (the OTHER half)" \
   "$(mode_probe 705)" "2 0"
# The control, so the two refusals are not passing for want of a working
# function: 0700 goes through WITH the chmod still dead, which also isolates the
# umask half of the deliberately redundant 0600 (the chmod cannot be what made
# it private here).
is "and a 0700 directory is accepted with the same chmod dead" "$(mode_probe 700)" "0 1"
is "the transcript it wrote is 0600 from the umask alone" \
   "$(stat -c '%a' "$(ls "$TMP"/dm700/* 2>/dev/null | head -1)" 2>/dev/null)" "600"

# ============ the transcript opens after the REFUSALS, observed at the sink

section "scenarios: a refusal leaves no transcript"

# qa-lib.sh item 3, the harness README and two scenarios' own comments all say
# the call sits after the refusals that exit before anything starts. Four of
# rewind-scenario.sh's exited BELOW it (the two-levers conflict, a --tree that
# cannot be entered, a --tree that is not a plugin tree, a --baseline git cannot
# export) and one of player-scenario.sh's did, so a mistyped lever printed a
# path and left an almost-empty file behind. Found by the first review.
#
# Observed at the sink: the real scenario is run with a bad lever against a
# throwaway harness directory, and the transcript directory must not exist
# afterwards. Robust to machine state on purpose -- if the preflight above
# refuses first (a locked screen, a busy port) that is also a refusal and must
# also leave nothing. The ORDER check below cannot be made vacuous that way, so
# the two together are not.
# `ss` is stubbed to report no listeners, and that is a SAFETY measure, not a
# convenience. rewind-scenario.sh installs its EXIT trap above these refusals,
# and its cleanup reads the pid holding port 8771 out of `ss -ltnp` and KILLS
# it -- so a gate step that drove the real `ss` would kill a fixture server a
# live rewind pass was using, on every commit. The stub also makes the preflight
# deterministic: it never refuses for "port in use" and so always reaches the
# refusals under test. Nothing here depends on what `ss` can see. The harness
# directory is a throwaway under $TMP, so every other path cleanup touches
# (`run.sh reap`'s patterns, $FIX, last-start.env) resolves inside it.
tr_refuse() {   # tr_refuse <scenario> <args...> -> "<status> <transcripts>"
  local s=$1; shift
  local d=$TMP/trr$$-$RANDOM
  mkdir -p "$TMP/safebin"
  { printf '#!/bin/bash\n'
    printf 'printf "%%s\\n" "$*" >>%q\n' "$TMP/ss.argv"
    printf 'exit 0\n'
  } >"$TMP/safebin/ss"
  chmod +x "$TMP/safebin/ss"
  : >"$TMP/ss.argv"
  PATH="$TMP/safebin:$PATH" OMARCHY_IPTV_HARNESS_DIR=$d \
    timeout 120 "$ROOT/scripts/dev-harness/$s" "$@" >/dev/null 2>&1
  printf '%s %s\n' "$?" "$(ls -1 "$d/transcripts" 2>/dev/null | wc -l)"
}
is "rewind-scenario.sh --baseline X --tree Y refuses and writes no transcript" \
   "$(tr_refuse rewind-scenario.sh --baseline HEAD --tree /tmp)" "2 0"
is "rewind-scenario.sh --tree <not a plugin tree> likewise" \
   "$(tr_refuse rewind-scenario.sh --tree /etc)" "2 0"
is "player-scenario.sh --baseline <no such ref> likewise" \
   "$(tr_refuse player-scenario.sh --baseline no-such-ref-for-a-test)" "2 0"
# key-scenario.sh's --tree lever (round 5: a prepared export with a
# key-mutations patch applied) carries rewind's two refusals, above the
# transcript.
is "key-scenario.sh --baseline X --tree Y refuses and writes no transcript" \
   "$(tr_refuse key-scenario.sh --baseline HEAD --tree /tmp)" "2 0"
is "key-scenario.sh --tree <not a plugin tree> likewise" \
   "$(tr_refuse key-scenario.sh --tree /etc)" "2 0"
# D-SINK-13's scenario, whose refusals are the only part of it a machine with no
# display can reach. The third one is not hypothetical: `--baseline` with its
# value dropped read as `BASELINE=""` and ran the whole LIVE half -- five
# harnesses and five mpv windows for an operator who typed one word too few.
# Driven on 2026-10-07, and it had already started a harness before it was
# caught, which is why it is a refusal now and why it is driven here.
is "tls-scenario.sh --baseline <no such ref> refuses and writes no transcript" \
   "$(tr_refuse tls-scenario.sh --baseline no-such-ref-for-a-test)" "2 0"
is "tls-scenario.sh --baseline with no ref at all refuses rather than running live" \
   "$(tr_refuse tls-scenario.sh --baseline)" "2 0"
is "tls-scenario.sh --baseline --rig-only does not eat the next flag as a ref" \
   "$(tr_refuse tls-scenario.sh --baseline --rig-only)" "2 0"
is "tls-scenario.sh with an unknown option likewise" \
   "$(tr_refuse tls-scenario.sh --nonsense)" "2 0"
# D-SINK-16's lever, the same three shapes. `--pre-tls` names the tree S6's
# pre-update player is launched from, so a dropped or mistyped value would stage
# the adoption case against the wrong code -- the one failure in that segment
# that could make it pass while proving nothing. The ref is resolved in BOTH
# modes for that reason, which is also why these refusals are reachable here.
is "tls-scenario.sh --pre-tls with no ref at all refuses rather than staging the wrong tree" \
   "$(tr_refuse tls-scenario.sh --pre-tls)" "2 0"
is "tls-scenario.sh --pre-tls --rig-only does not eat the next flag as a ref" \
   "$(tr_refuse tls-scenario.sh --pre-tls --rig-only)" "2 0"
is "tls-scenario.sh --pre-tls <no such ref> refuses and writes no transcript" \
   "$(tr_refuse tls-scenario.sh --pre-tls no-such-ref-for-a-test)" "2 0"
# D-SINK-102's scenario: its levers are tls-scenario's and logo-scenario's,
# and every refusal sits above the export and the transcript, so a mistyped
# lever starts no player and leaves no file.
is "relay-scenario.sh --baseline <no such ref> refuses and writes no transcript" \
   "$(tr_refuse relay-scenario.sh --baseline no-such-ref-for-a-test)" "2 0"
is "relay-scenario.sh --baseline with no ref at all refuses rather than grading the tree" \
   "$(tr_refuse relay-scenario.sh --baseline)" "2 0"
# The tree here is a real plugin tree, so only the two-levers refusal can
# refuse it (with /tmp, the --tree check would refuse on its own).
is "relay-scenario.sh --baseline X --tree Y refuses and writes no transcript" \
   "$(tr_refuse relay-scenario.sh --baseline HEAD --tree "$ROOT")" "2 0"

# A refusal must not reap somebody else's port either, and that one bites
# hardest on the refusal that exists to protect it. rewind-scenario.sh installs
# its EXIT trap above these refusals and its cleanup reads the pid holding 8771
# out of `ss -ltnp` and kills it, so a refusal that started NOTHING killed
# whoever was there -- including on "port 8771 is already in use". Measured with
# a decoy listener: the decoy was gone after `--tree /etc`; with the ownership
# guard it survives, and survives the port-in-use refusal too.
#
# Observed here without binding anything: the kill is reachable only through
# `ss -ltnp`, and the stub above logs every `ss` call, so a run that refuses
# must make none. (`kill` is a bash builtin, so it cannot be stubbed on PATH --
# the call that precedes it can.)
tr_refuse rewind-scenario.sh --tree /etc >/dev/null
is "a refusing rewind run never asks which pid holds the port, so it kills nobody" \
   "$(qa_count '[-]ltnp' "$TMP/ss.argv")" "0"
ck "control: the run really did reach cleanup (it asked about the port at all)" \
   '(( $(qa_count "[-]ltn" "$TMP/ss.argv") >= 1 ))'

# And the order in the file, which no machine state can make vacuous.
tr_line() { grep -n "$2" "$ROOT/scripts/dev-harness/$1" | head -1 | cut -d: -f1; }
tr_last() { grep -n "$2" "$ROOT/scripts/dev-harness/$1" | tail -1 | cut -d: -f1; }
ck "rewind's transcript call sits BELOW every one of its tree refusals" \
   '(( $(tr_line rewind-scenario.sh "^qa_transcript_start rewind") > $(tr_last rewind-scenario.sh "could not export \$BASELINE") ))'
ck "and below the two-levers refusal" \
   '(( $(tr_line rewind-scenario.sh "^qa_transcript_start rewind") > $(tr_line rewind-scenario.sh "are the same lever") ))'
ck "player's sits below its export refusal" \
   '(( $(tr_line player-scenario.sh "^qa_transcript_start player") > $(tr_line player-scenario.sh "could not export \$BASELINE") ))'
# The same two properties for the TLS scenario, which takes TWO ports and whose
# "already in use" refusal is the one F-HARNESS-14 was found on. The decoy half
# was driven by hand on 2026-10-07 by the lane that wrote the scenario, and the
# figures are in scripts/dev-harness/README.md beside it: with a listener on
# 8773, `--rig-only` refused ("port 8773 is already in use"), wrote no
# transcript, and the decoy was still alive and still listening afterwards.
# What is observable HERE without binding anything is the mechanism behind
# that: a refusing run never asks which pid holds a port. The refusal
# driven is the BASELINE one, deliberately -- it is the only one that sits below
# the port preflight, so the control below can prove the run really got that far
# instead of refusing before it ever looked at a port.
tr_refuse tls-scenario.sh --baseline no-such-ref-for-a-test >/dev/null
is "a refusing tls run never asks which pid holds either port" \
   "$(qa_count '[-]ltnp' "$TMP/ss.argv")" "0"
ck "control: it did reach the port preflight (it asked about both ports)" \
   '(( $(qa_count "[-]ltn" "$TMP/ss.argv") >= 2 ))'

# ======== every background start redirects both streams (the README's claim)

section "scenarios: a background start does not keep tee alive"

# README.md said "Every scenario here already redirects its harness, its fixture
# servers and its sweepers". Four starts did not, and two of them were the
# sweepers the sentence names: argv-scenario.sh's and rewind-scenario.sh's
# redirected neither stream, rewind's ffmpeg redirected stderr only and
# sources-scenario.sh's silent listener stdout only. A background process that
# does not redirect inherits the transcript pipe and keeps `tee` alive past the
# run. Counted over the POPULATION rather than asserted in prose, so the next
# scenario added here cannot be the one that forgets.
bg_unredirected=0
bg_total=0
while IFS= read -r hit; do
  bg_total=$((bg_total + 1))
  line=${hit#*:}
  # stderr first: `2>`, `2>>` or `&>`. Then STRIP those spellings and ask
  # whether any `>` is left -- that is stdout. Written this way because the
  # obvious regex for "a > not preceded by 2" matches the SECOND > of `2>>`,
  # which read rewind's ffmpeg start (stderr only) as fully redirected and left
  # one of the four findings invisible. Measured both ways against the
  # pre-change tree: 3 flagged with the regex, 4 with this.
  has_out=0; has_err=0
  [[ $line == *"2>"* || $line == *"&>"* ]] && has_err=1
  stripped=${line//2>>/ }; stripped=${stripped//2>/ }; stripped=${stripped//&>/ }
  [[ $stripped == *">"* ]] && has_out=1
  if (( ! has_out || ! has_err )); then
    bg_unredirected=$((bg_unredirected + 1))
    printf '     unredirected background start: %s\n' "$hit"
  fi
done < <(grep -nE '[^&|]&[[:space:]]*$' "$ROOT"/scripts/dev-harness/*-scenario.sh)
ck "there are background starts to judge at all (control: $bg_total found)" '(( bg_total >= 8 ))'
is "every background start in every scenario redirects BOTH streams" "$bg_unredirected" "0"

# ============ qa_min_skipped: a duty-cycle floor that does not relax

section "qa_min_skipped: a control that keeps its strength when the window grows"

# rewind-scenario.sh's R16 asserted "at least one of the TICKS health ticks
# landed on a running seek" while TICKS went 3 -> 6 with the busy window
# (F-RWD-25). That is 1-in-3 becoming 1-in-6: the control at half strength,
# under a note saying the bound "follows on its own" -- true as arithmetic,
# false as a statement about strength. Found by the first review of the
# transcript change. The floor is proportional now, and it lives here rather
# than in the scenario so its strength is observed without a display.
is "three ticks demand one skipped, which is what R16 shipped with" "$(qa_min_skipped 3)" "1"
is "six demand two, so the 62 s window is as strong as the 32 s one was" "$(qa_min_skipped 6)" "2"
is "nine demand three" "$(qa_min_skipped 9)" "3"
is "and one still demands one: a floor of zero would be no control at all" "$(qa_min_skipped 1)" "1"
is "a non-integer is refused rather than silently floored" "$(qa_min_skipped NOFIELD)" "$QA_NO_DELTA"
st "and says so with 2" 2 qa_min_skipped NOFIELD
# The JOIN, and it is a name join rather than a call -- said plainly, because
# rule 14 does not let a grep stand in for an observation. The six assertions
# above observe the shipping arithmetic for real; what no gate step can observe
# is R16 USING it, since R16 needs a player, a stream and a display. A live
# rewind pass is the only thing that observes that, and until one runs the two
# lines below are bookkeeping that catches a revert, not evidence of strength.
is "R16's floor comes from qa_min_skipped, not a second copy of the arithmetic" \
   "$(qa_count 'SKIP_MIN=\$\(qa_min_skipped' "$ROOT/scripts/dev-harness/rewind-scenario.sh")" "1"
is "and the constant-1 bound it replaced is not still there beside it" \
   "$(qa_count 'ge "\$\(\(TICKS - 1\)\)"' "$ROOT/scripts/dev-harness/rewind-scenario.sh")" "0"

# ============ qa_outcome and the TLS scenario's counters (D-SINK-13)

section "qa_outcome: what the attacker saw, and the obvious way to get it wrong"

# scripts/dev-harness/tls-scenario.sh is the observation of the TLS sink: five
# segments, each one asking whether a server that is impersonating the provider
# logged a GET of the stream. It needs a display, two TLS listeners and five
# harnesses, so no gate step can run it. What a gate step CAN run is the
# decision all five segments turn on, which is the whole reason that decision
# lives in qa-lib.sh and is CALLED by the scenario instead of being written
# inside it (CLAUDE.md rule 12).
#
# There is no "before" for a new function, so rule 11's other half applies: the
# naive form is written out and shown to misbehave. Asking about the service's
# failure mark FIRST is the natural way to write this, and it answers `refused`
# for a tree that served the whole stream to the attacker and only then failed
# -- which is precisely the tree D-SINK-13 is about, so the naive form could not
# tell the finding from the fix.
old_outcome() {   # the mark first, the hit log second
  qa_value "$2" && { printf 'refused\n'; return 0; }
  [[ $1 =~ ^[0-9]+$ ]] && (( $1 > 0 )) && { printf 'played\n'; return 0; }
  printf 'undecided\n'
  return 1
}
is "the naive form calls a leak a refusal when the service also marked the channel" \
   "$(old_outcome 1 2026-10-07T05:00)" "refused"
is "qa_outcome reports what the attacker actually got" \
   "$(qa_outcome 1 2026-10-07T05:00)" "played"
is "a GET with no mark at all is played" "$(qa_outcome 3 NOFIELD)" "played"
is "no GET and a mark is a refusal" "$(qa_outcome 0 2026-10-07T05:00)" "refused"
is "no GET and no mark is UNDECIDED, never a refusal" "$(qa_outcome 0 NOFIELD)" "undecided"
st "and undecided answers 1, so no caller can read it as a pass" 1 qa_outcome 0 NOFIELD
st "a logged GET answers 0" 0 qa_outcome 2 NOFIELD
# F1's shape inside this predicate: every sentinel the state helpers can produce
# has to read as "no mark", or a dead IPC would look like a refusal -- the
# tooling answering a question with the value a healthy run produces.
is "a NOSTATE mark (the IPC did not answer) is not a refusal" "$(qa_outcome 0 "$QA_NO_STATE")" "undecided"
is "a NOFIELD mark is not a refusal either" "$(qa_outcome 0 "$QA_NO_FIELD")" "undecided"
is "and an empty mark is not a refusal" "$(qa_outcome 0 "")" "undecided"
# And the other direction: a count that is not a number is VACUOUS. The one
# thing this must never do is read "I could not count" as "nothing was fetched".
is "a non-numeric hit count is vacuous, not a zero" "$(qa_outcome NOFIELD 2026-10-07T05:00)" "$QA_NO_DELTA"
st "and says so with 2" 2 qa_outcome NOFIELD 2026-10-07T05:00

# qa_outcome is only as good as the number handed to it, so the counters that
# produce it are driven here too -- EXTRACTED from the shipped scenario rather
# than retyped, the way the counting frame and shell.qml's focusWalk are.
TLS="$ROOT/scripts/dev-harness/tls-scenario.sh"
HITS="$TMP/hits-frame.sh"
# F-HARNESS-56: whole or not at all, as the counting frame is.
qa_extract "$TLS" '^hits\(\)     \{' '^tls_refusals\(\)' 60 >"$HITS"
is "the hit counters were taken whole" "$?" "0"
is "the hit counters were extracted from the real scenario, not copied" \
   "$(qa_count '^(hits|all_hits|ctl_hits|chunks|closed|self_hits)\(\)' "$HITS")" "6"
TOKEN=abc123
PORT_SELF=8773
REQLOG="$TMP/hits.log"
{
  printf 'GET 8774 /abc123/s3.ts UA=lavf/62.3.100 AUTH=no\n'
  printf 'GET 8774 /abc123/s3.ts UA=lavf/62.3.100 AUTH=yes\n'
  printf 'GET 8773 /abc123/control.ts UA=tls-scenario AUTH=no\n'
  printf 'HEAD 8774 /abc123/s4.ts UA=lavf/62.3.100 AUTH=no\n'
  printf 'GET 8774 /zzz999/s1.ts UA=lavf/62.3.100 AUTH=no\n'
  printf 'TLSREFUSED 8773 SSLError\n'
  # D-SINK-16: the paced body's lines, which only the attacker's port serves
  # here. s6 is the stream the pre-update player holds open; the CHUNK lines are
  # pieces of its body and must never count as fetches of it.
  printf 'GET 8773 /abc123/s6.ts UA=TlsProbeAgent/1.0 AUTH=yes\n'
  printf 'CHUNK 8773 /abc123/s6.ts 1\n'
  printf 'CHUNK 8773 /abc123/s6.ts 2\n'
  printf 'CLOSED 8773 /abc123/s6.ts 2\n'
} >"$REQLOG"
# shellcheck source=/dev/null
. "$HITS"
is "two GETs of this run's channel path count twice" "$(hits s3)" "2"
is "a HEAD of a channel path is not a GET of it" "$(hits s4)" "0"
is "a GET under ANOTHER run's token counts for no segment of ours" "$(hits s1)" "0"
# 2 -> 3 when D-SINK-16's stage GET joined the fixture above: the s6 fetch is a
# channel fetch like any other and the total has to see it.
is "the per-run total ignores the scenario's own control request" "$(all_hits)" "3"
is "which is counted on its own, so a live server is provable" "$(ctl_hits)" "1"
is "a refused handshake is not a GET" "$(tls_refusals)" "1"
is "and the counters still answer 0, never empty, over a log that is not there" \
   "$(REQLOG=$TMP/absent.log; hits s3)" "0"
# D-SINK-16's three counters. The first two say whether an already-open stream
# went on being FED, which no per-GET counter can answer: a single-write response
# makes an ongoing fetch invisible, so the attacker's server writes the stage
# body in pieces and logs one line per piece and one when the connection ends.
is "the pieces of a paced body are counted for the path they belong to" "$(chunks s6)" "2"
is "and the end of that connection is counted once" "$(closed s6)" "1"
is "a piece of a body is NOT a fetch of it: CHUNK lines leave the hit count alone" "$(hits s6)" "1"
is "a path with no paced body has no pieces and no close" "$(chunks s3)$(closed s3)" "00"
# The bracket S6 puts around the adoption: everything the ATTACKER answered,
# whatever path it was on, because the fetch a mis-ordered migration makes is on
# a path the scenario cannot predict. The provider's port must not be in it, and
# neither must the CHUNK lines that share the attacker's.
naive_self() { qa_count "^GET [0-9]+ /$TOKEN/" "$REQLOG"; }
is "the attacker's own total is his GETs: the control probe and the stage stream" "$(self_hits)" "2"
is "dropping the port from it would count the PROVIDER's fetches as his" "$(naive_self)" "4"

section "qa_adopted: did the upgraded shell MEET the player, or start its own?"

# D-SINK-16. S6 stages a player from the pre-update tree, stops its shell, brings
# a shell from the tree under test up on the same socket, and then asks what the
# attacker saw. Every one of those questions is vacuous if the new shell never
# adopted anything -- a run where it quietly spawned a fresh player re-tests the
# LAUNCH path (which S1 already covers) and says nothing about the reattach path.
# Nothing in the scenario can run here, but this decision can, and it is the one
# the scenario calls rather than a copy of it (CLAUDE.md rule 12).
#
# No "before" exists for a new function, so rule 11's other half: the two natural
# ways to write it are written out and shown to pass a run with no adoption.
old_adopt_nonempty() { [[ -n ${1-} ]] && printf 'pid\n' || printf 'none\n'; }
old_adopt_any_pid()  { [[ ${1-} =~ ^[0-9]+$ ]] && printf 'pid\n' || printf 'none\n'; }
is "the naive 'it reported something' form calls a shell that is not answering an adoption" \
   "$(old_adopt_nonempty "$QA_NO_STATE")" "pid"
is "qa_adopted reads NOSTATE as not named, so a dead IPC is never an adoption" \
   "$(qa_adopted "$QA_NO_STATE" 4242 1)" "none"
is "a NOFIELD reading is not an adoption either" "$(qa_adopted "$QA_NO_FIELD" 4242 1)" "none"
is "and neither is an empty one" "$(qa_adopted "" 4242 1)" "none"
st "none answers 1, so no caller can read it as a pass" 1 qa_adopted "$QA_NO_FIELD" 4242 1
is "the service naming the staged player's own pid IS the adoption" "$(qa_adopted 4242 4242 1)" "pid"
st "and that answers 0" 0 qa_adopted 4242 4242 1
# The case the whole predicate exists for, and the one the second naive form
# gets wrong: the staged player is still running and the shell is holding a
# DIFFERENT one, which means it spawned instead of adopting.
is "the naive 'any pid at all' form calls a freshly spawned player an adoption" \
   "$(old_adopt_any_pid 9191)" "pid"
is "qa_adopted calls that what it is" "$(qa_adopted 9191 4242 1)" "other"
st "and refuses it with 1" 1 qa_adopted 9191 4242 1
is "a staged player that is GONE is the other adoption, the one that ends it" \
   "$(qa_adopted "$QA_NO_FIELD" 4242 0)" "gone"
st "which answers 0" 0 qa_adopted "$QA_NO_FIELD" 4242 0
# A caller that cannot say whether the process is there gets no answer rather
# than a reassuring one: an alive flag of "" would otherwise fall through to
# "gone" and read a measurement nobody made as the fix working.
is "an alive flag that is neither 0 nor 1 is VACUOUS, not 'gone'" \
   "$(qa_adopted "$QA_NO_FIELD" 4242 "")" "$QA_NO_DELTA"
st "and says so with 2" 2 qa_adopted "$QA_NO_FIELD" 4242 ""
is "a staged pid that is not a pid is vacuous too" "$(qa_adopted 4242 NOFIELD 1)" "$QA_NO_DELTA"
is "and so is a staged pid of 0, which is what a probe answers for no player" \
   "$(qa_adopted 0 0 1)" "$QA_NO_DELTA"
# F-HARNESS-94 (2026-12-29, the daily run): restart on adoption REPLACES a
# player another build launched, so the shell naming a pid of its own is a
# legitimate end of S6's meeting, and a witness whose first poll came after
# it read `other`. The fourth argument is the caller's reading of the
# shell's own log (the replacement's line, and no rejection line). It moves
# one answer and only that one: a different pid, the staged player gone,
# the replacement read.
is "a different pid beside a staged player that is gone, with the replacement read in the shell's log, is the replacement" \
   "$(qa_adopted 9191 4242 0 1)" "replaced"
st "which answers 0" 0 qa_adopted 9191 4242 0 1
is "the same two pids with no replacement read stay 'other', the rejection the predicate was reordered for; a live staged player is 'other' whatever the log said; and the three-argument form answers as it always did" \
   "$(qa_adopted 9191 4242 0 0) $(qa_adopted 9191 4242 1 1) $(qa_adopted 9191 4242 0)" "other other other"
is "the log reading moves no other answer: pid, gone and none read as before" \
   "$(qa_adopted 4242 4242 1 1) $(qa_adopted "$QA_NO_FIELD" 4242 0 1) $(qa_adopted "$QA_NO_FIELD" 4242 1 1)" "pid gone none"
is "a fourth argument that is neither 0 nor 1 is VACUOUS, an empty one included" \
   "$(qa_adopted 9191 4242 0 yes) $(qa_adopted 9191 4242 0 "")" "$QA_NO_DELTA $QA_NO_DELTA"
st "and says so with 2" 2 qa_adopted 9191 4242 0 ""
# The witness itself, DRIVEN: tls-scenario's own adopt_witness and
# s6_log_replaced, cut from its text with the two line patterns, over a
# service, a staged player and a harness log this check scripts. Each run is
# a list of polls, `<reported pid>:<staged alive>:<log lines so far>` (R one
# replacement line, J one rejection line), the last repeated; `sleep` waits
# for nothing, so a give-up is the loop's own count. Six runs: the order
# F-HARNESS-94 names (the first poll already reads the new pid; the old
# witness answered `other` at once); the line landing two polls after the
# pid; the staged pid named; a different pid beside a LIVE staged player
# (`other` at the first poll, not waited on); a different pid, the staged
# player gone, never a line (`other` at the bound, saying it gave up); and
# a replacement line beside a rejection line (the same).
TLS_S="$ROOT/scripts/dev-harness/tls-scenario.sh"
aw_run() {
  ( secs=$1; shift
    d=$(mktemp -d "$TMP/aw.XXXXXX") || exit 1
    eval "$(grep -E "^S6_(RESTART_LINE|REJECT_LINES)='" "$TLS_S")"
    eval "$(awk '/^s6_log_replaced\(\) \{/,/^\}/' "$TLS_S")"
    eval "$(awk '/^adopt_witness\(\) \{/,/^\}/' "$TLS_S")"
    n=0; for st in "$@"; do printf '%s' "$st" >"$d/s$n"; n=$((n + 1)); done
    : >"$d/polls"
    HARNESS_LOG="$d/harness.log"; stage_pid=4242
    cur() { local k; k=$(wc -l <"$d/polls"); (( k >= n )) && k=$((n - 1)); cat "$d/s$k"; }
    # svc is the witness's FIRST read of a poll, so it also writes the log
    # that poll sees; staged_alive, its second, ends the poll.
    svc() { local c l; c=$(cur); l=${c##*:}; : >"$HARNESS_LOG"
      [[ $l == *R* ]] && echo "iptv: $S6_RESTART_LINE" >>"$HARNESS_LOG"
      [[ $l == *J* ]] && echo "iptv: found a player this shell cannot identify, stopping it" >>"$HARNESS_LOG"
      c=${c%%:*}; printf '%s' "${c:-$QA_NO_FIELD}"; }
    staged_alive() { local c; c=$(cur); echo x >>"$d/polls"; c=${c#*:}; [[ ${c%%:*} == 1 ]]; }
    sleep() { :; }
    out=$(adopt_witness "$secs" 2>"$d/err"); rc=$?
    printf '%s rc:%s polls:%s%s' "$out" "$rc" "$(wc -l <"$d/polls")" "$(grep -q "gave up after ${secs}s" "$d/err" && echo ' gave-up')" )
}
is "tls-scenario's adopt_witness, driven: a replacement already made at its first poll is 'replaced', and so is one whose log line lands after the new pid is named; the staged pid named is 'pid'; a different pid beside a live staged player is 'other' at once; one beside a dead staged player with no replacement line, or with a rejection line too, is 'other' at the bound" \
   "$(aw_run 2 '9191:0:R') | $(aw_run 2 '9191:0:' '9191:0:' '9191:0:R') | $(aw_run 2 ':1:' '4242:1:') | $(aw_run 2 '9191:1:R') | $(aw_run 2 '9191:0:') | $(aw_run 2 '9191:0:RJ')" \
   "replaced rc:0 polls:1 | replaced rc:0 polls:3 | pid rc:0 polls:2 | other rc:0 polls:1 | other rc:1 polls:20 gave-up | other rc:1 polls:20 gave-up"

section "qa_stream_stopped: an already-open stream must stop being FED"

# D-SINK-16's other half. Setting the properties covers the NEXT load; whether a
# stream already open picks the change up for its ongoing fetches is UNMEASURED
# by anyone, which is exactly why the ruling re-establishes the channel and why
# the scenario reads the connection ENDING rather than assuming it does.
old_stream_closed_at_all() { [[ ${1-} =~ ^[0-9]+$ ]] && (( $1 > 0 )) && printf 'stopped\n' || printf 'open\n'; }
is "a connection the attacker saw end, with nothing written after it, stopped" \
   "$(qa_stream_stopped 1 40 40)" "stopped"
st "and that answers 0" 0 qa_stream_stopped 1 40 40
# The counter-case: a tree that re-established the channel BEFORE migrating the
# properties fetches the same path again, so the body keeps coming while a close
# has already been logged for the first connection.
is "a body still being written after a close is 'fed', never stopped" \
   "$(qa_stream_stopped 1 40 240)" "fed"
is "the naive 'something closed' form calls that stopped" \
   "$(old_stream_closed_at_all 1 40 240)" "stopped"
st "qa_stream_stopped refuses it with 1" 1 qa_stream_stopped 1 40 240
is "a connection the attacker never saw end is still open, whatever the counts say" \
   "$(qa_stream_stopped 0 40 40)" "open"
st "and open is never a pass either" 1 qa_stream_stopped 0 40 40
is "a count that is not a number is VACUOUS, not a stopped stream" \
   "$(qa_stream_stopped "$QA_NO_FIELD" 40 40)" "$QA_NO_DELTA"
st "and says so with 2" 2 qa_stream_stopped 1 40 "$QA_NO_STATE"

# The two floors, the same bookkeeping every other scenario's get. A forgotten
# bump reddens the gate on THIS machine rather than on the display lane's, weeks
# later. The rig floor's own line is indented inside the --rig-only arm so that
# neither floor line can count itself; the live recipe subtracts the one that
# sits at column zero.
is "the tls scenario declares exactly two floors" \
   "$(qa_count '^ *EXPECTED_CHECKS=[0-9]+$' "$TLS")" "2"
tdeclared_rig=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$TLS" | sed -n 1p | cut -d= -f2)
tdeclared_live=$(grep -oE 'EXPECTED_CHECKS=[0-9]+' "$TLS" | sed -n 2p | cut -d= -f2)
is "the tls --rig-only floor matches the rig assertions it actually has" \
   "$tdeclared_rig" "$(qa_count '^(rig|rigck) ' "$TLS")"
is "the tls live floor matches every assertion it actually has" \
   "$tdeclared_live" "$(( $(qa_count '^(rig|rigck) ' "$TLS") + $(qa_count '^(is|ck) ' "$TLS") - 1 ))"
# The join that makes the live half safe to run at all: the profile cases need an
# mpv config, and the user's own config directory is not ours to write, so the
# scenario's only lever is MPV_HOME and it must point inside the work tree that
# run created and deletes. These two lines are a NAME join, not an observation --
# bookkeeping that catches a revert (the live run is the only thing that can
# observe mpv reading that file, and its S3 control is what does). Said plainly
# here rather than left to read as evidence, because rule 14 does not let a grep
# stand in for a measurement.
is "the tls scenario points mpv at its own scratch config and nowhere else" \
   "$(qa_count '^export MPV_HOME="\$MPV_CONF_DIR"$' "$TLS")" "1"
is "and that directory is inside the work tree the run owns and deletes" \
   "$(qa_count '^MPV_CONF_DIR="\$WORK/mpv"$' "$TLS")" "1"

# ======================================== container modes (D-SINK-18)

section "qa_mode_private / D-SINK-18: the mask, with its two halves apart"
CM="$TMP/cm"
mkdir -p "$CM"
# One real file per mode, so every answer below is `stat` reading a mode off a
# filesystem and not a string this file chose.
cmfile() { : >"$CM/$1"; chmod "$2" "$CM/$1"; printf '%s\n' "$CM/$1"; }
is "0600 is private" "$(qa_mode_private "$(cmfile p600 0600)")" "private"
is "0400 is private too" "$(qa_mode_private "$(cmfile p400 0400)")" "private"
is "0644 -- the packaged default -- is exposed to both" \
   "$(qa_mode_private "$(cmfile p644 0644)")" "both"
is "0640 is exposed to the GROUP, and names which half" \
   "$(qa_mode_private "$(cmfile p640 0640)")" "group"
is "0604 is exposed to the WORLD, and names which half" \
   "$(qa_mode_private "$(cmfile p604 0604)")" "other"
is "a file that is not there is VACUOUS, never private" \
   "$(qa_mode_private "$CM/absent")" "$QA_NO_FIELD"
st "0600 answers 0" 0 qa_mode_private "$CM/p600"
st "0640 answers 1 -- group alone is not a pass" 1 qa_mode_private "$CM/p640"
st "0604 answers 1" 1 qa_mode_private "$CM/p604"
st "a missing file answers 2, and vacuous is never a pass" 2 qa_mode_private "$CM/absent"
# The counter-case, and it is the exact mask qa_transcript_start's first version
# was graded with: world-readable only. That function was driven against /tmp,
# which is 1777 and trips every candidate mask, so weakening 077 to 004
# reddened nothing. A 0640 shell.json is as exposed to everyone in the owning
# group as a 0644 one is to the world, and this form calls it private.
old_world_readable_only() {
  local m
  m=$(stat -c '%a' -- "$1" 2>/dev/null)
  if (( 0$m & 004 )); then printf 'exposed\n'; return 1; fi
  printf 'private\n'
  return 0
}
is "the world-only form calls a 0640 config private" \
   "$(old_world_readable_only "$CM/p640")" "private"
st "and answers 0, so a check built on it cannot go red" 0 old_world_readable_only "$CM/p640"
is "qa_mode_private refuses the same file" "$(qa_mode_private "$CM/p640")" "group"
is "the two forms agree on 0644, which is why one mode proves nothing" \
   "$(old_world_readable_only "$CM/p644")|$(qa_mode_private "$CM/p644")" "exposed|both"

section "qa_file_untouched / D-SINK-18: the clock that sees a needless chmod"
SF="$CM/stamp.json"
printf '{"version":1}\n' >"$SF"; chmod 0600 "$SF"
S0=$(qa_file_stamp "$SF")
is "a stamp is four fields" "$(printf '%s\n' "$S0" | awk '{print NF}')" "4"
is "and a file nobody touched reads as untouched" "$(qa_file_untouched "$SF" "$S0")" "untouched"
st "untouched answers 0" 0 qa_file_untouched "$SF" "$S0"
# The form anyone writes first: content plus mtime.
old_content_and_mtime() {
  printf '%s %s\n' "$(sha256sum -- "$1" 2>/dev/null | cut -d' ' -f1)" \
    "$(stat -c '%.9Y' -- "$1" 2>/dev/null)"
}
CMT0=$(old_content_and_mtime "$SF")
# THE MEASUREMENT THIS SECTION EXISTS FOR. chmod to the mode the file ALREADY
# has: the bytes and mtime come back byte-identical and ctime moves, every
# time. So a predicate watching content and mtime cannot go red for a needless
# chmod of an already-private file, which is the harm M4 in
# config-mode-scenario.sh is there to catch. Rule 14, inside a privacy check.
sleep 0.02
chmod 0600 "$SF"
is "a same-mode chmod leaves the content and mtime form seeing NOTHING" \
   "$(old_content_and_mtime "$SF")" "$CMT0"
is "qa_file_untouched sees it, and names ctime" "$(qa_file_untouched "$SF" "$S0")" "ctime"
st "and a ctime move is not a pass" 1 qa_file_untouched "$SF" "$S0"
# The other three differences, each named rather than lumped into "touched",
# because which field moved is the difference between a chmod and a rewrite.
FM="$CM/mode.json"; printf 'x\n' >"$FM"; chmod 0600 "$FM"; FM0=$(qa_file_stamp "$FM")
chmod 0644 "$FM"
is "a mode change is named" "$(qa_file_untouched "$FM" "$FM0")" "mode"
FC="$CM/content.json"; printf 'x\n' >"$FC"; chmod 0600 "$FC"; FC0=$(qa_file_stamp "$FC")
sleep 0.02; printf 'y\n' >"$FC"
is "a rewrite is named content, which outranks the clocks it also moved" \
   "$(qa_file_untouched "$FC" "$FC0")" "content"
FT="$CM/mtime.json"; printf 'x\n' >"$FT"; chmod 0600 "$FT"; FT0=$(qa_file_stamp "$FT")
touch -m -d '2020-01-01 00:00:00' "$FT"
is "an mtime move with the same bytes is named" "$(qa_file_untouched "$FT" "$FT0")" "mtime"
# Vacuity, every door. A C1 that passes because it measured nothing is the
# vacuous pass this library exists to stop.
is "a file that has gone is vacuous" "$(qa_file_untouched "$CM/absent" "$S0")" "$QA_NO_FIELD"
st "and answers 2" 2 qa_file_untouched "$CM/absent" "$S0"
is "a baseline that is not four fields is vacuous, not a match" \
   "$(qa_file_untouched "$SF" "deadbeef 600")" "$QA_NO_FIELD"
is "a NOFIELD baseline is vacuous rather than compared" \
   "$(qa_file_untouched "$SF" "$QA_NO_FIELD")" "$QA_NO_FIELD"
is "an empty baseline is vacuous" "$(qa_file_untouched "$SF" "")" "$QA_NO_FIELD"
is "a stamp of a directory is vacuous" "$(qa_file_stamp "$CM")" "$QA_NO_FIELD"
is "a stamp of a missing file is vacuous" "$(qa_file_stamp "$CM/absent")" "$QA_NO_FIELD"
st "and that answers 2" 2 qa_file_stamp "$CM/absent"

section "config-mode-scenario / D-SINK-18: its floor, its refusals, its joins"
CMS="$ROOT/scripts/dev-harness/config-mode-scenario.sh"
is "the config-mode scenario declares exactly one floor" \
   "$(qa_count '^EXPECTED_CHECKS=[0-9]+$' "$CMS")" "1"
cmdeclared=$(grep -oE '^EXPECTED_CHECKS=[0-9]+' "$CMS" | cut -d= -f2)
is "and it matches the assertions it actually has" \
   "$cmdeclared" "$(qa_count '^ck [A-Z]' "$CMS")"
# The argument refusals, RUN. They start nothing, need no display and touch no
# config, and they matter for the tls lane's reason: a dropped --verb value
# would leave every mode check below grading an argument-less helper run, which
# is a green nobody asked for.
st "config-mode refuses a --verb with no value" 2 bash "$CMS" --verb
# Shell metacharacters refused as DATA: `st` runs the scenario through argv, so
# this string is never shell text anywhere, and the regex is what rejects it.
st "config-mode refuses a --verb carrying shell metacharacters" 2 bash "$CMS" --verb 'config shield; id'
st "config-mode refuses a --helper that is not there" 2 bash "$CMS" --helper "$TMP/nope"
st "config-mode refuses a mode it does not have" 2 bash "$CMS" sideways
st "config-mode SKIPS its live half with 77 rather than pretending to run it" \
   77 bash "$CMS" live
# F-HARNESS-14, as the pip and tls lanes learned it: a refusal must happen
# BEFORE the run owns anything, or its cleanup reaches for something it did not
# create. Here the proof is that a refusing run leaves no transcript behind.
CMTR="$TMP/cmharness"
mkdir -p "$CMTR/transcripts"
OMARCHY_IPTV_HARNESS_DIR="$CMTR" bash "$CMS" --verb >/dev/null 2>&1
OMARCHY_IPTV_HARNESS_DIR="$CMTR" bash "$CMS" live >/dev/null 2>&1
# `-type f` deliberately: qa_tree_count with no find args counts the directory
# itself, so an empty transcripts/ would answer 1 and this check would be
# comparing against the wrong zero.
is "a refusing or skipping config-mode run leaves no transcript" \
   "$(qa_tree_count "$CMTR/transcripts" -type f)" "0"
# Rule 4, made a check: the grading stub is not a shim and must not become the
# default. If the scenario ever defaults to it, every mode assertion grades a
# file this lane wrote instead of the helper that ships.
is "the config-mode scenario defaults to the SHIPPING helper" \
   "$(qa_count '^HELPER="\$ROOT/bin/omarchy-iptv"$' "$CMS")" "1"
is "and the grading stub appears only in its comment table, never in its code" \
   "$(qa_count 'stub-config-verb' "$CMS")" "1"
# The join that makes this scenario -- and every OTHER scenario, once the
# D-SINK-18 verb exists -- safe to run at all. run.sh replaced three XDG
# directories and left XDG_CONFIG_HOME alone, which was harmless only while
# nothing the plugin ran read it: the helper names XDG_CACHE_HOME,
# XDG_STATE_HOME and XDG_RUNTIME_DIR and no other. The verb computes
# $XDG_CONFIG_HOME/omarchy/shell.json and chmods it, so an un-isolated harness
# run would reach into the developer's own config and change its mode. These
# three are NAME joins, not observations -- bookkeeping that catches a revert
# -- and rule 14 does not let a grep stand in for a measurement, so they are
# said to be bookkeeping here rather than left to read as evidence. What
# OBSERVES the isolation is config-mode-scenario.sh's own C1.
RS="$ROOT/scripts/dev-harness/run.sh"
# F-HARNESS-20: and XDG_CONFIG_HOME was the wrong variable to isolate by --
# the verb reads $HOME, and the harness left HOME real, so these two pins were
# green while every harness run aimed the shield at the developer's own file.
# They pin the REPLACEMENT now: harness_env hands the scratch tree to
# qa_harness_home (driven for real in its own section below, and observed
# against the shipped helper by tests/test_harness_home.py), and a clean
# removes the scratch home the shield acts on.
is "run.sh's harness_env gives its processes the scratch HOME" \
   "$(qa_count '^  qa_harness_home "\$SCRATCH" \|\| die ' "$RS")" "1"
is "and a clean removes the scratch home, so one run cannot inherit the last run's fix" \
   "$(qa_count '^ *(if ! )?rm -rf "\$SCRATCH/cache" "\$SCRATCH/state" "\$SCRATCH/home" ' "$RS")" "1"
# D-SINK-18 repair: the verb derives its path from $HOME, because the HOST
# does, so HOME is what isolates a run. This pinned XDG_CONFIG_HOME, which the
# verb now ignores -- a scenario isolated by a variable nothing reads is a
# scenario aimed at the developer's own config, which is exactly what happened.
is "the config-mode scenario passes HOME explicitly on every verb run" \
   "$(qa_count '^  env "HOME=\$cfg"' "$CMS")" "1"
is "and sets XDG_CONFIG_HOME somewhere that does not exist, so every run re-proves it is ignored" \
   "$(qa_count 'XDG_CONFIG_HOME=\$WORK/xdg-must-be-ignored' "$CMS")" "1"
# And the seeding itself is OBSERVED rather than grepped: the function is
# EXTRACTED from the shipped run.sh -- the way the counting frame and
# shell.qml's focusWalk are -- and RUN against a scratch SCRATCH, so what is
# asserted below is a mode `stat` read off a file run.sh's own code created.
# Rule 14: the two lines above are bookkeeping and say so; this is the
# measurement.
SEED="$TMP/seed-frame.sh"
qa_extract "$RS" '^seed_scratch_config\(\) \{' '^\}' 40 >"$SEED"
is "seed_scratch_config was taken whole" "$?" "0"
is "seed_scratch_config was extracted from the real run.sh, not retyped" \
   "$(qa_count '^seed_scratch_config\(\) \{$' "$SEED")" "1"
SEEDROOT="$TMP/seedscratch"
mkdir -p "$SEEDROOT"
(
  SCRATCH="$SEEDROOT"
  die() { printf 'die: %s\n' "$*" >&2; exit 1; }
  # shellcheck source=/dev/null
  . "$SEED"
  seed_scratch_config
) >/dev/null 2>&1
# F-HARNESS-20: where host_config_path() resolves under the harness HOME.
SEEDED="$SEEDROOT/home/.config/omarchy/shell.json"
is "run.sh's own seeding code creates the scratch host config" \
   "$([[ -f $SEEDED ]] && echo yes || echo no)" "yes"
is "and leaves it at the packaged default's EXPOSED mode, not this machine's" \
   "$(qa_mode_private "$SEEDED")" "both"
# The seed must carry no URL, or a scenario could not tell a credential
# ARRIVING from one that was there all along.
is "and the seed carries no playlistUrl and no epgUrl" \
   "$(grep -c -E 'playlistUrl|epgUrl' "$SEEDED" 2>/dev/null || true)" "0"
# The counter-case for the mode: a seed that inherited the caller's umask
# would be 0600 on a machine like this one and the tightening would never be
# exercised. That is the "green because the fixture was already right" shape,
# so the seeded mode is asserted to be the exposed one and not merely "a mode".
is "a umask-created file here would have been private, which is why the mode is forced" \
   "$(umask 077; : >"$TMP/umaskprobe"; qa_mode_private "$TMP/umaskprobe")" "private"

# ============================================================ qa_harness_home

section "qa_harness_home / F-HARNESS-20: the harness's own HOME"

# Each case runs in a subshell over a fresh environment so one case's exports
# cannot be the next one's starting point. The "real home" is a directory
# under $TMP; nothing here names the caller's.
HH="$TMP/hh"
mkdir -p "$HH/real/.config" "$HH/scratch" "$HH/elsewhere"
hh() {  # hh <shell-snippet>: run it after qa_harness_home over a known env
  env -u OMARCHY_IPTV_HARNESS_REAL_HOME -u MPV_HOME -u XCOMPOSEFILE \
    HOME="$HH/real" XDG_CONFIG_HOME="$HH/real/.config" XDG_DATA_HOME="$HH/real/.local/share" \
    XDG_CACHE_HOME="$HH/real/.cache" XDG_STATE_HOME="$HH/real/.local/state" \
    XDG_RUNTIME_DIR="$HH/run" "${@:2}" \
    bash -c '. "$1"; qa_harness_home "$2" || exit $?; eval "$3"' hh "$HERE/qa-lib.sh" "$HH/scratch" "$1"
}
is "HOME is the scratch home"                 "$(hh 'printf %s "$HOME"')"            "$HH/scratch/home"
is "XDG_CONFIG_HOME is the scratch home's .config, agreeing with \$HOME/.config" \
   "$(hh 'printf %s "$XDG_CONFIG_HOME"')" "$HH/scratch/home/.config"
is "XDG_DATA_HOME is inside the scratch home" "$(hh 'printf %s "$XDG_DATA_HOME"')"   "$HH/scratch/home/.local/share"
is "XDG_CACHE_HOME is the harness's cache/"   "$(hh 'printf %s "$XDG_CACHE_HOME"')"  "$HH/scratch/cache"
is "XDG_STATE_HOME is the harness's state/"   "$(hh 'printf %s "$XDG_STATE_HOME"')"  "$HH/scratch/state"
is "XDG_RUNTIME_DIR is left alone (a driver keeps the real one; run.sh moves it)" \
   "$(hh 'printf %s "$XDG_RUNTIME_DIR"')" "$HH/run"
is "the home it replaced is recorded" \
   "$(hh 'printf %s "$OMARCHY_IPTV_HARNESS_REAL_HOME"')" "$HH/real"
is "and a second call, HOME already the scratch one, keeps the first record" \
   "$(hh 'qa_harness_home "$HH_S" >/dev/null; printf %s "$OMARCHY_IPTV_HARNESS_REAL_HOME"' HH_S="$HH/scratch")" "$HH/real"
is "MPV_HOME inside the real home is dropped (it bypasses HOME entirely)" \
   "$(hh 'printf %s "${MPV_HOME-UNSET}"' MPV_HOME="$HH/real/.config/mpv")" "UNSET"
is "MPV_HOME somewhere else is kept (tls-scenario.sh points it at its own work dir)" \
   "$(hh 'printf %s "${MPV_HOME-UNSET}"' MPV_HOME="$HH/elsewhere/mpv")" "$HH/elsewhere/mpv"
is "XCOMPOSEFILE inside the real home is dropped" \
   "$(hh 'printf %s "${XCOMPOSEFILE-UNSET}"' XCOMPOSEFILE="$HH/real/.XCompose")" "UNSET"
is "it creates nothing (the gate runs check-tree halves that call it)" \
   "$(hh ':' >/dev/null 2>&1; qa_tree_count "$HH/scratch" -mindepth 1)" "0"
st "a relative scratch directory is refused, status 2" 2 \
   bash -c '. "$1"; qa_harness_home relative/dir' hh "$HERE/qa-lib.sh"
is "and refused means nothing was exported" \
   "$(env HOME="$HH/real" bash -c '. "$1"; qa_harness_home relative/dir 2>/dev/null; printf %s "$HOME"' hh "$HERE/qa-lib.sh")" "$HH/real"
# A driver that isolated itself starts run.sh with HOME already the scratch
# one; the theme run.sh copies must still come from the home the driver
# REPLACED, which may not be the password database's.
is "qa_harness_real_home prefers the recorded home over the password database's" \
   "$(env OMARCHY_IPTV_HARNESS_REAL_HOME="$HH/real" HOME="$HH/scratch/home" bash -c '. "$1"; qa_harness_real_home "$2"' hh "$HERE/qa-lib.sh" "$HH/scratch")" \
   "$HH/real"
# HOME already inside the scratch tree with no record: the password
# database's home, never the scratch one, or the theme copy would copy the
# harness onto itself.
is "qa_harness_real_home never answers with the scratch tree itself" \
   "$(env -u OMARCHY_IPTV_HARNESS_REAL_HOME HOME="$HH/scratch/home" bash -c '. "$1"; qa_harness_real_home "$2"' hh "$HERE/qa-lib.sh" "$HH/scratch")" \
   "$(getent passwd "$(id -u)" | cut -d: -f6)"

# ================== off the desk: shot's monitor, P10's player (F-HARNESS-58, -55)

section "run.sh shot / F-HARNESS-58: a nested target is never asked through the session's Hyprland"

# `shot` asked `hyprctl monitors` in the caller's environment and handed the
# answer to `grim -o`, whatever compositor the harness was pointed at: under
# a rig that passes the owner's signature in, the SESSION's Hyprland named a
# monitor the cage does not have. The real run.sh runs here over a stub
# hyprctl and a stub grim that record their arguments and the signature they
# were handed; the runtime directory is the one built for qa_target_nested
# above, so nothing reads the owner's.
SH="$TMP/sh"; mkdir -p "$SH/bin" "$SH/h/root"; : >"$SH/h/root/shell.qml"
cat >"$SH/bin/hyprctl" <<'SH_HYPRCTL'
#!/bin/bash
printf '%s sig=%s\n' "$*" "${HYPRLAND_INSTANCE_SIGNATURE-unset}" >>"$SH_LOG.hyprctl"
echo '[{"name":"DESK-MONITOR-1","focused":true}]'
SH_HYPRCTL
cat >"$SH/bin/grim" <<'SH_GRIM'
#!/bin/bash
printf '%s\n' "$*" >>"$SH_LOG.grim"
: >"${@: -1}"
SH_GRIM
chmod +x "$SH/bin/hyprctl" "$SH/bin/grim"
sh_run() {   # sh_run <wayland-display>: `run.sh shot --any-surface s` toward it -> its status
  : >"$SH/log.hyprctl"; : >"$SH/log.grim"
  env -u WLR_BACKENDS -u WLR_RENDERER SH_LOG="$SH/log" PATH="$SH/bin:$PATH" \
    OMARCHY_IPTV_HARNESS_DIR="$SH/h" XDG_RUNTIME_DIR="$TN" HYPRLAND_INSTANCE_SIGNATURE=tnsig \
    WAYLAND_DISPLAY="$1" timeout 20 "$ROOT/scripts/dev-harness/run.sh" shot --any-surface s >"$SH/out" 2>&1
  echo $?
}
is "a shot toward a nested target succeeds" "$(sh_run wayland-cage)" "0"
is "and never asks hyprctl, the session's signature inherited or not" "$(wc -l <"$SH/log.hyprctl" | tr -d ' ')" "0"
is "and grim is handed the file alone, no output name" "$(cat "$SH/log.grim")" "$SH/h/shots/s.png"
is "and the file's path is still the verb's answer" "$(tail -n 1 "$SH/out")" "$SH/h/shots/s.png"
is "a shot on the desk succeeds" "$(sh_run wayland-tn)" "0"
is "and asks the session's Hyprland for its monitors, as before" "$(cat "$SH/log.hyprctl")" "monitors -j sig=tnsig"
is "and grim is handed the focused monitor" "$(cat "$SH/log.grim")" "-o DESK-MONITOR-1 $SH/h/shots/s.png"

section "player-scenario P10 / F-HARNESS-55: a player a driver starts itself inherits no desk display"

# P10 runs `player start` from the DRIVER's environment, outside run.sh, so
# harness_env's drop never reaches it: it adopts in every recorded run, and
# spawns mpv when there is nothing to adopt. The call is taken out of the
# scenario whole and run over a stub python3 that records what it was
# handed.
P10="$TMP/p10"; mkdir -p "$P10/bin"
cat >"$P10/bin/python3" <<'P10_PY'
#!/bin/bash
printf 'display=%s sig=%s argv=%s\n' "${DISPLAY-unset}" "${HYPRLAND_INSTANCE_SIGNATURE-unset}" "$*" >>"$P10_LOG"
P10_PY
chmod +x "$P10/bin/python3"
st "P10's own start is found, whole" 0 qa_extract "$ROOT/scripts/dev-harness/player-scenario.sh" \
   'omarchy-iptv" player start --socket "\$SOCK" --cache-dir "\$cache" \\$' '--seq 9999' 3
qa_extract "$ROOT/scripts/dev-harness/player-scenario.sh" \
   'omarchy-iptv" player start --socket "\$SOCK" --cache-dir "\$cache" \\$' '--seq 9999' 3 >"$P10/call.sh" || : >"$P10/call.sh"
( export DISPLAY=:77 HYPRLAND_INSTANCE_SIGNATURE=desksig P10_LOG="$P10/log" PATH="$P10/bin:$PATH"
  PLUGIN_ROOT=/p10/root SOCK=/p10/sock cache=/p10/cache LOG="$P10/driver.log"
  . "$P10/call.sh" )
is "the helper P10 starts is handed neither the driver's DISPLAY nor its signature" \
   "$(cat "$P10/log" 2>/dev/null)" \
   "display=unset sig=unset argv=/p10/root/bin/omarchy-iptv player start --socket /p10/sock --cache-dir /p10/cache --id t:live1 --seq 9999"
# The join: every `player start` a scenario driver runs itself. Two today,
# P10's and l_old_start's; a third written without the drop turns this red.
p10_all=$(grep -c 'bin/omarchy-iptv" player start' "$ROOT"/scripts/dev-harness/*-scenario.sh | awk -F: '{ n += $2 } END { print n + 0 }')
p10_off=$(grep -c '^ *env -u DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE .*bin/omarchy-iptv" player start' "$ROOT"/scripts/dev-harness/*-scenario.sh | awk -F: '{ n += $2 } END { print n + 0 }')
is "every player start a scenario driver runs itself drops both" "$p10_all $p10_off" "2 2"

# ======================================= AF_UNIX socket paths (F-HARNESS-104)

section "scenario readers taken out and run / F-HARNESS-57, F-HARNESS-52"

# Two reads a live scenario makes, each a function in its scenario so that it
# can be taken out whole (qa_extract) and run here on inputs chosen to fool
# the read it replaced. Neither scenario runs in the gate; these do.
SR=$TMP/sr; mkdir -p "$SR"
SRC_SC=$ROOT/scripts/dev-harness/sources-scenario.sh
TLS_SC=$ROOT/scripts/dev-harness/tls-scenario.sh

# F-HARNESS-57: "sources() carries no URL" was `! grep -q "://"` over the
# reply, which a dead IPC satisfies. The first case is that one: on the old
# line it PASSED.
st "sources_reply_clean is taken out of sources-scenario.sh whole" 0 qa_extract "$SRC_SC" '^sources_reply_clean\(\) \{' '^\}$'
qa_extract "$SRC_SC" '^sources_reply_clean\(\) \{' '^\}$' >"$SR/src.sh" && . "$SR/src.sh"
st "a dead IPC's empty reply is NOT a reply without a URL" 1 sources_reply_clean "" k1
is "(the old line's own expression passes that empty reply)" "$(! grep -q "://" <<<"" && echo passes)" "passes"
st "a reply that names the source and holds no URL is clean" 0 sources_reply_clean '[{"id":"k1","label":"A","host":"h.test"},{"id":"k2","label":"B"}]' k1
st "the same reply with a URL anywhere in it is not" 1 sources_reply_clean '[{"id":"k1","label":"A","host":"http://h.test/x"}]' k1
st "a reply that does not name the source is not" 1 sources_reply_clean '[{"id":"k2","label":"B"}]' k1
st "the harness's answer with no service, [], is not" 1 sources_reply_clean '[]' k1
st "a reply that is not JSON is not" 1 sources_reply_clean 'QSFAIL: no running instances' k1
st "a JSON reply that is not a list is not" 1 sources_reply_clean '{"id":"k1"}' k1
st "an EMPTY id to look for proves nothing, so it is not" 1 sources_reply_clean '[{"id":"","label":"A"}]' ""
is "and the scenario's check calls it with the reply and the active key" \
   "$(qa_count '^check "sources\(\) answers, naming the active source, and carries no URL" .sources_reply_clean "\$\(ipc sources\)" "\$K1".$' "$SRC_SC")" "1"

# F-HARNESS-52: S5 read the LAST token and the COUNT of `--tls-verify=yes`
# from the space-joined command line. A stand-in whose argv holds the token
# only INSIDE one item's value reads as both layers there, and as neither
# item by item.
st "argv_tls is taken out of tls-scenario.sh whole" 0 qa_extract "$TLS_SC" '^argv_tls\(\) \{' '^\}$'
qa_extract "$TLS_SC" '^argv_tls\(\) \{' '^\}$' >"$SR/tls.sh" && . "$SR/tls.sh"
printf '#!/bin/bash\nwhile :; do sleep 0.1; done\n' >"$SR/standin"; chmod +x "$SR/standin"
sr_start() {   # sr_start <args...> -> sets sr_pid once its argv can be read
  "$SR/standin" "$@" >/dev/null 2>&1 & sr_pid=$!
  local i; for ((i = 0; i < 50; i++)); do [[ $(qa_cmdline "$sr_pid" 2>/dev/null) == *standin* ]] && break; sleep 0.1; done
}
sr_stop() { kill "$sr_pid" 2>/dev/null; wait "$sr_pid" 2>/dev/null; }
sr_start --idle=once --tls-verify=yes --profile=evil --tls-verify=yes
is "an honest argv: two items, and the last is the token" "$(argv_tls "$sr_pid")" "yes:2 last:1"
sr_stop
sr_start --idle=once "--force-media-title=a --tls-verify=yes b --tls-verify=yes"
is "the token only INSIDE one item's value: no item, and not the last" "$(argv_tls "$sr_pid")" "yes:0 last:0"
sr_joined=$(qa_cmdline "$sr_pid")
is "(the joined string S5 used to read calls that same argv both layers)" \
   "$(awk '{ print $NF }' <<<"$sr_joined") $(grep -o -- '--tls-verify=yes' <<<"$sr_joined" | wc -l | tr -d ' ')" "--tls-verify=yes 2"
sr_stop
sr_start --tls-verify=yes --profile=evil
is "the token present but not last" "$(argv_tls "$sr_pid")" "yes:1 last:0"
sr_stop
is "an empty pid is NOARGV, never the kernel's command line" "$(argv_tls "")" "NOARGV"
is "a pid that is not a number is NOARGV" "$(argv_tls "12x")" "NOARGV"
is "S5 reads both from argv_tls, and the joined-string reads are gone" \
   "$(qa_count '^s5_tls=\$\(argv_tls "\$s5_pid"\)$' "$TLS_SC") $(qa_count '(awk|grep -o).*<<<"\$s5_cmd"' "$TLS_SC")" "1 0"

section "qa_sock_fits / qa_cage_runtime_fits / F-HARNESS-104: a socket path that cannot fit"

# Four nested cages aborted on 2026-11-08 and 09, each leaving a core and a
# crash card on the owner's desktop, because the clip preflight ran under
# scratch XDG_RUNTIME_DIRs of 113 to 123 bytes and cage could not make its
# socket there. NOTHING here starts cage, quickshell, a player or a
# compositor: the predicates are called directly, and every script that would
# start cage is run with stand-ins first on PATH that only append their name
# to a log, which must stay empty. The one real process started is a
# dbus-daemon through private-bus.sh, the positive control at dbus's own
# limit. The directories live under a SHORT root of their own, whatever
# TMPDIR says, so each length below is exact.
SP=$(mktemp -d /tmp/qa-fh104.XXXXXX)
trap 'chmod -R u+rwX "$SP" 2>/dev/null; rm -rf -- "$TMP" "$SP"' EXIT
# sp_path <bytes> [<first>]: a path under $SP exactly <bytes> BYTES long,
# <first> and then r's.
sp_path() {
  local n=$1 d="$SP/${2:-}r"
  local LC_ALL=C
  while (( ${#d} < n )); do d+=r; done
  printf '%s\n' "$d"
}
D96=$(sp_path 96); D97=$(sp_path 97)
mkdir -p "$D96" "$D97"
# cf [<XDG_RUNTIME_DIR>]: qa_cage_runtime_fits' status and the number of lines
# it wrote to stderr (kept in $SP/cf.err), in a subshell started in $SP. No
# argument: XDG_RUNTIME_DIR unset.
cf() {
  ( cd "$SP" || exit 9
    if (( $# )); then export XDG_RUNTIME_DIR=$1; else unset XDG_RUNTIME_DIR; fi
    qa_cage_runtime_fits 2>"$SP/cf.err"
    printf '%s %s\n' "$?" "$(wc -l <"$SP/cf.err" | tr -d ' ')" )
}
is "96 bytes fits: \$XDG_RUNTIME_DIR/wayland-NN and its NUL fill sun_path's 108 exactly, and nothing is said" \
   "$(cf "$D96")" "0 0"
is "97 bytes is refused, in one line" "$(cf "$D97")" "1 1"
is "and that line names the variable, its bytes, the socket, the limit and the most it may hold" \
   "$(<"$SP/cf.err")" \
   "REFUSING to start cage: XDG_RUNTIME_DIR is 97 bytes ($D97), so the socket \$XDG_RUNTIME_DIR/wayland-NN needs 109 bytes with its NUL, past the 108-byte limit, and cage could not make it (F-HARNESS-104); give XDG_RUNTIME_DIR at most 96 bytes"
# Bytes, not characters: a name with one two-byte character in it, 96
# characters and 97 bytes long, read in a UTF-8 locale.
DMB=$(sp_path 97 "$(printf '\303\251')")
mkdir -p "$DMB"
is "the precondition: a UTF-8 locale counts that 97-byte name as 96 characters" \
   "$(env LC_ALL=C.UTF-8 bash -c 'printf %s "${#1}"' mb "$DMB")" "96"
is "and it is refused there all the same: sun_path holds bytes" \
   "$(env LC_ALL=C.UTF-8 XDG_RUNTIME_DIR="$DMB" bash -c '. "$1"; qa_cage_runtime_fits 2>/dev/null; printf %s "$?"' mb "$HERE/qa-lib.sh")" "1"
is "unset is refused: cage would exit 1 before it makes a display" "$(cf)" "1 1"
# The review of cce5548: cage 0.3.1 checks for an unset XDG_RUNTIME_DIR itself
# and returns 1 before any display exists, so it never reaches libwayland or
# the abort; only an empty or relative one does. The line says which.
is "and its line says cage exits before a display, not that it aborts" "$(<"$SP/cf.err")" \
   "REFUSING to start cage: XDG_RUNTIME_DIR is unset, so cage would exit 1 before it makes a display (no abort) and measure nothing (F-HARNESS-104); give it a directory of at most 96 bytes"
is "empty is refused" "$(cf '')" "1 1"
is "and its line says libwayland makes no socket and cage aborts" "$(<"$SP/cf.err")" \
   "REFUSING to start cage: XDG_RUNTIME_DIR is empty, so libwayland makes no socket and cage aborts (F-HARNESS-104)"
mkdir -p "$SP/rel"
is "a relative one is refused, though it names a directory here" "$(cf rel)" "1 1"
is "one that does not exist is refused" "$(cf "$SP/none")" "1 1"
: >"$SP/afile"
is "a file is refused, though this user can write it" "$(cf "$SP/afile")" "1 1"
mkdir -p "$SP/ro"; chmod 0500 "$SP/ro"
is "a directory this user cannot write is refused" "$(cf "$SP/ro")" "1 1"
# sf <args>: qa_sock_fits' status and its stderr's line count.
sf() { ( qa_sock_fits "$@" 2>"$SP/sf.err"; printf '%s %s\n' "$?" "$(wc -l <"$SP/sf.err" | tr -d ' ')" ); }
is "qa_sock_fits: an empty directory is refused, not counted as a short one" "$(sf who LABEL '' /x)" "1 1"
is "qa_sock_fits: a suffix that is not a path is a usage error (2)" "$(sf who LABEL /d x)" "2 1"
is "the bus: a DIR of 83 bytes fits dbus-daemon's own 99 and the NUL" \
   "$(sf bus DIR "$(sp_path 83)" "$QA_SOCK_DBUS" "$QA_DBUS_ROOM")" "0 0"
is "and one of 84 does not" "$(sf bus DIR "$(sp_path 84)" "$QA_SOCK_DBUS" "$QA_DBUS_ROOM")" "1 1"
is "the harness shell: a harness directory of 61 bytes leaves room for quickshell's IPC socket" \
   "$(sf qs HD "$(sp_path 61)" "/runtime$QA_SOCK_QUICKSHELL")" "0 0"
is "and one of 62 does not" "$(sf qs HD "$(sp_path 62)" "/runtime$QA_SOCK_QUICKSHELL")" "1 1"

# Every script under scripts/ that starts cage, run to its refusal. The
# stand-ins: each appends its own name to $SP/ran and exits 1, except unshare,
# which logo-scenario.sh asks for a namespace before it reaches the check and
# which must answer 0 to get there (it starts nothing either way).
FB="$SP/bin"; mkdir -p "$FB"
for fb_t in cage quickshell qs wtype wl-copy wl-paste dbus-probe; do
  printf '#!/bin/sh\necho %s >>"%s"\nexit 1\n' "$fb_t" "$SP/ran" >"$FB/$fb_t"
done
printf '#!/bin/sh\necho unshare >>"%s"\nexit 0\n' "$SP/ran" >"$FB/unshare"
chmod 0755 "$FB"/*
# fh_case <label> <first-line glob> <XDG_RUNTIME_DIR> <must-not-exist> <cmd...>:
# one check -- the status, whether the first line out matches, how many
# stand-ins for a starter ran, and whether <must-not-exist> was made -- which
# must read "2|matched|0|none". Bounded, so a check that has stopped refusing
# (rule 11's mutations) cannot hold this file up: a scenario that gets past it
# meets a stand-in cage and gives up within its own 10 s.
fh_case() {
  local label=$1 glob=$2 rt=$3 never=$4 rc first
  shift 4
  : >"$SP/ran"
  env -u CLIP_CAGE_BIN -u KEY_CAGE_BIN -u LOGO_CAGE_BIN -u OPEN_CAGE_BIN -u LOGO_UNSHARE_BIN \
      -u WAYLAND_DISPLAY -u DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE -u OMARCHY_IPTV_HARNESS_DIR \
      XDG_RUNTIME_DIR="$rt" PATH="$FB:$PATH" DBUS_SESSION_BUS_ADDRESS="unix:path=$SP/no-bus" \
      FH104_HD="$never" timeout -k 5 120 "$@" >"$SP/run.out" 2>&1
  rc=$?
  first=$(head -n 1 "$SP/run.out")
  # shellcheck disable=SC2053
  [[ $first == $glob ]] && first=matched
  is "$label" \
     "$rc|$first|$(qa_count '^(cage|quickshell|qs|wtype|wl-copy|wl-paste|dbus-probe)$' "$SP/ran")|$([[ -e $never ]] && echo made || echo none)" \
     "2|matched|0|none"
}
# A scenario's own harness directory reaches it as FH104_HD, which the
# command sets as OMARCHY_IPTV_HARNESS_DIR: a refusal must not have made it.
FH_CAGE="REFUSING to start cage: XDG_RUNTIME_DIR is 97 bytes (*"
FHD=$SP/h
fh_case "clip-scenario.sh check-tree, the gate's preflight that aborted four cages: refused, cage never run" \
  "$FH_CAGE" "$D97" "$FHD-clip" bash -c 'OMARCHY_IPTV_HARNESS_DIR=$FH104_HD exec bash "$1" check-tree' fh "$ROOT/scripts/dev-harness/clip-scenario.sh"
fh_case "clip-scenario.sh live: refused above its transcript" \
  "$FH_CAGE" "$D97" "$FHD-clip" bash -c 'OMARCHY_IPTV_HARNESS_DIR=$FH104_HD exec bash "$1" live' fh "$ROOT/scripts/dev-harness/clip-scenario.sh"
# F-HARNESS-45's second layer for the gate's own cage, which clip-scenario.sh
# starts outside private-bus.sh (the review of 40afe25: the record said the
# preflight had a core limit of its own, and each of the four aborts stored
# a core). A stand-in cage reads its soft core limit, then reports the
# caller's display as its own, which the scenario refuses before it drives
# anything (exit 2); its cleanup kills the stand-in by the pid it wrote. Run
# with the soft limit raised to the hard one, so a 0 is the scenario's own.
# [Amended 2026-12-05, F-HARNESS-114's open half: the expectation is
# unchanged. OLD stand-in: it wrote the display and its own pid itself, in
# the folder of the child script it was handed, and exec'd a bare
# `sleep 20`. NEW: it runs the child script it is handed under the display
# it reports, as a real cage runs it and as the rcage stand-in below does,
# so the child becomes `$WORK/cage-child` and the cleanup's named TERM
# reaches it; the bare sleep named nothing of the run, and the cleanup now
# leaves such a process alone, so the old stand-in outlived the case by
# its own 20 s.]
CORE_CAGE="$SP/core-cage"
cat >"$CORE_CAGE" <<CORE
#!/bin/bash
ulimit -S -c >"$SP/core-soft"
[[ \${1-} == -- ]] && shift
WAYLAND_DISPLAY=wayland-1 exec "\$@"
CORE
chmod 0755 "$CORE_CAGE"
is "the precondition: this run can raise its soft core limit above 0" \
   "$(ulimit -S -c "$(ulimit -H -c)" 2>/dev/null; [[ $(ulimit -S -c) != 0 ]] && echo raised || ulimit -S -c)" "raised"
: >"$SP/ran"; rm -f "$SP/core-soft"
( ulimit -S -c "$(ulimit -H -c)" 2>/dev/null
  env -u WAYLAND_DISPLAY -u DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE -u OMARCHY_IPTV_HARNESS_DIR \
    CLIP_CAGE_BIN="$CORE_CAGE" XDG_RUNTIME_DIR="$D96" OMARCHY_IPTV_HARNESS_DIR="$SP/hcore" PATH="$FB:$PATH" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=$SP/no-bus" \
    timeout -k 5 60 bash "$ROOT/scripts/dev-harness/clip-scenario.sh" check-tree >"$SP/core.out" 2>&1
  printf '%s\n' "$?" >"$SP/core.rc" )
is "clip-scenario.sh starts its cage under a soft core limit of 0, and refuses the stand-in's display before it drives anything" \
   "$(cat "$SP/core-soft" 2>/dev/null || echo unread)|$(cat "$SP/core.rc")|$(qa_count "^REFUSING: cage's child reports display 'wayland-1'" "$SP/core.out")|$(qa_count '^(cage|quickshell|qs|wtype|wl-copy|wl-paste)$' "$SP/ran")" \
   "0|2|1|0"
fh_case "key-scenario.sh live: refused above its export and transcript" \
  "$FH_CAGE" "$D97" "$FHD-key" bash -c 'OMARCHY_IPTV_HARNESS_DIR=$FH104_HD exec bash "$1" live' fh "$ROOT/scripts/dev-harness/key-scenario.sh"
fh_case "logo-scenario.sh live: refused above its export and transcript" \
  "$FH_CAGE" "$D97" "$FHD-logo" bash -c 'OMARCHY_IPTV_HARNESS_DIR=$FH104_HD exec bash "$1" live' fh "$ROOT/scripts/dev-harness/logo-scenario.sh"
fh_case "open-scenario.sh live: refused above its export and transcript" \
  "$FH_CAGE" "$D97" "$FHD-open" bash -c 'OMARCHY_IPTV_HARNESS_DIR=$FH104_HD exec bash "$1" live' fh "$ROOT/scripts/dev-harness/open-scenario.sh"
# D-REL-14 (call (h), 2026-11-23): rewind-scenario.sh's cage arm starts cage
# too, and asks above its EXIT trap, so a refusal starts nothing and its
# cleanup never runs run.sh toward a harness directory it would make.
fh_case "rewind-scenario.sh --cage: refused above its trap, its export and its transcript" \
  "$FH_CAGE" "$D97" "$FHD-rewind" bash -c 'OMARCHY_IPTV_HARNESS_DIR=$FH104_HD exec bash "$1" --cage' fh "$ROOT/scripts/dev-harness/rewind-scenario.sh"
# D-REL-14, the review of the cage arm (lane-fix-relsplit3, 2026-11-23): the
# arm's refusal of the LIVE session, which no case above reaches (they refuse
# before cage starts) and no caged run reaches either (its cage reports a
# nested display). cage_start and cage_stop are taken out of the scenario
# whole and run in a subshell beside a stand-in cage that runs the child
# script itself, under the display it is told to report: the child writes
# that display and its own pid and becomes `$WORK/cage-child`, as under a
# real cage, so cage_stop ends it by that name. REAL_RUNTIME is a directory
# of this run's, so no display named here resolves to a real socket, and the
# caller's display and signature are handed in the way the scenario reads
# them at its top (LIVE_DISPLAY, CALLER_SIGNATURE). Nothing else starts.
RCG=$SP/rcage
mkdir -p "$RCG/bin" "$RCG/rt/hypr/qasig"
cat >"$RCG/bin/cage" <<'RCGSTUB'
#!/bin/bash
[[ ${1-} == -- ]] && shift
WAYLAND_DISPLAY=$RCG_SHOWN exec "$@"
RCGSTUB
chmod 0755 "$RCG/bin/cage"
# The session's own Hyprland, as qa_target_nested reads it: pid, then the
# name of its Wayland socket.
printf '4242\nwayland-7\n' >"$RCG/rt/hypr/qasig/hyprland.lock"
st "rewind-scenario.sh's cage_start is taken out of it whole" 0 qa_extract "$RSC" '^cage_start\(\) \{$' '^\}$'
st "and its cage_stop" 0 qa_extract "$RSC" '^cage_stop\(\) \{$' '^\}$'
qa_extract "$RSC" '^cage_start\(\) \{$' '^\}$' >"$RCG/start.sh" || : >"$RCG/start.sh"
qa_extract "$RSC" '^cage_stop\(\) \{$' '^\}$' >"$RCG/stop.sh" || : >"$RCG/stop.sh"
# rcg <display cage reports> <caller's display> <caller's signature>:
# "<status>|<REFUSING lines naming it>|<cage_stop's verdict>|<accepted or
# refused>". cage_stop runs on the subshell's exit either way.
rcg() {
  local w rc
  w=$(mktemp -d "$RCG/w.XXXXXX")
  ( unset WLR_BACKENDS WLR_RENDERER WAYLAND_DISPLAY HYPRLAND_INSTANCE_SIGNATURE
    export PATH="$RCG/bin:$PATH" RCG_SHOWN=$1
    WORK=$w REAL_RUNTIME=$RCG/rt LIVE_DISPLAY=$2 CALLER_SIGNATURE=$3
    CAGE_PID="" CAGE_CHILD="" NESTED="" CAGE_VERDICT=""
    . "$RCG/start.sh"; . "$RCG/stop.sh"
    trap 'cage_stop; printf "%s\n" "$CAGE_VERDICT" >"$w/verdict"' EXIT
    cage_start 30 2>"$w/err"
    : >"$w/accepted"
  ) >/dev/null 2>&1
  rc=$?
  printf '%s|%s|%s|%s\n' "$rc" \
    "$(qa_count "^REFUSING: cage's child reports display '$1', which is the live session" "$w/err")" \
    "$(cat "$w/verdict" 2>/dev/null || echo unread)" "$([[ -e $w/accepted ]] && echo accepted || echo refused)"
}
is "rewind --cage refuses a nested display named wayland-1, whatever the caller's display, and its cage is gone after" \
   "$(rcg wayland-1 wayland-0 '')" "2|1|gone|refused"
is "and the caller's own display, by name" "$(rcg wayland-5 wayland-5 '')" "2|1|gone|refused"
is "and the socket the caller's own Hyprland names in its lock (qa_target_nested, asked with the caller's signature)" \
   "$(rcg wayland-7 wayland-3 qasig)" "2|1|gone|refused"
# [Amended 2026-12-05, F-HARNESS-145. OLD: the display the stand-in
# signature's lock names, asked with no signature, was "a nested display
# none of those names" and was driven, "0|0|gone|accepted". That is the
# dropped-signature call: the socket qasig's lock names under this runtime is
# the session's own whoever asks, and qa_off_desk, which cage_start asks now,
# reads every instance folder beside it. NEW: refused, as with the signature.]
is "a dropped signature: the socket the session's own lock names is refused with no signature too" "$(rcg wayland-7 wayland-3 '')" "2|1|gone|refused"
is "control: a nested display no lock names is driven, the signature inherited" "$(rcg wayland-8 wayland-3 qasig)" "0|0|gone|accepted"
# The signature has to be read where the scenario still has it: the cage arm
# unsets HYPRLAND_INSTANCE_SIGNATURE for everything it starts, and the bare
# variable is all cage_start would see below that line. So the scenario's own
# lines, from its LIVE_DISPLAY read down to that unset, run here as the cage
# arm runs them, and what they leave is compared: a read in the wrong place
# and a read of the wrong value are both red (the final recheck of
# relsplit-3: an emptied `CALLER_SIGNATURE=` passed a check of the line's
# place alone, and disarmed the lock branch of cage_start's refusal).
caller_reads() {
  local from to body
  from=$(tr_line rewind-scenario.sh "^LIVE_DISPLAY=")
  to=$(tr_line rewind-scenario.sh "^(( CAGE )) && unset DISPLAY HYPRLAND_INSTANCE_SIGNATURE$")
  [[ -n $from && -n $to ]] && (( from < to )) || { echo "no range ($from..$to)"; return; }
  body=$(sed -n "${from},${to}p" "$ROOT/scripts/dev-harness/rewind-scenario.sh") || { echo "unread"; return; }
  env -i PATH="$PATH" CAGE=1 WAYLAND_DISPLAY=wayland-9 HYPRLAND_INSTANCE_SIGNATURE=rcgsig DISPLAY=:9 \
    bash -c "$body"'
printf "%s|%s|%s|%s" "$LIVE_DISPLAY" "$CALLER_SIGNATURE" "${HYPRLAND_INSTANCE_SIGNATURE-unset}" "${DISPLAY-unset}"'
}
is "and the scenario's own lines keep the caller's display and signature above the line that unsets them" \
   "$(caller_reads)" "wayland-9|rcgsig|unset|unset"
# F-HARNESS-128 (the daily run, 2026-11-24): key-scenario's, logo-scenario's
# and open-scenario's cage_start carry the same refusal by name (the caller's
# display, or wayland-1) and nothing drove it either: their fh_case refusals
# stop above cage, and a caged run's cage reports a nested display. Each
# scenario's own cage_start and cage_stop run here beside the stand-in cage
# above, handed in as the scenario's CAGE_BIN. None of the three asked the
# session's lock then, so there was no third branch to drive.
# [2026-12-10, F-HARNESS-128's last half (the daily run): they ask it now,
# through qa_off_desk as rewind-scenario's cage arm does, and so does
# clip-scenario, whose cage_start joins the loop: the socket the stand-in
# lock names (wayland-7 under this run's runtime folder) is refused with no
# signature in reach, and the control moves to a display no lock names.
# clip's cage_start goes on to hold a virtual keyboard and its cage_stop
# ends it through the scenario's kill_pid; both are stood in for here, so
# its control starts no wtype.] open-scenario's
# cage_stop keeps no verdict, so "gone" is read off the child's own pid, the
# one the child wrote, for all three, as cage_stop returns: `left` if the
# child outlived it, `slow` if it returned only once the child's own 30 s
# were up (a stop that ends nothing waits the child out).
# cgs <scenario> <display cage reports> <caller's display>:
# "<status>|<REFUSING lines naming it>|<the child gone or left>|<accepted or
# refused>".
cgs() {
  local sc="$ROOT/scripts/dev-harness/$1-scenario.sh" w rc pid said
  w=$(mktemp -d "$RCG/w.XXXXXX")
  qa_extract "$sc" '^cage_start\(\) \{$' '^\}$' >"$w/start.sh" || { echo "cage_start not taken out"; return; }
  qa_extract "$sc" '^cage_stop\(\) \{$' '^\}$' >"$w/stop.sh" || { echo "cage_stop not taken out"; return; }
  ( unset WLR_BACKENDS WLR_RENDERER WAYLAND_DISPLAY HYPRLAND_INSTANCE_SIGNATURE
    export RCG_SHOWN=$2
    WORK=$w REAL_RUNTIME=$RCG/rt LIVE_DISPLAY=$3 CAGE_BIN=$RCG/bin/cage SKIP=77
    CAGE_PID="" CAGE_CHILD="" NESTED="" STOP_VERDICT="" WTYPE_PID=""
    wtype() { :; }
    kill_pid() { :; }
    . "$w/start.sh"; . "$w/stop.sh"
    trap 't=$SECONDS; cage_stop; echo $((SECONDS - t)) >"$w/stop-s"; kill -0 "$(cat "$w/child.pid")" 2>/dev/null && : >"$w/left"' EXIT
    cage_start 30 2>"$w/err"
    : >"$w/accepted"
  ) >/dev/null 2>&1
  rc=$?
  pid=$(cat "$w/child.pid" 2>/dev/null)
  case $1 in
    open) said="^REFUSING: cage's child reports the live display '$2'" ;;
    *) said="^REFUSING: cage's child reports display '$2', which is the live session" ;;
  esac
  printf '%s|%s|%s|%s\n' "$rc" "$(qa_count "$said" "$w/err")" \
    "$(if [[ -z $pid || ! -s $w/stop-s ]]; then echo unread; elif [[ -e $w/left ]]; then echo left; elif (( $(<"$w/stop-s") > 15 )); then echo slow; else echo gone; fi)" \
    "$([[ -e $w/accepted ]] && echo accepted || echo refused)"
}
for cg in key logo open clip; do
  is "$cg-scenario.sh refuses a nested display named wayland-1, whatever the caller's display, and its cage's child is gone after" \
     "$(cgs "$cg" wayland-1 wayland-0)" "2|1|gone|refused"
  is "and the caller's own display, by name" "$(cgs "$cg" wayland-5 wayland-5)" "2|1|gone|refused"
  is "and the socket a Hyprland lock under its runtime folder names, with no signature in reach (qa_off_desk)" \
     "$(cgs "$cg" wayland-7 wayland-3)" "2|1|gone|refused"
  is "control: a nested display neither names and no lock names is driven, and its child ended" "$(cgs "$cg" wayland-8 wayland-3)" "0|0|gone|accepted"
done
fh_case "spikes/first-open/run.sh: refused before it makes its scratch tree" \
  "$FH_CAGE" "$D97" "$FHD-fo" bash -c 'OMARCHY_IPTV_HARNESS_DIR=$FH104_HD exec bash "$1"' fh "$ROOT/scripts/dev-harness/spikes/first-open/run.sh"
FH_HD62=$(sp_path 62 h)
fh_case "spikes/first-open/run.sh, a harness directory its probe quickshells' IPC socket cannot fit under: refused too" \
  "REFUSING to start the probe quickshell: OMARCHY_IPTV_HARNESS_DIR is 62 bytes (*" "$D96" "$FH_HD62" \
  bash -c 'OMARCHY_IPTV_HARNESS_DIR=$FH104_HD exec bash "$1"' fh "$ROOT/scripts/dev-harness/spikes/first-open/run.sh"
fh_case "spikes/filewatch/measure.sh: refused before its work directory, the first line out" \
  "$FH_CAGE" "$D97" "$FHD-fw" bash "$ROOT/scripts/dev-harness/spikes/filewatch/measure.sh" "$ROOT/bin/omarchy-iptv" r24
fh_case "private-bus.sh, whose command is or starts a cage on every documented use: refused, its directory never made" \
  "$FH_CAGE" "$D97" "$SP/pb1" bash "$ROOT/scripts/dev-harness/private-bus.sh" "$SP/pb1" 20 "$FB/dbus-probe"
# F-HARNESS-151 (4) (the daily run, 2026-12-10): a set WAYLAND_SOCKET, empty
# included, is refused by the bus script and by the filewatch spike before
# either makes anything, under a runtime folder that fits (so the refusal
# is this one). Until then both handed it on to the cage's child.
fh_case "private-bus.sh, WAYLAND_SOCKET set: refused before its directory, the bus and its command" \
  "private-bus.sh: REFUSING to start the private bus: WAYLAND_SOCKET is set (7)*" "$D96" "$SP/pbws1" \
  env WAYLAND_SOCKET=7 bash "$ROOT/scripts/dev-harness/private-bus.sh" "$SP/pbws1" 20 "$FB/dbus-probe"
fh_case "and set but empty, which libwayland reads as no display at all" \
  "private-bus.sh: REFUSING to start the private bus: WAYLAND_SOCKET is set (empty)*" "$D96" "$SP/pbws2" \
  env WAYLAND_SOCKET= bash "$ROOT/scripts/dev-harness/private-bus.sh" "$SP/pbws2" 20 "$FB/dbus-probe"
fh_case "spikes/filewatch/measure.sh, WAYLAND_SOCKET set: refused, cage never run" \
  "measure.sh: REFUSING to start cage: WAYLAND_SOCKET is set (7)*" "$D96" "$SP/fwws-none" \
  env WAYLAND_SOCKET=7 bash "$ROOT/scripts/dev-harness/spikes/filewatch/measure.sh" "$ROOT/bin/omarchy-iptv" r24
fh_case "private-bus.sh, a DIR too long for the bus's own socket: refused, where it used to wait 5 s for an address" \
  "REFUSING to start the private bus (dbus-daemon): DIR is 84 bytes (*" "$D96" "$(sp_path 84 b)" \
  bash "$ROOT/scripts/dev-harness/private-bus.sh" "$(sp_path 84 b)" 20 "$FB/dbus-probe"
# The positive control at the bus's limit, the one real process here: a
# 99-byte socket path is one dbus-daemon 1.16 takes, so 84 is the first DIR
# that is refused for a reason, and the bus is up when its command runs.
PB83=$(sp_path 83 b)
pb_ok=$(env -u WAYLAND_DISPLAY -u DISPLAY XDG_RUNTIME_DIR="$D96" \
  timeout -k 5 60 bash "$ROOT/scripts/dev-harness/private-bus.sh" "$PB83" 20 \
  bash -c 'printf "%s\n" "$DBUS_SESSION_BUS_ADDRESS"' 2>/dev/null; printf 'rc=%s' "$?")
is "and a DIR of 83 bytes runs its command on the bus, then leaves nothing" \
   "$([[ $pb_ok == "unix:path=$PB83/dbus-"*rc=0 ]] && echo bus || echo "$pb_ok") $([[ -e $PB83 ]] && echo left || echo gone)" "bus gone"
# Its own 62-byte directory, so a red here is run.sh's and never what
# another case made.
RUN_HD62=$(sp_path 62 j)
fh_case "run.sh start, a harness directory quickshell's IPC socket cannot fit under: refused before anything starts" \
  "\[run.sh] REFUSING to start the harness shell (quickshell): OMARCHY_IPTV_HARNESS_DIR is 62 bytes (*" "$D96" "$RUN_HD62" \
  bash -c 'OMARCHY_IPTV_HARNESS_DIR=$FH104_HD exec bash "$1" --detach --timeout 0 --playlist none' fh "$ROOT/scripts/dev-harness/run.sh"
fh_case "and run.sh ipc, which would otherwise ask a shell that could never answer" \
  "\[run.sh] REFUSING to start the harness shell (quickshell): OMARCHY_IPTV_HARNESS_DIR is 62 bytes (*" "$D96" "$RUN_HD62" \
  bash -c 'OMARCHY_IPTV_HARNESS_DIR=$FH104_HD exec bash "$1" ipc state' fh "$ROOT/scripts/dev-harness/run.sh"
# qa-player-scenarios.sh's cold phase binds a stub player at
# $OMARCHY_IPTV_HARNESS_DIR/cold/runtime/omarchy-iptv/mpv.sock: 35 bytes past
# the harness directory. Its copy of this check counted characters and
# stopped at 100; the shared one counts bytes to 108. `print` runs nothing.
qp_setup() {
  env -u WAYLAND_DISPLAY -u DISPLAY OMARCHY_IPTV_HARNESS_DIR="$1" XDG_RUNTIME_DIR="$D96" \
    timeout -k 5 60 bash "$ROOT/scripts/qa-player-scenarios.sh" print H17 2>&1 \
    | qa_count 'SETUP FAILED: .* bytes' /dev/stdin
}
is "qa-player-scenarios.sh: a cold socket of 107 bytes and its NUL is not refused (the old copy refused it)" \
   "$(qp_setup "$(sp_path 72 q)")" "0"
is "and one of 108 is, through the shared check" "$(qp_setup "$(sp_path 73 q)")" "1"
# scripts/check.sh's own clip step, read out of the gate and run over that
# refusal with CLIP_PREFLIGHT_SKIP_OK=1: red, with the reason, never a skip.
CB=$(sed -n '/^clip_log=\$CHECK_TMP\/clip-scenario\.log$/,/^fi$/p' "$ROOT/scripts/check.sh")
is "the gate's clip step is where this reads it" "$(printf '%s\n' "$CB" | head -n 1)" 'clip_log=$CHECK_TMP/clip-scenario.log'
mkdir -p "$SP/ct"; : >"$SP/ran"
env -u CLIP_CAGE_BIN -u WAYLAND_DISPLAY -u DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE \
  XDG_RUNTIME_DIR="$D97" OMARCHY_IPTV_HARNESS_DIR="$FHD-gate" PATH="$FB:$PATH" CLIP_PREFLIGHT_SKIP_OK=1 \
  timeout -k 5 120 bash -c 'ROOT=$1 CHECK_TMP=$2 CLIP_PREFLIGHT_MIN=8 fail=0
ok()  { printf "ok   %s\n" "$*"; }
bad() { printf "FAIL %s\n" "$*"; fail=1; }
eval "$3"
echo "fail=$fail"' cb "$ROOT" "$SP/ct" "$CB" >"$SP/cb.out" 2>&1
is "and it reads that refusal RED, with the reason on its FAIL line, even with CLIP_PREFLIGHT_SKIP_OK=1" \
   "$(qa_count '^FAIL clip preflight \(exit 2\): REFUSING to start cage: XDG_RUNTIME_DIR is 97 bytes' "$SP/cb.out") $(qa_count '^(ok|SKIP) ' "$SP/cb.out") $(tail -n 1 "$SP/cb.out") $(qa_count '^cage$' "$SP/ran")" \
   "1 0 fail=1 0"

section "qa_display_reachable / F-HARNESS-105: a headless offscreen Qt step drops the platform theme"
# Each case runs the predicate under `env -i` with only the variables named,
# so nothing of this run's own session decides it. Sockets are made by
# python3 in this run's own scratch (no display is ever connected to).
DR=$TMP/dr; mkdir -p "$DR/empty" "$DR/run" "$DR/x11" "$DR/x11file"
python3 -I -c 'import socket,sys
for p in sys.argv[1:]:
    socket.socket(socket.AF_UNIX).bind(p)' "$DR/run/wayland-0" "$DR/x11/X7"
: >"$DR/run/wl-file"; : >"$DR/x11file/X7"
dr() { env -i PATH="$PATH" "$@" bash -c '. "$1"; qa_display_reachable; echo $?' dr "$ROOT/scripts/qa-lib.sh" 2>&1; }
is "nothing set: no display" "$(dr)" "1"
is "the lead's headless form (fresh runtime dir, DISPLAY and WAYLAND_DISPLAY unset): no display" "$(dr XDG_RUNTIME_DIR="$DR/empty")" "1"
is "wayland-0 in the runtime dir, WAYLAND_DISPLAY unset: reachable" "$(dr XDG_RUNTIME_DIR="$DR/run")" "0"
is "an empty WAYLAND_DISPLAY reads as wayland-0" "$(dr XDG_RUNTIME_DIR="$DR/run" WAYLAND_DISPLAY=)" "0"
is "a WAYLAND_DISPLAY with no socket behind it: no display" "$(dr XDG_RUNTIME_DIR="$DR/run" WAYLAND_DISPLAY=wl-other)" "1"
is "a WAYLAND_DISPLAY naming a regular file: no display" "$(dr XDG_RUNTIME_DIR="$DR/run" WAYLAND_DISPLAY=wl-file)" "1"
is "an absolute WAYLAND_DISPLAY needs no runtime dir" "$(dr WAYLAND_DISPLAY="$DR/run/wayland-0")" "0"
is "a relative WAYLAND_DISPLAY with no runtime dir: no display" "$(dr WAYLAND_DISPLAY=wayland-0)" "1"
is "a handed-down WAYLAND_SOCKET: reachable" "$(dr WAYLAND_SOCKET=3)" "0"
is "DISPLAY :7 with its socket: reachable" "$(dr DISPLAY=:7 QA_X11_SOCKET_DIR="$DR/x11")" "0"
is "DISPLAY :7.0 with its socket: reachable" "$(dr DISPLAY=:7.0 QA_X11_SOCKET_DIR="$DR/x11")" "0"
is "DISPLAY :8 with no socket: no display" "$(dr DISPLAY=:8 QA_X11_SOCKET_DIR="$DR/x11")" "1"
is "DISPLAY :7 naming a regular file: no display" "$(dr DISPLAY=:7 QA_X11_SOCKET_DIR="$DR/x11file")" "1"
is "a host-form DISPLAY cannot be judged and keeps the theme" "$(dr DISPLAY=remote.test:10.0 XDG_RUNTIME_DIR="$DR/empty")" "0"
is "an X display beside an absent Wayland one is enough" "$(dr DISPLAY=:7 QA_X11_SOCKET_DIR="$DR/x11" XDG_RUNTIME_DIR="$DR/empty" WAYLAND_DISPLAY=wl-other)" "0"

section "qa_rss_settled / F-HARNESS-66: a pause in the middle of a start is not the end of it"
# A stand-in of this suite's own, never a Qt process: it takes 80 MB, says
# so in a file, holds for 0.9 s (the pause a starting probe makes), takes
# 80 MB more and sleeps under a bound. The predicate is called the moment
# the pause begins, which is where clip-scenario's two-sample settle()
# answered. Killed by the pid this suite recorded.
RS=$TMP/rss; mkdir -p "$RS"
rs_kb() { awk '/^VmRSS:/ { print $2 }' "/proc/$1/status" 2>/dev/null; }
rs_start() {
  python3 -I -c 'import sys, time
a = b"x" * (80 << 20)
open(sys.argv[1], "w").close()
time.sleep(float(sys.argv[2]))
b = b"y" * (80 << 20)
time.sleep(30)' "$1" "$2" &
  RS_PID=$!
  local i
  for ((i = 0; i < 100; i++)); do [[ -e $1 ]] && break; sleep 0.05; done
}
rs_start "$RS/paused" 0.9
qa_rss_settled "$RS_PID"; rs_rc=$?
rs_now=$(rs_kb "$RS_PID")
is "a start that pauses for 0.9 s at half its size is settled only at its whole size" \
   "$rs_rc $(( ${rs_now:-0} > 150000 ? 1 : 0 ))" "0 1"
is "and a floor above that size is never reached: 1, inside its bound" \
   "$(qa_rss_settled "$RS_PID" 2 3 400000; echo $?)" "1"
kill "$RS_PID" 2>/dev/null; wait "$RS_PID" 2>/dev/null
is "a pid that is gone: 1, at once" "$(qa_rss_settled "$RS_PID" 2 34; echo $?)" "1"
# One that never stops: 3 MB more every 100 ms, so no two samples 300 ms
# apart sit within 512 KB, and the wait gives up after its four reads.
python3 -I -c 'import time
k = []
for i in range(60):
    k.append(b"z" * (3 << 20)); time.sleep(0.1)' &
RS_PID=$!
sleep 0.3
is "a size that keeps moving: 1 after its bounded reads" "$(qa_rss_settled "$RS_PID" 2 4; echo $?)" "1"
kill "$RS_PID" 2>/dev/null; wait "$RS_PID" 2>/dev/null

section "qa_offer_listed / F-HARNESS-124: a consumer reads once the offer is served"
# The predicate over a stand-in wl-paste of this suite's own, first on PATH:
# it records the display it was asked on and how many times it was asked,
# answers "No selection" until the ask $OL/after names and then lists what
# $OL/types holds, and hangs when $OL/hang exists. Nothing here connects to
# a display: the stand-in is the only wl-paste these calls can reach.
OL=$SP/ol; mkdir -p "$OL/bin"
cat >"$OL/bin/wl-paste" <<OLP
#!/bin/bash
n=\$(( \$(cat "$OL/calls" 2>/dev/null || echo 0) + 1 )); echo "\$n" >"$OL/calls"
printf '%s\n' "\${WAYLAND_DISPLAY-unset}" >"$OL/display"
[[ \$1 == --list-types ]] || exit 2
[[ -e "$OL/hang" ]] && exec sleep 8
(( n >= \$(cat "$OL/after") )) && { cat "$OL/types"; exit 0; }
echo "No selection" >&2; exit 1
OLP
chmod 0755 "$OL/bin/wl-paste"
# ol <after> <types> <args...>: one call from a clean count, with the
# caller's own WAYLAND_DISPLAY set to a name no case passes; prints
# "<status> <asks> <display asked> <tenths of a second taken>".
ol() {
  local after=$1 types=$2 t0 rc
  shift 2
  echo "$after" >"$OL/after"; printf '%b' "$types" >"$OL/types"; rm -f "$OL/calls" "$OL/display"
  t0=${EPOCHREALTIME/[.,]/}
  PATH="$OL/bin:$PATH" WAYLAND_DISPLAY=wayland-caller qa_offer_listed "$@"; rc=$?
  printf '%s %s %s %s\n' "$rc" "$(cat "$OL/calls" 2>/dev/null || echo 0)" \
    "$(cat "$OL/display" 2>/dev/null || echo none)" $(( (${EPOCHREALTIME/[.,]/} - t0) / 100000 ))
}
sleep 30 & OL_LIVE=$!
r=$(ol 3 'text/plain\n' wayland-77 text/plain 5 "$OL_LIVE")
is "an offer listed from the third ask, its producer alive: 0 at the third, asked on the display named" \
   "${r% *}" "0 3 wayland-77"
kill "$OL_LIVE" 2>/dev/null; wait "$OL_LIVE" 2>/dev/null
read -r ol_st ol_n ol_d ol_t <<<"$(ol 1 'text/plain;charset=utf-8\ntext/plainx\nTEXT\n' wayland-77 text/plain 1)"
is "types that only begin with the one asked for: 1, asked again until the bound, inside it" \
   "$ol_st $(( ol_n > 1 )) $(( ol_t < 30 ))" "1 1 1"
: >"$OL/hang"
read -r ol_st ol_n ol_d ol_t <<<"$(ol 1 'text/plain\n' wayland-77 text/plain 1)"
is "a wl-paste that never answers: the ask is cut at 2 s, and the 1 s bound then ends the wait" \
   "$ol_st $ol_n $(( ol_t >= 19 && ol_t < 40 ))" "1 1 1"
rm -f "$OL/hang"
sleep 0 & OL_GONE=$!; wait "$OL_GONE"
read -r ol_st ol_n ol_d ol_t <<<"$(ol 99 'text/plain\n' wayland-77 text/plain 5 "$OL_GONE")"
is "a producer that is gone: 3 after one ask, not the 5 s bound" "$ol_st $ol_n $(( ol_t < 20 ))" "3 1 1"
is "an empty display, an empty type, a bound or a pid that is no number: 2, nothing asked" \
   "$(ol 1 'text/plain\n' "" text/plain 1 | cut -d' ' -f1-3)|$(ol 1 'text/plain\n' wayland-77 "" 1 | cut -d' ' -f1-3)|$(ol 1 'text/plain\n' wayland-77 text/plain 1x | cut -d' ' -f1-3)|$(ol 1 'text/plain\n' wayland-77 text/plain 1 12x | cut -d' ' -f1-3)" \
   "2 0 none|2 0 none|2 0 none|2 0 none"
# The recheck of 19c6235: a bound of 08 or 09 passed the whole-number test
# and then ended the caller's script in bash's octal arithmetic; and a pid
# of 0 passed too, where `kill -0 0` asks after the caller's process group.
is "a bound written with a leading zero, 09: read as decimal, 0 at the first ask, not an end of the caller" \
   "$(ol 1 'text/plain\n' wayland-77 text/plain 09 | cut -d' ' -f1-3)" "0 1 wayland-77"
is "a producer pid of 0 or written with a leading zero: 2, nothing asked" \
   "$(ol 1 'text/plain\n' wayland-77 text/plain 1 0 | cut -d' ' -f1-3)|$(ol 1 'text/plain\n' wayland-77 text/plain 1 012 | cut -d' ' -f1-3)" \
   "2 0 none|2 0 none"
# The scenario over stand-ins: clip-scenario.sh check-tree with a cage that
# runs its child on a display named wayland-9 (no socket is made), a wtype
# that sleeps, probes that exit at once without drawing, and a wl-copy that
# reads its input and takes the selection 1.5 s later -- the shape of the
# lead's red on 3157c56, where the read-only probe drew nothing and P2's
# consumer asked straight after the producer started. The stand-in wl-paste
# serves the offer only while that producer lives and only once it has
# taken the selection, and answers "No selection" otherwise, as wl-paste
# does. A 1 MiB offer (CLIP_OFFER_MB). The second run's producer exits
# without taking it. Like the real wl-copy, the stand-in copies its input
# into a buffer of its own, `wl-copy-buffer-*/stdin` under TMPDIR, and
# removes it only once it serves, so one stopped before that leaves it
# behind (F-HARNESS-125); and only a run's first producer ever serves, so
# the later ones are always stopped holding their buffers.
# F-HARNESS-159 (2026-12-18): a producer withdraws the selection before it
# names its pid. A later producer of the first run, stopped at once (its
# probe draws nothing), can be stopped before its `rm`, so the first
# producer's `ready` outlives that run; the second run's producer named its
# pid first, and a consumer asking between that and its `rm` was served,
# then read 0 bytes: P2 read `got [0]`, red in 8 of 9 runs on 2026-12-18,
# both gate runs of the dsink133 round and fb7eec35's own tree among them.
# The same race as F-HARNESS-160 (2026-12-19), whose fix below also
# clears the late run's mark before the quit run.
OS=$SP/os; mkdir -p "$OS/bin" "$OS/run" "$OS/tmp"
cat >"$OS/bin/cage" <<'OSC'
#!/bin/bash
[[ $1 == -- ]] && shift
WAYLAND_DISPLAY=wayland-9 "$@"
OSC
printf '#!/bin/bash\nexec sleep 30\n' >"$OS/bin/wtype"
printf '#!/bin/bash\nexit 0\n' >"$OS/bin/qml"
cat >"$OS/bin/wl-copy" <<OSW
#!/bin/bash
rm -f "$OS/ready"
echo \$\$ >"$OS/producer.pid"
n=\$(( \$(cat "$OS/nprod" 2>/dev/null || echo 0) + 1 )); echo "\$n" >"$OS/nprod"
b=\${TMPDIR:-/tmp}/wl-copy-buffer-\$\$; mkdir -p "\$b"
cat >"\$b/stdin"
[[ -e "$OS/quit" ]] && { rm -rf "\$b"; exit 1; }
(( n > 1 )) && exec sleep 60
sleep 1.5
cp "\$b/stdin" "$OS/offer"; rm -rf "\$b"
: >"$OS/ready"
exec sleep 60
OSW
cat >"$OS/bin/wl-paste" <<OSP
#!/bin/bash
if [[ -e "$OS/ready" ]] && kill -0 "\$(cat "$OS/producer.pid" 2>/dev/null)" 2>/dev/null; then
  case \$1 in --list-types|-l) echo text/plain ;; *) cat "$OS/offer" ;; esac
  exit 0
fi
echo "No selection" >&2; exit 1
OSP
chmod 0755 "$OS/bin/"*
os_run() {   # os_run <out> [<qml> [<tmpdir>]]: one check-tree over the stand-ins
  rm -f "$OS/nprod"
  env -u WAYLAND_DISPLAY -u DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE -u OMARCHY_IPTV_HARNESS_DIR \
    CLIP_CAGE_BIN="$OS/bin/cage" CLIP_QML_BIN="${2:-$OS/bin/qml}" CLIP_OFFER_MB=1 PATH="$OS/bin:$PATH" \
    XDG_RUNTIME_DIR="$OS/run" TMPDIR="${3:-$OS/tmp}" OMARCHY_IPTV_HARNESS_DIR="$OS/h" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=$SP/no-bus" \
    timeout -k 5 60 bash "$ROOT/scripts/dev-harness/clip-scenario.sh" check-tree >"$1" 2>&1
  printf '%s\n' "$?" >"$1.rc"
}
os_run "$OS/late.out"
is "clip check-tree, the read-only probe drawing nothing and the offer served 1.5 s late: P2 waits for it and reads all 1 MiB" \
   "$(qa_count '^FAIL P4 .*got \[not measured: no-frame\]' "$OS/late.out") $(qa_count '^   \(P2: the producer.s offer was listed on wayland-9 after a wait of [0-9]+ ms\)$' "$OS/late.out") $(qa_count '^PASS P2 a consumer on the nested display reads the whole offer \(bytes\): 1048576$' "$OS/late.out") $(qa_count '^PASS P6 ' "$OS/late.out")" \
   "1 1 1 1"
# F-HARNESS-160: the late run's producer took the selection and left its
# `ready` mark; with it still there, the next producer's pid was written
# before it cleared the mark, and a consumer asking in that instant was
# listed an offer and then read nothing from a producer that had quit: P2
# read 0 bytes, 3 runs in 3 on 2026-12-19. So the mark goes with the run
# that made it, and the stand-in clears it before it names its pid.
rm -f "$OS/ready" "$OS/offer"
: >"$OS/quit"
os_run "$OS/quit.out"
is "and a producer that exits before it serves: P2 is red and says so, never a count of 0 bytes" \
   "$(qa_count '^FAIL P2 .*got \[not read: the producer exited before its offer was listed\]' "$OS/quit.out") $(qa_count '^FAIL P2 .*got \[0\]' "$OS/quit.out") $(cat "$OS/quit.out.rc")" \
   "1 0 1"
rm -f "$OS/quit"
# The warm start (the recheck of 19c6235): a probe whose FIRST start draws
# only after 8 s, past the 5 s a measured probe is given, and every later
# start at once -- the shape of a cold page cache, where the arm's first qml
# start drew at 6.2 s and the next at about 0.5 s. With the warm start the
# throwaway start pays the 8 s and the read-only probe is measured (P4
# passes: the stand-in never passes settle's 50 MB floor, so its growth is
# measured from where it is, as 0); without it P4 reads `no-frame`, as the
# lead's gate did. A python stand-in that execs, so the scenario's TERM by
# pid reaches the process that sleeps. P3 is red here (the stand-in reads
# nothing) and is not what this asks.
cat >"$OS/bin/qml-cold" <<OSQ
#!/bin/bash
exec python3 -I -c '
import os, sys, time
if not os.path.exists(sys.argv[1]):
    open(sys.argv[1], "w").close()
    time.sleep(8)
sys.stderr.write("qt.scenegraph.time.renderloop: Frame prepared\\n")
sys.stderr.flush()
time.sleep(30)
' "$OS/drawn"
OSQ
chmod 0755 "$OS/bin/qml-cold"
rm -f "$OS/drawn"
mkdir -p "$OS/tmp-cold"
os_run "$OS/cold.out" "$OS/bin/qml-cold" "$OS/tmp-cold"
is "clip check-tree, a probe whose first start draws only after 8 s: the warm start takes it, and the read-only probe is measured" \
   "$(qa_count '^   \(warm start: a throwaway readonly\.qml drew its first frame after [0-9]+ ms; stopped, not measured\)$' "$OS/cold.out") $(qa_count '^   \(readonly\.qml drew its first frame [0-9]+ ms after its start\)$' "$OS/cold.out") $(qa_count '^PASS P4 the read-only probe reads nothing' "$OS/cold.out") $(qa_count 'not measured: no-frame' "$OS/cold.out")" \
   "1 1 1 0"
# F-HARNESS-125: in that run the editable and no-field probes' producers are
# stopped before they serve, each holding a buffer of the whole offer; a
# scenario that gives its producers its own work folder as TMPDIR leaves
# nothing in the caller's, where 6684ef4's left both and d28039d's all
# three (it has no P2 wait, so the read-only turn's producer is stopped
# early too).
is "and the producers stopped before they served leave no buffer in the caller's TMPDIR, nor anything else" \
   "$(find "$OS/tmp-cold" -name 'wl-copy-buffer-*' | wc -l | tr -d ' ') $(ls -A "$OS/tmp-cold" | wc -l | tr -d ' ')" "0 0"

# ================================================= qa_decimal (F-HARNESS-126)

section "qa_decimal / F-HARNESS-126: a leading zero that bash read as octal"

# What run.sh's --entry-ms did, as it was written: the pattern, then bash's
# own arithmetic over the string, then the string itself handed on.
old_entry_ms() { [[ $1 =~ ^[0-9]+$ ]] && (( $1 >= 400 && $1 <= 5000 )) && printf '%s\n' "$1"; }
is "old form: 07000 passed the 400..5000 check as octal 3584 and was handed on as written" \
   "$(old_entry_ms 07000 2>/dev/null)" "07000"
is "qa_decimal reads 07000 as seven thousand, outside 400..5000" \
   "$(qa_decimal 07000 400 5000; echo "rc=$?")" "rc=1"
is "and 0500 as five hundred, inside it, printed without the zero" \
   "$(qa_decimal 0500 400 5000; echo "rc=$?")" $'500\nrc=0'
is "and 0800, which ended bash's own arithmetic, as eight hundred, with nothing on stderr" \
   "$(qa_decimal 0800 400 5000 2>&1; echo "rc=$?")" $'800\nrc=0'
is "both ends of the range are inside it, the numbers beside them outside" \
   "$(for v in 399 400 5000 5001; do qa_decimal "$v" 400 5000 >/dev/null; printf '%s ' "$?"; done)" "1 0 0 1 "
is "a value that is not all digits is refused: empty, signed, a word, a fraction, a space" \
   "$(for v in '' -5 +5 abc 5.0 ' 5' 0x10; do qa_decimal "$v" 0 100 >/dev/null 2>&1; printf '%s ' "$?"; done)" "1 1 1 1 1 1 1 "
is "zeros alone are zero" "$(qa_decimal 000 0 10; echo "rc=$?")" $'0\nrc=0'
is "a number too long for the arithmetic is outside every range, and says nothing" \
   "$(qa_decimal 18446744073709552016 400 5000 2>&1; echo "rc=$?")" "rc=1"
is "long only by its zeros, it is still its number" \
   "$(qa_decimal 00000000000000000000500 400 5000; echo "rc=$?")" $'500\nrc=0'
is "a bound with a leading zero, or none, is the caller's mistake: 2" \
   "$(qa_decimal 5 08 10 >/dev/null 2>&1; printf '%s ' "$?"; qa_decimal 5 0 >/dev/null 2>&1; printf '%s ' "$?"; qa_decimal 5 1 x >/dev/null 2>&1; printf '%s ' "$?")" "2 2 2 "

# run.sh itself, DRIVEN. Every line ends in an option run.sh refuses, so the
# parse dies on this tree and on the old one alike and no harness starts;
# which option it names is the answer.
rs_parse() { OMARCHY_IPTV_HARNESS_DIR="$TMP/rs-parse" "$ROOT/scripts/dev-harness/run.sh" "$@" --order bogus 2>&1 >/dev/null | head -n 1; }
is "run.sh refuses --entry-ms 07000 as out of range" \
   "$(rs_parse --entry-ms 07000)" "[run.sh] --entry-ms is 400..5000 (manifest range), got 07000"
is "run.sh takes --entry-ms 0500 and reads on" \
   "$(rs_parse --entry-ms 0500)" "[run.sh] --order takes playlist or number, not 'bogus'"
is "run.sh takes --timeout 08 as eight seconds and reads on" \
   "$(rs_parse --timeout 08)" "[run.sh] --order takes playlist or number, not 'bogus'"
is "run.sh refuses a --timeout that is not a number, which read as no limit" \
   "$(rs_parse --timeout soon)" "[run.sh] --timeout takes whole seconds, 0..86400 (0 = no limit), not 'soon'"
is "and what run.sh compares and hands the harness shell is what qa_decimal printed" \
   "$(qa_count '^ +ENTRY_MS=\$\(qa_decimal "\$\{2-\}" 400 5000\) \|\| die ' "$ROOT/scripts/dev-harness/run.sh") $(qa_count '^ +--timeout\) TIMEOUT=\$\(qa_decimal "\$\{2-\}" 0 86400\) \|\| die ' "$ROOT/scripts/dev-harness/run.sh") $(qa_count '^ +export OMARCHY_IPTV_ENTRY_MS="\$ENTRY_MS"$' "$ROOT/scripts/dev-harness/run.sh")" "1 1 1"

# ============================== the reload rig's failed start (F-HARNESS-132)
section "codebehind-reload/run.sh / F-HARNESS-132: a start that brings up no shell ends its own gdb"
# start_qs returned 1 with GDB_PID set and QS empty, and every caller
# returned at once (`start_qs || return 1`, `restart 60 || return 1`), so the
# gdb and whatever it had started ran on until timeout's 900 s. The rig's own
# start_qs and end_gdb run here, taken out whole, under the real gdb, over a
# stand-in for quickshell that writes no pid file the rig reads: perl under
# quickshell's name (the rig's PATH puts $WORK/bin first), running a "shell"
# file whose BEGIN block records its own pid and sleeps. Needs gdb and perl.
# The rig's note is where it says the gdb ended, so the stand-in note reads
# that pid as it is called: a rig that says so without waiting is `early`.
# The start waits 10 s here, so one that ends its gdb only by the 15 s
# fallback is `slow`.
# rq: "<start_qs's status>|<held if GDB_PID is still set>|<gdb>|<what gdb
# started>|<prompt or slow>|<abandon notes>|<gdb as the note was written>".
rq() {
  local run="$ROOT/scripts/dev-harness/spikes/codebehind-reload/run.sh" w rc t took inf kept gdb child
  command -v gdb >/dev/null && [[ -x /usr/bin/perl ]] || { echo "no gdb or no perl"; return; }
  w=$(mktemp -d "$TMP/rq.XXXXXX")
  qa_extract "$run" '^end_gdb\(\) \{$' '^\}$' >"$w/end.sh" || : >"$w/end.sh"
  qa_extract "$run" '^start_qs\(\) \{$' '^\}$' >"$w/start.sh" || { echo "start_qs not taken out"; return; }
  (
    WORK=$w H=$w/h ROOTDIR=$w/root NESTED=wayland-none ARM=rq
    mkdir -p "$H/home" "$WORK/bin" "$WORK/trim" "$ROOTDIR"
    ln -s /usr/bin/perl "$WORK/bin/quickshell"
    printf 'BEGIN { open(F, ">", "$ENV{RIG_TRIM_DIR}/inferior.pid"); print F $$; close(F); sleep 120 }\n' >"$ROOTDIR/shell"
    note() {
      printf '%s\n' "$*" >>"$w/notes"
      [[ $* == "shell start abandoned, gdb "* ]] || return 0
      set -- ${*//[!0-9]/ }
      if qa_pid_live "$1"; then echo early >"$w/at-note"; else echo over >"$w/at-note"; fi
    }
    GDB_PID="" QS=""
    . "$w/end.sh"; . "$w/start.sh"
    t=$SECONDS
    RIG_START_TENTHS=100 start_qs 2>"$w/err"; rc=$?
    took=$((SECONDS - t))
    inf=$(cat "$WORK/trim/inferior.pid" 2>/dev/null); kept=$GDB_PID
    gdb="gdb ended"; [[ -n $kept ]] && qa_pid_live "$kept" && gdb="gdb left"
    child=unread
    [[ -n $inf ]] && { if kill -0 "$inf" 2>/dev/null; then child="child left"; else child="child gone"; fi; }
    printf '%s|%s|%s|%s|%s|%s|%s\n' "$rc" "${kept:+held}" "$gdb" "$child" "$( ((took < 20)) && echo prompt || echo slow)" \
      "$(qa_count '^shell start abandoned, gdb [0-9]+ ended$' "$w/notes")" "$(cat "$w/at-note" 2>/dev/null)"
    # A tree without the fix leaves them: end what this subshell started,
    # by the pid it holds (timeout's, its own unreaped child).
    if [[ -n $kept ]]; then
      kill -TERM "$kept" 2>/dev/null
      timeout 15 tail --pid="$kept" -f /dev/null 2>/dev/null
      wait "$kept" 2>/dev/null
    fi
  ) 2>/dev/null
}
ck "start_qs and end_gdb are taken out of the rig's run.sh whole" \
   'qa_extract "$ROOT/scripts/dev-harness/spikes/codebehind-reload/run.sh" "^end_gdb\(\) \{\$" "^\}\$" >/dev/null && qa_extract "$ROOT/scripts/dev-harness/spikes/codebehind-reload/run.sh" "^start_qs\(\) \{\$" "^\}\$" >/dev/null'
is "a start whose shell writes no pid fails, ends its gdb and what gdb started, at once, and says so" \
   "$(rq)" "1||gdb ended|child gone|prompt|1|over"

# ============================ restart-shell and the stored entry (F-HARNESS-51)
#
# A real host keeps shell.json across a shell restart, so the new shell reads
# the entry the plugin's last write left there: no playlistUrl, no epgUrl,
# and the sourceKey mirror. run.sh's fake host is in memory, and until this
# restart-shell seeded the recorded --playlist again, the entry of a user who
# set playlistUrl while the shell was down, so every restart posted "Bar
# setting ignored". restart-shell now asks the outgoing shell what its host
# stores (`ipc hostEntry`) BEFORE it stops it, and seeds the new shell from
# that. Driven here through run.sh's own restart-shell over a stub `qs` (the
# hostEntry reply) and a stub `quickshell` that writes down the seed
# variables it was started with, a URL only as "set". The pid file holds a
# word that is no pid, so the stop signals nothing and still removes the
# file, which is how the stub qs tells an ask before the stop from one
# after. On 3eae25c's run.sh the first case reads "set set [] 0 number
# asks= ": the URL seeded again and nobody asked.
section "run.sh restart-shell seeds the entry the host stores (F-HARNESS-51)"
RS=$TMP/rs
RS_ALT=""
(( ${#RS} <= 59 )) || { RS_ALT=$(mktemp -d /tmp/qa-rs-XXXXXX); RS=$RS_ALT; }
mkdir -p "$RS/bin"
cat >"$RS/bin/quickshell" <<RS_SHELL
#!/bin/bash
printf '%s %s [%s] %s %s kept=%s\n' "\${OMARCHY_IPTV_PLAYLIST:+set}" "\${OMARCHY_IPTV_EPG:+set}" "\${OMARCHY_IPTV_SOURCE_KEY-UNSET}" "\${OMARCHY_IPTV_SOURCE_KEY_SET-UNSET}" "\${OMARCHY_IPTV_ORDER-UNSET}" "\${OMARCHY_IPTV_HARNESS_STORED_ENTRY-UNSET}" >"$RS/seen.tmp"
# F-HARNESS-137: and the key names the fake host would STORE for this seed,
# from shell.qml's own builder (HarnessLib.seedBarEntry) over this very
# environment. Names only.
node -e 'const H = require(process.argv[1])
process.stdout.write(JSON.stringify(H.entryKeyNames(H.seedBarEntry(function (n) { return process.env[n] }, "io.github.rmcdavid.iptv"))))' "$ROOT/scripts/dev-harness/harness-lib.js" >"$RS/keys.tmp" 2>/dev/null
mv "$RS/keys.tmp" "$RS/keys"
mv "$RS/seen.tmp" "$RS/seen"
RS_SHELL
cat >"$RS/bin/qs" <<RS_QS
#!/bin/bash
printf '%s\n' "\$*" >>"$RS/qs.argv"
if [[ -e $RS/h/qs.pid ]]; then echo before >>"$RS/qs.when"; else echo after >>"$RS/qs.when"; fi
cat "$RS/reply"
exit "\$(cat "$RS/rc")"
RS_QS
chmod +x "$RS/bin/quickshell" "$RS/bin/qs"
rs_reply() {   # rs_reply <storedKeys as JSON> <stored> <section>
  printf '{"stored":"%s","published":"","storedKeys":%s,"publishedKeys":[],"storedShowLogos":null,"section":"%s","hostSections":["left","center","right"],"host":"lag"}\n' "$2" "$1" "$3" >"$RS/reply"
}
# rs_restart [recorded key] [recorded set] -> "<playlist> <epg> [<key>] <set> <order> asks=<n> <when>"
# as the restarted shell was seeded; "NOSHELL" when run.sh started none.
rs_restart() {
  local i
  rm -rf "$RS/h" "$RS/seen" "$RS/keys" "$RS/qs.argv" "$RS/qs.when"
  mkdir -p "$RS/h"
  echo gone >"$RS/h/qs.pid"
  { qa_env_line OMARCHY_IPTV_PLUGIN_ROOT "$ROOT"
    qa_env_line OMARCHY_IPTV_ROOT "$ROOT"
    qa_env_line OMARCHY_IPTV_PLAYLIST "http://user:secret@rs.test/list.m3u"
    qa_env_line OMARCHY_IPTV_EPG "http://rs.test/guide.xml"
    qa_env_line OMARCHY_IPTV_SOURCE_KEY "${1-}"
    qa_env_line OMARCHY_IPTV_SOURCE_KEY_SET "${2-0}"
    qa_env_line OMARCHY_IPTV_ORDER number
  } >"$RS/h/last-start.env"
  PATH="$RS/bin:$PATH" OMARCHY_IPTV_HARNESS_DIR=$RS/h \
    env -u DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE -u OMARCHY_IPTV_HARNESS_INSTANCE \
    timeout 60 bash "$ROOT/scripts/dev-harness/run.sh" restart-shell >"$RS/out" 2>&1 || { echo "NOSHELL"; return 0; }
  for ((i = 0; i < 100; i++)); do [[ -e $RS/seen ]] && break; sleep 0.1; done
  [[ -e $RS/seen ]] || { echo "NOSHELL"; return 0; }
  printf '%s asks=%s %s\n' "$(cat "$RS/seen")" "$(grep -c -x -- "ipc -p $RS/h/root call harness hostEntry" "$RS/qs.argv" 2>/dev/null)" "$(tr '\n' ' ' <"$RS/qs.when" 2>/dev/null | sed 's/ $//')"
}
echo 0 >"$RS/rc"
rs_reply '["mpvArgs","sourceKey"]' abcd1234 right
is "a stored entry with the key mirror and no retired URL: the new shell is seeded with the key and no URL, asked once, before the stop" \
   "$(rs_restart)" "  [abcd1234] 1 number kept=1 asks=1 before"
ck "and run.sh says so, naming no URL" 'grep -q "the host stores no playlistUrl or epgUrl" "$RS/out" && ! grep -q "rs.test\|secret" "$RS/out"'
rs_reply '["mpvArgs","sourceKey"]' "" right
is "a stored key mirror that is empty is seeded as set and empty" "$(rs_restart abcd1234 1)" "  [] 1 number kept=1 asks=1 before"
rs_reply '["mpvArgs"]' "" right
is "no retired URL and no key mirror stored: no URL, and the recorded key seed stays as it was" "$(rs_restart)" "  [] 0 number kept=1 asks=1 before"
rs_reply '["playlistUrl","sourceKey"]' abcd1234 right
is "a host that still stores playlistUrl (a strip that never landed) is restarted as recorded" "$(rs_restart)" "set set [] 0 number kept=UNSET asks=1 before"
rs_reply '["epgUrl","sourceKey"]' abcd1234 right
is "and so is one that still stores epgUrl alone" "$(rs_restart)" "set set [] 0 number kept=UNSET asks=1 before"
rs_reply '["sourceKey"]' abcd1234 ""
is "an entry the host's walk does not find tells nothing: restarted as recorded" "$(rs_restart)" "set set [] 0 number kept=UNSET asks=1 before"
rs_reply '["sourceKey"]' "../../etc" right
is "a stored key that is no source key is not seeded: restarted as recorded" "$(rs_restart)" "set set [] 0 number kept=UNSET asks=1 before"
echo 'QSDIAG: no instance' >"$RS/reply"
is "a reply that is not JSON: restarted as recorded" "$(rs_restart)" "set set [] 0 number kept=UNSET asks=1 before"
rs_reply '["mpvArgs","sourceKey"]' abcd1234 right
echo 1 >"$RS/rc"
is "a shell that does not answer (qs exits 1) is restarted as recorded, whatever it printed" "$(rs_restart)" "set set [] 0 number kept=UNSET asks=1 before"
# F-HARNESS-137. The entry a host kept carries NEITHER retired key: the
# plugin's write removes them. Until this the restarted shell was seeded
# with both, empty, so it stored `playlistUrl` by name, the next restart read
# that as a strip that never landed and seeded the recorded URL again, and
# every other restart posted the card (20 of 40 in lane-ply28m's arms). Each
# reply below is what the shell the restart before it started would STORE:
# the stub quickshell asks shell.qml's own builder over its own environment.
echo 0 >"$RS/rc"
rs_reply '["mpvArgs","sourceKey"]' abcd1234 right
rs_chain=$(rs_restart)
rs_keys1=$(cat "$RS/keys" 2>/dev/null)
is "the shell a strip restart starts stores neither retired key, and the key mirror" \
   "$(node -e 'const k = JSON.parse(process.argv[1]); process.stdout.write([k.indexOf("playlistUrl"), k.indexOf("epgUrl"), k.indexOf("sourceKey") >= 0, k.indexOf("mpvArgs") >= 0, k.length].join(" "))' "$rs_keys1" 2>&1)" "-1 -1 true true 12"
for rs_i in 2 3 4; do
  rs_reply "$(cat "$RS/keys" 2>/dev/null || echo '"unreadable"')" abcd1234 right
  rs_chain+=" / $(rs_restart)"
done
is "so the restart after it strips again, and the two after that: no restart seeds the recorded URL" \
   "$rs_chain" "  [abcd1234] 1 number kept=1 asks=1 before /   [abcd1234] 1 number kept=1 asks=1 before /   [abcd1234] 1 number kept=1 asks=1 before /   [abcd1234] 1 number kept=1 asks=1 before"
rs_reply '["playlistUrl","sourceKey"]' abcd1234 right
is "a restart as recorded presents both keys even when the terminal that runs it exports the lever" \
   "$(OMARCHY_IPTV_HARNESS_STORED_ENTRY=1 rs_restart) $(node -e 'const k = JSON.parse(process.argv[1]); process.stdout.write([k.indexOf("playlistUrl") >= 0, k.indexOf("epgUrl") >= 0, k.length].join(" "))' "$(cat "$RS/keys" 2>/dev/null)" 2>&1)" "set set [] 0 number kept=UNSET asks=1 before true true 13"
[[ -z $RS_ALT ]] || rm -rf "$RS_ALT"

# ================== qa_p13_class and qa_player_verbs (D-PLY-28)

section "qa_p13_class / D-PLY-28: what a P13 trial saw, on a player and not on \`playing\`"

# The classes lane-ply28m measured: OK observed within 15 s and kept 2 s,
# SLOW observed later inside the poll (QA_P13_SLOW_MS), DROPPED let go,
# OTHER the rest.
# P13 read `playing` before, which the start owed behind the start-up probe
# made true at once, and then the record on disk, which the play writes
# within about 2 s and nothing had cleared yet, so the loss it was written
# for read as nothing at all (lane-ply28fix2, on the measure recheck).
is "qa_p13_class: observed at 1.8 s and kept is OK" "$(qa_p13_class 1 1800 - 1)" "OK"
is "qa_p13_class: observed at exactly the bound is OK" "$(qa_p13_class 1 15000 - 1)" "OK"
is "qa_p13_class: observed a millisecond past it is SLOW" "$(qa_p13_class 1 15001 - 1)" "SLOW"
is "qa_p13_class: observed at 17.5 s (a held lock's retries) is SLOW" "$(qa_p13_class 1 17500 - 1)" "SLOW"
is "qa_p13_class: never observed and let go at 4.2 s (LOADED t12) is DROPPED" "$(qa_p13_class 1 - 4169 0)" "DROPPED"
is "qa_p13_class: observed, then let go inside the 2 s it must be kept, is DROPPED" "$(qa_p13_class 1 1200 2100 0)" "DROPPED"
is "qa_p13_class: a let-go reading earlier than an observed and kept play does not drop it" "$(qa_p13_class 1 1900 300 1)" "OK"
is "qa_p13_class: a play the new shell never accepted is OTHER" "$(qa_p13_class 0 - - 0)" "OTHER"
# And as P13 hands it over (the code recheck of 1411188, its c7): a play
# not accepted takes one reading, which names nothing, so it comes with a
# let-go time, and is still OTHER, not a play the service dropped.
is "qa_p13_class: a play the new shell never accepted, its one reading naming nothing, is OTHER and not DROPPED" "$(qa_p13_class 0 - 0 0)" "OTHER"
is "qa_p13_class: never observed and never let go is OTHER" "$(qa_p13_class 1 - - 0)" "OTHER"
is "qa_p13_class: observed, not kept and never let go (another channel named) is OTHER" "$(qa_p13_class 1 1200 - 0)" "OTHER"
is "qa_p13_class: a reading that is not a number is no observation" "$(qa_p13_class 1 NOSTATE - 1)" "OTHER"
# J1040: the poll's limit outlasts a start's watchdog (the shared bounds
# fixture's, so a watchdog that grows turns this red) and the 2 s a play
# observed at that edge must be kept; P13 is caged and was not run at it.
P13_START_WATCHDOG=$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["watchdogMs"]["start"])' \
  "$ROOT/tests/fixtures/player-bounds.json")
is "QA_P13_SLOW_MS outlasts the start's watchdog ($P13_START_WATCHDOG ms) and the 2 s the play is then kept (J1040)" \
  "$(( QA_P13_SLOW_MS > P13_START_WATCHDOG + 2000 ))" "1"

section "qa_player_verbs / D-PLY-28: the old shell's start and stop, counted before P13 restarts"

# Stand-ins with a helper's argv shape -- `<interpreter> <helper> player
# <verb> ...` -- as python3 runs a sleep under them, so /proc holds exactly
# the items a helper's run does; each by the pid recorded at its start.
PV=$TMP/pv
mkdir -p "$PV/bin" "$PV/other/bin"
printf '#!/usr/bin/python3\n' >"$PV/bin/omarchy-iptv"
printf '#!/usr/bin/python3\n' >"$PV/other/bin/omarchy-iptv"
ln -s "$PV/bin/omarchy-iptv" "$PV/link-omarchy-iptv"
PV_PIDS=()
pv_start() {   # pv_start <helper item> <verb...>
  local helper=$1 i; shift
  python3 -I -c 'import time; time.sleep(30)' "$helper" "$@" &
  PV_PIDS+=("$!")
  for ((i = 0; i < 50; i++)); do
    grep -qaF -- "$helper" "/proc/$!/cmdline" 2>/dev/null && return 0
    sleep 0.05
  done
  return 1
}
is "qa_player_verbs: nothing running is 0" "$(qa_player_verbs "$PV/bin/omarchy-iptv")" "0"
pv_start "$PV/bin/omarchy-iptv" player stop --socket "$PV/mpv.sock" --seq 6
is "qa_player_verbs: a running \`player stop\` is 1" "$(qa_player_verbs "$PV/bin/omarchy-iptv")" "1"
pv_start "$PV/bin/omarchy-iptv" player probe --socket "$PV/mpv.sock"
pv_start "$PV/bin/omarchy-iptv" player relay
pv_start "$PV/bin/omarchy-iptv" play --socket "$PV/mpv.sock"
is "qa_player_verbs: a probe, the relay and a zap are not counted" "$(qa_player_verbs "$PV/bin/omarchy-iptv")" "1"
pv_start "$PV/link-omarchy-iptv" player start
pv_start "$PV/bin/omarchy-iptv" player restart --from term
is "qa_player_verbs: a start through a link to the helper and a restart are counted" "$(qa_player_verbs "$PV/bin/omarchy-iptv")" "3"
pv_start "$PV/other/bin/omarchy-iptv" player stop --seq 9
is "qa_player_verbs: another tree's helper is not this one" "$(qa_player_verbs "$PV/bin/omarchy-iptv")" "3"
is "qa_player_verbs: and is counted as its own" "$(qa_player_verbs "$PV/other/bin/omarchy-iptv")" "1"
# [2026-12-05, F-HARNESS-150's rule-15 search (lane-h150): the needle was the
# stand-ins' code, `import time; time.sleep(30)`, which names nothing of this
# run; every stand-in carries an item under $PV, this run's folder.]
for pid in "${PV_PIDS[@]}"; do qa_signal_named TERM "$PV/" "$pid"; done
for pid in "${PV_PIDS[@]}"; do timeout 10 tail --pid="$pid" -f /dev/null; wait "$pid" 2>/dev/null; done
is "qa_player_verbs: and 0 once they have ended" "$(qa_player_verbs "$PV/bin/omarchy-iptv")" "0"
is "qa_player_verbs: no helper named answers 0, not every process" "$(qa_player_verbs "")" "0"


# ============== player-scenario's samplers and the stop file (F-HARNESS-138)
#
# L7, L8 and L10 wait for P0 to leave (l_wait_gone) and then tell the sampler
# to stop. The sampler looked for its stop file BEFORE each sample, so when
# P0 left inside its 50 ms sleep the file held no sample without P0 and
# p0rel answered "first missed NONE" (seen once in a caged run, L7). Driven
# here over the scenario's own program (L_PY, taken out of the script whole)
# and stand-in processes this shell starts and signals by the pid bash
# handed it: the sampler is held with SIGSTOP while its P0 is killed and
# reaped and the stop file made, so every trial is the window itself. The
# program that looked first answered NONE in 9 of 12 trials that way.
section "player-scenario's samplers take one sample after the stop file (F-HARNESS-138)"
SM=$TMP/sm
mkdir -p "$SM"
SM_PY=$(python3 -I -c 'import sys
s = open(sys.argv[1]).read()
head = "L_PY=$(cat <<" + chr(39) + "PY" + chr(39) + "\n"
a = s.index(head) + len(head)
sys.stdout.write(s[a:s.index("\nPY\n", a) + 1])' "$ROOT/scripts/dev-harness/player-scenario.sh" 2>/dev/null)
sm_py() { python3 -I -B -c "$SM_PY" "$@"; }
# sm_trial <n> -> "<first missed: seen|NONE> <the file's last line>"
sm_trial() {
  local sock=$SM/s$1 f=$SM/f$1 p0 sp i t0 w
  rm -f -- "$f" "$f.stop"
  python3 -I -c 'import time; time.sleep(60)' "--input-ipc-server=$sock" 2>/dev/null &
  p0=$!
  sm_py sample "$sock" "$f" 30 >/dev/null 2>&1 &
  sp=$!
  for ((i = 0; i < 200; i++)); do [[ $(grep -c -- "$p0" "$f" 2>/dev/null) -ge 2 ]] && break; sleep 0.05; done
  t0=$(sm_py now)
  kill -STOP "$sp" 2>/dev/null
  kill -KILL "$p0" 2>/dev/null; wait "$p0" 2>/dev/null
  : >"$f.stop"
  kill -CONT "$sp" 2>/dev/null
  timeout 15 tail --pid="$sp" -f /dev/null 2>/dev/null || kill -KILL "$sp" 2>/dev/null
  wait "$sp" 2>/dev/null
  w=$(sm_py p0rel "$f" "$p0" "$t0")
  if [[ ${w#* } == NONE || -z $w ]]; then printf 'NONE'; else printf 'seen'; fi
  printf ' %s\n' "$(tail -n 1 "$f" 2>/dev/null)"
}
is "a P0 that left while the sampler slept is in the samples, the stop coming before the next one: five trials" \
   "$(for sm_i in 1 2 3 4 5; do sm_trial "$sm_i"; done | tr '\n' ',')" "seen END,seen END,seen END,seen END,seen END,"
# The m8 sampler, the same loop: its "shell" leaves under the same hold.
sm_m8() {
  local f=$SM/m8 sh sp i
  rm -f -- "$f" "$f.stop"
  python3 -I -c 'import time; time.sleep(60)' 2>/dev/null &
  sh=$!
  sm_py m8 "$SM/m8.sock" "$sh" "$f" 30 >/dev/null 2>&1 &
  sp=$!
  for ((i = 0; i < 200; i++)); do [[ $(grep -c ' 1 - -$' "$f" 2>/dev/null) -ge 2 ]] && break; sleep 0.05; done
  kill -STOP "$sp" 2>/dev/null
  kill -KILL "$sh" 2>/dev/null; wait "$sh" 2>/dev/null
  : >"$f.stop"
  kill -CONT "$sp" 2>/dev/null
  timeout 15 tail --pid="$sp" -f /dev/null 2>/dev/null || kill -KILL "$sp" 2>/dev/null
  wait "$sp" 2>/dev/null
  tail -n 1 "$f" 2>/dev/null | cut -d' ' -f2-
}
is "and the m8 sampler's last sample is taken after its stop: the shell that left reads down, three trials" \
   "$(for sm_i in 1 2 3; do sm_m8; done | tr '\n' ',')" "0 - -,0 - -,0 - -,"

# ============== player-scenario's P15 instruments (D-PLY-80's D5, lane-d5cage)
#
# P15's classes are decided by the instruments below, so each is driven both
# ways here over its own text (rule 12): harness-lib.js's probeAnswerLine
# (the console line shell.qml writes for each probe answer the service
# reads) from node; and the scenario's own program (L_PY, taken out whole by
# the section above) -- lockpid over a lock flock(1) holds, `cross` over
# stand-ins with a helper's argv shape, and crossverdict and crosskept over
# sample and poll files written here. Then P15's own floor and its option
# refusals. New code, so each check is shown red on a one-decision mutant
# (docs/QA-RESULTS.md, "D-PLY-80's D5").
section "player-scenario's P15 instruments (D-PLY-80's D5)"
pal() { node -e '
const H = require(process.argv[1])
const verb = process.argv[2]
const cmd = verb === "probe" ? ["python3", "-I", "/t/bin/omarchy-iptv", "player", "probe", "--socket", "/s"]
          : ["python3", "-I", "/t/bin/omarchy-iptv", "player", verb, "--socket", "/s", "--seq", "3"]
process.stdout.write(JSON.stringify(H.probeAnswerLine(cmd, process.argv[3])))' "$ROOT/scripts/dev-harness/harness-lib.js" "$@" 2>/dev/null; }
is "probeAnswerLine: a probe answer's census as verbs and numbers, in its order" \
   "$(pal probe '{"ok":true,"running":true,"seq":5,"launch":"current","pending":[{"verb":"stop","seq":6},{"verb":"start","seq":7}]}')" \
   '"running:true record:5 launch:current pending:stop@6,start@7"'
is "probeAnswerLine: an entry whose verb or seq it does not list prints as ?, and no string of the reply reaches the line" \
   "$(pal probe '{"ok":true,"running":false,"seq":"5","launch":"http://u:pw@h.test","path":"http://u:pw@h.test/x","pending":[{"verb":"stop; rm","seq":6},{"verb":"stop","seq":"6"},{"verb":"stop","seq":6.5},{"verb":"orphan-check","seq":1},null]}')" \
   '"running:false record:- launch:- pending:?,?,?,?,?"'
is "probeAnswerLine: no field reads absent, [] none, garbage unreadable, an error reply error" \
   "$(pal probe '{"ok":true,"running":true,"seq":4}') $(pal probe '{"ok":true,"running":true,"seq":4,"pending":[]}') $(pal probe 'not json') $(pal probe '{"ok":false,"error":{"code":"busy"}}')" \
   '"running:true record:4 launch:- pending:absent" "running:true record:4 launch:- pending:none" "unreadable" "error"'
is "probeAnswerLine: a run that is not a probe prints nothing" \
   "$(pal stop '{"ok":true}') $(pal start '{"ok":true,"pending":[]}')" '"" ""'
P15T=$TMP/p15
mkdir -p "$P15T"
: >"$P15T/lock"
p15_free=$(sm_py lockpid "$P15T/lock")
flock -x "$P15T/lock" sleep 3 >/dev/null 2>&1 &
p15_holder=$!
for ((p15_i = 0; p15_i < 60; p15_i++)); do [[ $(sm_py lockpid "$P15T/lock") == "$p15_holder" ]] && break; sleep 0.05; done
p15_held=$(sm_py lockpid "$P15T/lock")
timeout 10 tail --pid="$p15_holder" -f /dev/null
wait "$p15_holder" 2>/dev/null
is "lockpid: nothing on a free lock, the holder's pid while flock(1) holds it, nothing once it lets go" \
   "[$p15_free] [$( [[ $p15_held == "$p15_holder" ]] && echo holder || echo "$p15_held")] [$(sm_py lockpid "$P15T/lock")]" "[] [holder] []"
p15_sock=$P15T/mpv.sock
p15_pids=()
python3 -I -c 'import time; time.sleep(20)' /t/bin/omarchy-iptv player stop --socket "$p15_sock" --seq 7 & p15_pids+=($!)
python3 -I -c 'import time; time.sleep(20)' /t/bin/omarchy-iptv player start --socket "$p15_sock" --seq 8 --id t:live1 & p15_pids+=($!)
python3 -I -c 'import time; time.sleep(20)' /t/bin/omarchy-iptv player probe --socket "$p15_sock" & p15_pids+=($!)
python3 -I -c 'import time; time.sleep(20)' /t/bin/omarchy-iptv player stop --socket "$P15T/other.sock" --seq 9 & p15_pids+=($!)
python3 -I -c 'import time; time.sleep(20)' /t/bin/omarchy-iptv player status --socket "$p15_sock" & p15_pids+=($!)
python3 -I -c 'import time; time.sleep(20)' "--input-ipc-server=$p15_sock" & p15_pids+=($!)
p15_up() {   # every stand-in has exec'd its python: the argv the sampler reads
  local p
  for p in "${p15_pids[@]:0:5}"; do [[ $(tr '\0' ' ' </proc/"$p"/cmdline 2>/dev/null) == *omarchy-iptv* ]] || return 1; done
  [[ $(sm_py tokens "$p15_sock") == "${p15_pids[5]}" ]]
}
for ((p15_i = 0; p15_i < 100; p15_i++)); do p15_up && break; sleep 0.05; done
sm_py cross "$p15_sock" "$P15T/lock" "$P15T/samples" 0.3 >/dev/null 2>&1
p15_want="players:${p15_pids[5]} lock:- verbs:$(printf '%s\n' "${p15_pids[0]} stop@7:${p15_pids[0]}" "${p15_pids[1]} start@8:${p15_pids[1]}" "${p15_pids[2]} probe@-:${p15_pids[2]}" | sort -n | cut -d' ' -f2 | paste -sd,)"
# Each stand-in signalled through its pidfd and only while its command line
# still names the sleep it was started with (as PV_PIDS's above): bash reaps
# a child that died early, and its pid may be someone else's by now.
# [2026-12-05, F-HARNESS-150's rule-15 search (lane-h150): "the sleep it was
# started with", `import time; time.sleep(20)`, names nothing of this run.
# The first five carry their socket under $P15T, this run's folder, and the
# sixth `--input-ipc-server=$p15_sock`; each is asked by that.]
for p15_p in "${p15_pids[@]:0:5}"; do qa_signal_named TERM "$P15T/" "$p15_p"; done
qa_signal_named TERM "--input-ipc-server=$p15_sock" "${p15_pids[5]}"
for p15_p in "${p15_pids[@]}"; do timeout 10 tail --pid="$p15_p" -f /dev/null; wait "$p15_p" 2>/dev/null; done
is "cross: a sample names the socket's player, the lock's holder and the lock verbs and probes on that socket by pid, and nothing on another socket or of another verb" \
   "$(head -n 1 "$P15T/samples" | cut -d' ' -f2-) $(tail -n 1 "$P15T/samples")" "$p15_want DEADLINE"
printf '%s\n' "999.850 players:100 lock:60 verbs:start@6:60" "999.900 players:100 lock:50 verbs:-" "1000.100 players:100 lock:50 verbs:stop@7:200" \
  "1001.500 players:100 lock:50 verbs:stop@7:200,probe@-:300" "1004.000 players:100 lock:200 verbs:stop@7:200,start@8:400" \
  "1004.600 players:- lock:- verbs:start@8:400" "1004.700 players:- lock:400 verbs:start@8:400" "1005.200 players:500 lock:- verbs:-" END >"$P15T/v1"
sed 's/^1004.000 players:100 lock:200 /1004.000 players:100 lock:400 /' "$P15T/v1" >"$P15T/v2"
sed 's/^1005.200 players:500 /1005.200 players:500,501 /' "$P15T/v1" >"$P15T/v3"
is "crossverdict: A's stop, when it went, which verb took the lock after the hold, P0's end, the others, the most at once, and the window both ways" \
   "$(sm_py crossverdict "$P15T/v1" 1000.000 100 1001501 50) | $(sm_py crossverdict "$P15T/v2" 1000.000 100 1001501 50 | cut -d' ' -f4) $(sm_py crossverdict "$P15T/v3" 1000.000 100 1001501 50 | cut -d' ' -f6,7) $(sm_py crossverdict "$P15T/v1" 1000.000 100 1004700 50 | cut -d' ' -f8) $(sm_py crossverdict "$P15T/v1" 1000.000 100 NONE 50 | cut -d' ' -f8)" \
   "stop:stop@7 stopseen:0.10-4.00 stopgone:4.60 lock:stop p0gone:4.60 others:1 max:1 win:yes | lock:start others:2 max:2 win:no win:NOPROBE"
printf '%s\n' "100 NOSTATE" "1000 True t:live1 True" "1600 True t:live1 True" "2200 True t:live1 True" "2800 True t:live1 True" \
  "3400 True t:live1 True" "4700 True t:live1 True" "5200 False t:live1 True" "5700 True t:live1 True" >"$P15T/k1"
printf '%s\n' "4700 True t:live1 True" "5300 True t:live1 True" "5900 True t:live1 True" "6800 True t:live1 True" >"$P15T/k2"
is "crosskept: two seconds of attached, named, playing readings at or after A's stop's end, unbroken" \
   "$(sm_py crosskept "$P15T/k1" 4.6) $(sm_py crosskept "$P15T/k1" NONE) $(sm_py crosskept "$P15T/k2" 4.6)" \
   "kept:0 at:- kept:1 at:1000 kept:1 at:4700"
p15_declared=$(grep -oE '^P15_CHECKS=[0-9]+' "$PS" | head -1 | cut -d= -f2)
p15_counted=$(awk '/^p15_run\(\) \{$/ { on = 1 } on && /^(is|ck) / { n++ } on && /^\}$/ { print n + 0; exit }' "$PS")
is "P15's own floor (--only P15) matches the column-0 checks inside p15_run" "${p15_declared:-undeclared}" "${p15_counted:-no p15_run}"
is "player-scenario.sh --only <not P15>, --cross-trials 0 or 13, and 13 trials of V8, H83 or AS each refuse and write no transcript" \
   "$(tr_refuse player-scenario.sh --only P9) $(tr_refuse player-scenario.sh --cross-trials 0) $(tr_refuse player-scenario.sh --cross-trials 13) $(tr_refuse player-scenario.sh --cross-v8-trials 13) $(tr_refuse player-scenario.sh --cross-h83-trials 13) $(tr_refuse player-scenario.sh --cross-as-trials 13)" \
   "2 0 2 0 2 0 2 0 2 0 2 0"

# CLAUDE.md rule 11, applied to this file: if a section stops executing, the
# summary must say so rather than printing a smaller number nobody reads.
# Raise this when you add a check; never lower it to make a run green.
# 165 -> 213 on 2026-10-06: F-M3-1 half (b), the 48 assertions for
# qa_transcript_start / qa_transcript_sync and for the population of scenarios
# that call them. scripts/check.sh reports this step's count and sets no floor
# of its own on it, so this number is the only floor the transcript
# assertions have.
# 213 -> 216 the same day, at integration: the mode control now runs under an
# explicit umask instead of the caller's, and the property that actually holds
# -- 0600 because we create the file rather than letting tee create it -- is
# asserted at three umasks including the two that used to redden this step.
# 233 -> 268 the same day, repairing the closing round's P3s: the focus guard's
# exhausted verdict, which instance the guard asks about, the primer the
# --to-compositor hatch used to burn and the mid-type steal that ended on the
# wrong diagnosis; shell.qml's focusWalk bounds, driven by extracting the real
# function; the directory-mode mask with group and other driven apart; the
# refusals that must leave no transcript (and the port-holder a refusing run
# must not kill, found while verifying them); the background starts that must
# redirect both streams; and qa_min_skipped.
# 270 -> 301 on 2026-10-07, D-SINK-13: qa_outcome both ways (including the naive
# form that reads a leak as a refusal), the TLS scenario's hit counters driven
# over a crafted log, its two floors, and its four argument refusals -- which is
# all of that scenario a machine with no display can reach.
# 335 -> 384 on 2026-10-09, D-SINK-18: qa_mode_private over a real file at each
# of the five modes that matter, with the world-readable-only form that calls a
# 0640 config private shown answering 0 beside it; qa_file_stamp /
# qa_file_untouched naming each field that can move, including the ctime case
# that the content-and-mtime form provably cannot see; and the config-mode
# scenario's floor, its five argument and mode refusals, the transcript a
# refusing run must not leave, and the XDG_CONFIG_HOME isolation that keeps
# every harness run out of the developer's own ~/.config -- with run.sh's own
# seeding function EXTRACTED and RUN, so the 0644 it seeds is a mode stat read
# off a file that code created rather than a string grepped out of it. That
# isolation is why the number jumped on a machine with no display: the
# scenario's own C1 is what OBSERVES it, and this step is what stops it being
# reverted quietly.
# 301 -> 335 the same day, D-SINK-16: qa_adopted and qa_stream_stopped both ways,
# each with the naive form that passes a run where nothing was adopted and a run
# where the attacker kept being fed; the paced body's three counters over the same
# crafted log; and `--pre-tls`'s three refusals, which matter because a dropped
# value there would stage the adoption case against the wrong tree.
# 385 -> 388 on 2026-10-11, D-LOGO-11 round two: logo-scenario.sh joins the
# gate's named list, and its floor is joined to its recipe and to check.sh.
# 388 -> 397 on 2026-10-11, D-CLIP-1: clip-scenario.sh joins the gate's named
# list, its two floors are joined to its recipe and to check.sh, and its 77
# path is driven from both modes with the transcript directory watched.
# 397 -> 408 the same day, D-CLIP-1 round two: the baseline floor steps down
# by one with L5 reported there, the offer size is pinned by mode (DR-B1),
# the console-sink sweep is derived from the payload letters, and the four
# scenarios proven to clean up on INT/TERM carry the two traps.
# 408 -> 416 on 2026-10-11, D-SINK-19 round two: key-scenario.sh joins the
# gate's named list (1), its two floors are joined to its recipe and to
# check.sh (4), the instrument is driven from node over the ruling's three
# clauses with the seam beside it (2), and it joins the proven-traps list (1).
# 416 -> 417 on 2026-10-11, D-SINK-19 round three: key-scenario.sh's cleanup
# records the live shell's children by parent pid before it reaps (1), the
# seam behind the TERM-inside-O proof.
# 417 -> 420 on 2026-10-12, D-SINK-19 round four: D3 and W read the
# per-reason reload counter and no lettered check reads the total (1),
# shell.qml reports that object and never lastSaveText (1), and
# sources-scenario's already-stored check seeds the key and waits for the
# host's line (1).
# 420 -> 435 the same day, D-SINK-19 round five: qa_json_field tells a
# present null (NULL) from an absent key (NOFIELD), qa_value rejects NULL,
# and the one-sentinel fold is shown reading both the same (5);
# key-scenario's held wants say NULL (1), cleanup restores the state
# directory's mode (1), F and L mark before the call they count (1), L
# drives the guide's key path and F restarts over the observed key (1),
# the two mutation patches apply (1) and are cited by file (1), run.sh
# clean removes a 0500 state directory, driven (1), rewind clears its
# fixture directory before its listener (1), and key-scenario's --tree
# lever refuses above the transcript (2). Two existing wants moved with
# the sentinel: the no-verb tree's `active` is a present null and reads
# NULL now (the two pins under "a tree without the verb").
# Round 6: the one grepped pointerState pin is replaced by six DRIVEN ones
# over HarnessLib.pointerStateOf (NOFIELD for a lacking field, NULL and the
# key, a bare service reports nothing, no_service, the per-reason object
# and no lastSaveText, and shell.qml's one-line delegation): +5; run.sh
# clean reports an rm it could not complete (1).
# 441 -> 443 on 2026-10-12, round 7: run.sh --host refuses a typo before it
# creates anything (1), and the lever's one variable is exported, recorded
# and read (1). The transcript-directory pin now unsets the variable itself
# (no count change).
# 408 -> 418 on 2026-10-12, D-REL-5: qa_model_files and qa_model_count, the
# shell reader of the split model's part list, driven over a synthetic split
# tree, a part gone missing, an aggregator naming nothing, a pre-split tree
# and this repository's own Model.mjs.
# 443 + 10 = 453 on 2026-10-12, the D-SINK-19 chain landed on the D-REL-5
# split: the chain's 35 (408 -> 443, above) and the split's 10 (408 -> 418,
# above) were counted from the same 408 on two branches, so the merge is
# their sum.
# 453 -> 454 on 2026-10-12, D-SINK-19 round 9: key-scenario's slow listener
# is killed by the pid its listener names (1). Two existing wants moved with
# Y and H (the key-path and restart counts, the U..P log marks).
# 454 -> 455 on 2026-10-12, D-SINK-19 round 10: hostEntry's storedShowLogos
# is a boolean and Y4 reads it (1). Two existing wants moved with Y4 (the
# U..P log marks, the key-path count).
# 418 -> 434 on 2026-10-13, F-HARNESS-20: qa_harness_home over a known
# environment -- each variable it exports, the one it leaves alone, the record
# of the home it replaced and that a second call keeps it, the two overrides
# dropped only when they name the real home (and kept when they do not), that
# it creates nothing, its refusal and that a refusal exports nothing, and
# qa_harness_real_home preferring the record and never answering with the
# scratch tree. The two
# XDG_CONFIG_HOME pins above were REPLACED, not added: they pinned a variable
# the verb had stopped reading.
# 455 + 16 = 471 on 2026-10-13, lane-key-m1 merged dev 4740a50: the lane's
# 455 and F-HARNESS-20's 16 (418 -> 434, above) were counted on two branches
# from the same 418, so the merge is their sum.
# 471 -> 472 on 2026-10-13, D-SINK-19 round 11 (R21): pointerState's derived
# migration booleans and refusal reports, driven (1).
# 472 -> 500 on 2026-10-15, F-HARNESS-21/22 (lane-clean-h): qa_served_fixture,
# qa_listener_owned and QA_URL_PAST_HOST_ERE driven both ways, the
# dead-fixture mutation seen red on a copy of this library, and the eight
# chno-mutation patches pinned to apply (22); qa_reap_players against
# stand-in players, the old TERM-only reap seen leaving one running (6).
# 500 -> 505 on 2026-10-16, R26g/R26h (lane-clean-a1): run.sh reap DRIVEN
# against a TERM-ignoring stand-in (2), the reap_player join and every
# served scenario reaching it (2), and the fifteen key-mutation patches
# counted (1; the apply pin itself was re-counted, not added).
# 505 unchanged on 2026-10-16, F4 (lane-clean-f1): the two watchdog
# patches join the apply pin and the folder count, which were re-counted
# (fifteen -> seventeen), not added. (The 472 -> 500 line above read
# "472 -> 494" until then; its own parts, 22 and 6, sum to 500, which is
# what 86d8265 set EXPECTED to.)
# 505 -> 513 on 2026-10-17, D-REL-7 landed on dev: qa_helper_parts against
# the python reader on this tree, its order, a missing part, an empty block,
# a one-file helper and no helper at all (8).
# 513 -> 515 on 2026-10-20, R27f (lane-sweep-a1): the open instrument's two
# floor joins (its check-tree recipe, and check.sh's OPEN_PREFLIGHT_MIN).
# 515 -> 548 on 2026-10-24, the P2/P3 harness round (lane-p23-harness):
# qa_helper_parts on a CRLF copy of the tree and the old reader beside it
# (3, F-HARNESS-34); qa_stop_pid against a deaf child, a kind one, a zombie,
# an orphan, the bad arguments, run.sh reap over a recorded server and a
# recycled pid, and the run.sh / scenario shapes (17, F-HARNESS-32); run.sh
# shot's decision table and m3's wrapper (10, F-HARNESS-12); the trap census,
# the empty-PATH drive over every scenario and the dirname census (3,
# F-HARNESS-18 and F-M3-18 (b)). 33 in all, and each section seen red
# against a9d20f9's run.sh, qa-lib.sh or scenarios (the lane report).
# 548 -> 549 on 2026-10-25: the logo live floor's W join (F-M3-18's live
# segment), seen red with the add line's number moved to 8 (and with one W
# line deleted) on lane-liveproofs.
# 549 -> 552 on 2026-10-25, lane-fh45 (F-HARNESS-45): run.sh reap through
# the helper's own door, driven against a listening stand-in (3); red on
# 96a1487's run.sh ("term gone", nothing said).
# 552 -> 573 on 2026-10-26, lane-fm324 (F-M3-24): the guard's window bit in
# the decision table (7) and in shot's (1); qa_key's SKIP class driven end to
# end through the real run.sh (8); focusSnapshot's windowActive wiring over
# its shipping text (5). Red on b43c4a4's run.sh, qa-lib.sh and shell.qml
# (the lane report has the per-check counts).
# 573 -> 576 on 2026-10-26, the recheck of lane-fm324: the SKIP class is off
# under Hyprland, end to end through qa_key (2) and in the predicate m3's
# shot wrapper calls (1); red on d4f653c's qa-lib.sh (3 failed).
# 576 -> 581 on 2026-10-26, lane-hfu (F-HARNESS-50): qa_helper_parts under
# pipefail and a writer that pauses after 8,192 bytes, 81853f7's reader beside
# it with pipefail on and off, and a stub that cannot be read, read by both
# (5). Red on e243c29's qa-lib.sh: the slow writer's "0 0" and the
# unreadable stub's 0 (2 failed).
# 581 -> 589 on 2026-10-26, lane-hfu (F-HARNESS-47): qa_target_nested over a
# hermetic Hyprland lock (7), and qa_key's SKIP for a signature inherited
# toward a cage (1); the desk case and the predicate's ck were rewritten over
# the same lock, not added. Red on e243c29's qa-lib.sh: 9 failed (the
# predicate absent, 127, and the inherited signature read as the desk).
# 589 -> 607 on 2026-10-26, lane-hfu (F-HARNESS-54): the window-inactive
# refusal worded by window kind, keyboard and target, a stand-in player named
# by pid (8, item 1); m3's shot() run over the real run.sh in place of the
# grep that pinned it (6 for 1, item 3: red on a copy whose wrapper skips
# every refused shot, 2 failed, where the grep read 1 and stayed green);
# m3's T5 chain driven, T5d's refusal included (5, item 2). Red on the
# F-HARNESS-47 commit's run.sh and m3-scenario.sh: the three wordings and
# T5d (4 failed); with e243c29's qa-lib.sh as well, 5.
# 607 -> 609 on 2026-11-01, F-HARNESS-86: HarnessLib.sourceKeysByUrl and
# newKeyKind driven (2), the learned-key instrument key-scenario reads
# every new source's key through since D-SINK-48 made it random.
# 609 -> 611 on 2026-11-08, F-HARNESS-96's sibling search: qa_leak_scan and
# qa_leak_on_labelled print a red's file:line locations and never the leaking
# text (2). Red on 8ff582f's qa-lib.sh: both printed the credential.
# 611 -> 645 on 2026-11-09, F-HARNESS-104: qa_sock_fits and
# qa_cage_runtime_fits called directly, the boundaries of all three socket
# names they size included (17); every script under scripts/ that starts cage
# run to its refusal with stand-ins first on PATH, private-bus.sh's bus
# socket at dbus's own limit with the real daemon as the positive control,
# and run.sh's scratch runtime through start and ipc (13); qa-player's cold
# guard on the shared count (2); check.sh's own clip step read out of the gate
# (2). Red on 6371c67's scripts: 30 of the 34 failed; 25 single-decision
# mutants of the new code, 25 red.
# 645 -> 647 the same day, the review of 40afe25: clip-scenario.sh starts its
# cage under a soft core limit of 0 (F-HARNESS-45's second layer, which the
# gate's own cage lacked), read from a stand-in cage, and its precondition
# (2). Red on 40afe25's clip-scenario.sh: the stand-in read `unlimited`.
# 647 -> 649 the same day, the review of cce5548: the unset refusal's line and
# the empty one's read apart, because cage 0.3.1 exits 1 on an unset
# XDG_RUNTIME_DIR before it makes a display and never aborts (2). Red on
# cce5548's qa-lib.sh: both read "unset or empty ... cage aborts".
# 649 -> 662 on 2026-11-12: qa_ref_commit's thirteen (F-HARNESS-53).
# 662 -> 683 the same day: qa_extract's eighteen and the three extractions
# that are sourced here taken whole (F-HARNESS-56).
# 683 -> 693 on 2026-11-14: shot's seven over a stub hyprctl and grim
# (F-HARNESS-58) and P10's three over a stub python3 (F-HARNESS-55).
# 693 -> 718 on 2026-11-16: the lock guard's twenty-five (F-HARNESS-85): the
# host's query stubbed, absent, and the real one over a stub hyprctl.
# 718 -> 737 the same day: sources_reply_clean's eleven (F-HARNESS-57) and
# argv_tls's eight (F-HARNESS-52), each function taken out of its scenario.
# 693 -> 697 on 2026-11-15 (dsink102, D-SINK-102): relay-scenario.sh joins
# the gate's list of check-tree scenarios with a live arm (1) and its three
# lever refusals above the transcript (3). Red on a tree without the
# scenario: all four failed. 697 -> 702 the same day: qa_cmdline_sans_relay_pin's
# five over three sleepers of the suite's own (red where qa-lib.sh lacks it).
# 702 -> 709 on 2026-11-16 (dsink102, lane-launch-load, D-SINK-102's
# conformance review): qa_signal_named's five and qa_stop_named's
# two, over stand-ins of the suite's own. Red where qa-lib.sh lacks them:
# all seven failed.
# 2026-11-16, the merge of dsink102 into dev (lane-merge): 737 + 16 = 753,
# dev's lock guard and scenario reads beside the branch's relay scenario,
# qa_cmdline_sans_relay_pin and qa_signal_named / qa_stop_named.
# 753 -> 754 the same day (F-HARNESS-114, the relay merge's review): no
# pkill call in any shell script under scripts/. Red on 76a382f, where
# qa-sources-scenarios.sh still had two.
# 754 -> 769 on 2026-11-18 (F-HARNESS-105): qa_display_reachable's fifteen,
# each under `env -i` with only the variables it names. Red on fdba6be's
# qa-lib.sh, which lacks the function: all fifteen failed.
# 769 -> 773 on 2026-11-22 (F-HARNESS-66): qa_rss_settled's four, over
# stand-ins of the suite's own. Red where it asks for two samples, as
# clip-scenario.sh's settle() did: the first failed, settled at half size.
# 773 -> 790 on 2026-11-22 (D-REL-14, lane-relsplit1): qa_service_files and
# qa_service_text's thirteen over this tree, the shared fixture, a broken
# copy and a CRLF copy, and the two slow trees' four (the first of the
# thirteen, which compared the shell with the python reader it wraps over
# this tree, was pointed at the node reader over the fixture by the settle of
# a27b90c: same count). Red where qa-lib.sh
# lacks the two functions: fifteen of the seventeen failed, all but the two
# extractions, which read no library and fail on a renamed function or a
# changed end line instead; the slow trees' two also red on 9ed04be's
# scenarios, which staged Service.qml alone ("0 same differs").
# 790 -> 792 on 2026-11-22 (F-HARNESS-123, lane-fix-relsplit1): a tree from
# before D-REL-5, whose Service.qml imports Model.js, is Service.qml alone and
# reads as its text. Red on 9b80fcb's service_files.py, which read the
# model's import as a code-behind: both failed.
# 792 -> 793 on 2026-11-22 (F-HARNESS-122, lane-relsplit2): check.sh's floor
# for chno-scenario's check-tree, which joined the gate that day, is the
# scenario's own plus one. Red on ab3d287's check.sh, which has no such floor.
# 793 -> 800 on 2026-11-22 (F-HARNESS-124, lane-fh124): qa_offer_listed's five
# over a stand-in wl-paste of the suite's own, and clip-scenario.sh's
# check-tree twice over stand-ins whose probes draw nothing and whose producer
# serves late or never. Red on d28039d's scripts: all seven failed, the two
# scenario runs reading P2's 0 bytes as the lead's gate did; and eight
# one-decision mutants of the function and of the scenario's call each red.
# 800 -> 802 on 2026-11-22 (F-HARNESS-124, lane-fix-fh124, from the recheck
# of 19c6235): qa_offer_listed reads a bound written with a leading zero as
# decimal, where 09 ended the caller's script, and refuses a producer pid of
# 0 or one written with a leading zero. Both red on 19c6235's qa-lib.sh.
# 802 -> 803 on 2026-11-22 (F-HARNESS-124, lane-fix-fh124, from the recheck
# of 19c6235): clip-scenario.sh's check-tree over a stand-in probe whose
# first start draws after 8 s, which only the warm start keeps from P4's
# `no-frame`. Red on d28039d's scenario and on a mutant without the
# warm_start call.
# 803 -> 804 on 2026-11-22 (F-HARNESS-125, lane-fix-fh124): clip-scenario.sh
# leaves no wl-copy buffer in the caller's TMPDIR from a producer stopped
# before it served. Red on 6684ef4's scenario (two left) and on d28039d's
# (three).
# 804 -> 819 on 2026-11-23 (F-HARNESS-126, the daily run): qa_decimal's ten
# and run.sh's own parse, driven, five. Red on d0d928f's scripts, 13 of the
# 15 (the old form's own line and --timeout 08 pass there); eight mutants red.
# 819 -> 820 on 2026-11-23 (D-REL-14, call (h), lane-relsplit3-arm):
# rewind-scenario.sh's cage arm asks qa_cage_runtime_fits above its trap,
# its export and its transcript. Red on bd65241's scenario (`unknown option:
# --cage`) and on a mutant without the call.
# 820 -> 828 on 2026-11-23 (D-REL-14, the review of the cage arm,
# lane-fix-relsplit3): the cage arm's refusal of the live session, its three
# branches and two controls driven through cage_start and cage_stop, the two
# extractions, and where the caller's signature is read. Red on bd65241's
# scenario, all eight; each branch red on a mutant without it, the controls
# on one that refuses every display, the order check on one that reads the
# signature below the unset.
# 828 -> 837 on 2026-11-24 (F-HARNESS-128, the daily run): key-scenario's,
# logo-scenario's and open-scenario's refusal of the live session, two
# branches and a control each, driven through each one's own cage_start and
# cage_stop.
# 837 -> 839 on 2026-11-25 (F-HARNESS-132, the daily run): the reload rig's
# start_qs over a stand-in that writes no pid, under the real gdb: the start
# fails, its gdb and the child gdb started are gone, promptly, before the
# rig says so. Red on bcd387f's run.sh (no end_gdb to take out; "1|held|gdb
# left|child left|slow|0|"), and on four mutants of the fix: no call, no
# TERM (slow), GDB_PID kept (held), no wait (early).
# 839 -> 850 on 2026-11-27 (F-HARNESS-60, the daily run): the focus guard
# asks again on the desk while the guide's window is not active yet, over a
# stub qs that counts its calls. Six red on f2668e3's run.sh; seven mutants
# of the fix each red.
# 850 -> 856 on 2026-11-27 (F-HARNESS-59, the daily run): m3's H6 chain
# driven over stubs, the IPC fallback behind a refused H6b included. Red on
# fbeb5b8's m3-scenario.sh (2 of 6), and on four mutants of the fallback.
# 856 -> 860 on 2026-11-27 (F-HARNESS-83, the daily run): player-scenario's
# P8 block over stubs, the second shell answering late. Red on 6a398e0's
# scenario (3 of 4), and on three mutants (no wait; a bound of 2 s; a miss
# that ends the scenario).
# 860 -> 870 on 2026-11-28 (F-HARNESS-51, the daily run): restart-shell over
# a stub qs and a stub quickshell, the seed the new shell is given. Red on
# 3eae25c's run.sh (10 of 10: nobody asked), and on nine mutants of the fix.
# 870 -> 889 on 2026-11-28 (D-PLY-28, lane-ply28fix): qa_p13_class's eleven
# cases and qa_player_verbs' eight, over stand-in processes with a helper's
# argv shape. New code, so red on one-decision mutants of each (QA-RESULTS
# "D-PLY-28: fixed").
# 889 -> 890 on 2026-11-28 (D-PLY-28, lane-ply28fix2): qa_p13_class given a
# play that was never accepted with a let-go time, as P13 gives it; red on
# the code recheck's c7, the `landed` test removed (1 failure).
# 890 -> 893 on 2026-11-29 (F-HARNESS-137, the daily run): four restarts in a
# row, each answered with what the shell before it stores, as shell.qml's
# own seed builder reads its environment. Red on 9a1da41's run.sh (6 of 13:
# the second restart seeds the recorded URL), and on three mutants.
# 893 -> 895 on 2026-11-29 (F-HARNESS-138, the daily run): player-scenario's
# two samplers held with SIGSTOP across the exit and the stop file. Red on
# 958e8af's scenario (NONE in 3 of 5 trials, the m8 shell up in 3 of 3),
# and on each loop's mutant.
# 895 -> 905 on 2026-12-02 (D-PLY-80's D5, lane-d5cage): player-scenario's
# P15 instruments -- harness-lib.js's probeAnswerLine (4), and L_PY's
# lockpid, cross, crossverdict and crosskept (4) -- P15's own floor and its
# option refusals. New code, so red on one-decision mutants of each
# (QA-RESULTS "D-PLY-80's D5").
# 905 -> 912 on 2026-12-10 (F-HARNESS-128's last half, the daily run): the
# lock branch of key-, logo- and open-scenario's cage_start (3), and
# clip-scenario's cage_start beside them (4). Red on 1508f8b3's scenarios
# (the lock's socket accepted by all four), and on each scenario's mutant
# without the question.
# 912 -> 915 on 2026-12-10 (F-HARNESS-151 (4), the daily run): a set
# WAYLAND_SOCKET refused by private-bus.sh (set, and set but empty) and by
# the filewatch spike, each as its first line out. Red on 3c59dffb's
# scripts (3 of 3), which start the bus and print the spike's banner. A
# fourth check, that the spike left no work directory, was dropped: the
# spike removes it at exit, so it was green on the old script too.
# 915 -> 923 on 2026-12-22 (F-HARNESS-152, the daily run): qa_signal_child's
# seven cases and the sweep that every bare kill of a recorded pid in
# scripts/ goes through it or carries its reason. The seven are red on
# 5822e0bf (no such function); the stranger, the $( ) and the several-pids
# cases are red on a mutant without the parent check; the sweep is red on
# 5822e0bf's scripts (38 lines).
# 923 -> 924 on 2026-12-22 (F-HARNESS-151 (1), the daily run): no needle of
# qa_signal_named or qa_stop_named in scripts/ is a program's bare name; red
# on d58be00f's ply28-p13 spike (its three `timeout` needles).
# 924 -> 925 on 2026-12-24 (D-LOGO-28, the lead's call J714): key-scenario
# waits for the logo consent's count before each of its four confirms, by
# the dev harness's logoConsentReady readout. Red on df8864be's scenario
# and harness shell: its six counts read 0 3 4 0 0 0 there.
# 925 -> 926 on 2026-12-24 (F-HARNESS-175, the lead's call J732, the settle
# of D-LOGO-28's review): key-scenario's consent_wait, cut from its text and
# driven over a stubbed ipc -- five states in one check. Red on cd975c42's
# function: the closed dialog reads 200 times there, where it reads once,
# and each give-up at a one-second bound ten times, where the clock ends
# it within four.
# 926 -> 927 on 2026-12-27 (J1040, the recording build's fix lane): P13's
# poll limit outlasts the start's watchdog in the bounds fixture and the 2 s
# a play is kept. Red on 6528ba9a's qa-lib.sh: 60000 against 64450.
# 927 -> 928 on 2026-12-28 (J1046, the recording build's third fix lane):
# the part-count checks read the count from scripts/helper_files.py, and one
# check holds that count above one. Red on 14080247: three checks wanted
# twelve parts where the stub loads thirteen.
# 928 -> 935 on 2026-12-29 (F-HARNESS-94, the daily run): qa_adopted's
# fourth argument, the shell's own replacement read in its log (six), and
# tls-scenario's adopt_witness cut from its text and driven over six runs
# (one). Red on 603fa31d's qa-lib.sh and tls-scenario.sh.
EXPECTED=935
section "summary"
printf '%d passed, %d failed\n' "$pass" "$fail"
if (( pass + fail != EXPECTED )); then
  printf 'FAIL qa-lib-test ran %d checks, expected %d (a section stopped executing)\n' \
    "$((pass + fail))" "$EXPECTED"
  fail=$((fail + 1))
fi
(( fail == 0 ))
