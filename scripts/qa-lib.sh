#!/bin/bash
# scripts/qa-lib.sh -- the predicates this project's test tooling asserts on.
#
# WHY THIS FILE EXISTS. The M2-02 verification pass found a harness assertion
# that had never executed: a counting helper returned two lines on a no-match,
# the arithmetic consuming it died as an expansion error, and bash ran neither
# the pass nor the fail. Seventeen more places in scripts/ had the same shape -
# a check that cannot fail, a sweep that is clean because the file it sweeps is
# empty, a comparison whose two sides are both empty because the tool that
# produced them is gone. CLAUDE.md rule 11: a check that has never been seen
# failing is decoration.
#
# Every function here is a predicate with THREE outcomes, not two:
#     0  the thing held, and we saw the evidence that lets us say so
#     1  the thing did not hold
#     2  VACUOUS - there was no evidence either way (empty capture, missing
#        file, dead IPC). A vacuous answer is never a pass.
#
# CLAUDE.md rule 12: the logic lives here, where scripts/qa-lib-test.sh calls
# it for real, rather than being reimplemented inside a scenario a test cannot
# reach. Source it as:  . "<repo>/scripts/qa-lib.sh"
#
# Sourcing this file defines functions and touches nothing else.

# ---------------------------------------------------------------- counting

# qa_count <ere> <file>
# ALWAYS prints exactly one line holding one non-negative integer, and always
# succeeds - a missing, empty or unreadable file counts 0. This is D-PLY-9:
# `grep -acE ... || echo 0` prints "0\n0" on a no-match, because grep -c prints
# its own 0 AND exits 1, so both sides of the || run. The two-line value then
# kills any $(( )) that consumes it, and a failed arithmetic EXPANSION stops
# bash from running the command at all - no pass, no fail, exit 0.
# `| wc -l` is the idiom player-scenario.sh already uses for player_count, and
# GNU grep terminates its last output line even on unterminated input, so it
# cannot undercount.
qa_count() {
  grep -aE -- "$1" "$2" 2>/dev/null | wc -l | tr -d ' '
}

# qa_count_multi <ere> <file>...  total matches across several files.
qa_count_multi() {
  local ere=$1 f total=0
  shift
  for f in "$@"; do total=$(( total + $(qa_count "$ere" "$f") )); done
  printf '%s\n' "$total"
}

# --------------------------------------------------------------- the model

# qa_model_files <plugin-root>
# The model's files, one absolute path per line, aggregator first: Model.mjs
# and the parts its own `from "./model/<part>.mjs"` lines name (D-REL-5). The
# part list is read from the aggregator, never kept here, which is the one
# reader of it in shell (scripts/model_files.py is the one in python).
# A tree from before the split -- a --baseline or --pre-tls ref -- has the
# one-file Model.js and no Model.mjs, and is answered with that file, so the
# rule-11 recipes that run a scenario against an old commit keep working.
# Exit 1 (and nothing printed) when the root holds neither, or an aggregator
# that names no part: a seam grep over no file must not read as a count of 0.
qa_model_files() {
  local root=$1 rel
  local -a parts=()
  if [[ -f $root/Model.mjs ]]; then
    mapfile -t parts < <(sed -nE 's#^(\}|export \{\}) from "\./(model/[a-z][a-z0-9-]*\.mjs)"$#\2#p' "$root/Model.mjs")
    (( ${#parts[@]} > 0 )) || return 1
    for rel in "${parts[@]}"; do [[ -f $root/$rel ]] || return 1; done
    printf '%s\n' "$root/Model.mjs"
    for rel in "${parts[@]}"; do printf '%s\n' "$root/$rel"; done
    return 0
  fi
  [[ -f $root/Model.js ]] || return 1
  printf '%s\n' "$root/Model.js"
}

# qa_model_count <ere> <plugin-root>
# qa_count over every file of the model. Prints one integer; prints nothing
# and exits 1 when qa_model_files does, so a caller sees "no model" and not 0.
qa_model_count() {
  local ere=$1 root=$2
  local -a files=()
  mapfile -t files < <(qa_model_files "$root")
  (( ${#files[@]} > 0 )) || return 1
  qa_count_multi "$ere" "${files[@]}"
}

# -------------------------------------------------------------- the helper

# qa_helper_parts <plugin-root>
# The helper's parts (D-REL-7), one absolute path per line, in the order the
# stub compiles them: the names in its generated `HELPER_PARTS = (` block
# (one `    ("NN-x.py", <length>, <crc32>),` entry a line), under bin/helper/. The list is read from the stub, never kept here, which
# makes this the one reader of it in shell (scripts/helper_files.py is the one
# in python, and qa-lib-test.sh proves the two agree on the real tree). The
# block's exact shape is guaranteed by scripts/split-helper.py --check.
# A tree from before the split -- a --baseline ref -- has a one-file helper,
# no HELPER_PARTS, and no parts: nothing printed, exit 0, because a copy of
# that stub alone is the whole helper. Exit 1 (and nothing printed) when the
# stub is missing, when the block names nothing, or when a named part is not
# there: a copy that leaves a part behind is a helper that cannot start.
# F-HARNESS-34: the stub is read with its CRs dropped, because the STUB
# itself reads its parts that way (each entry's length and CRC-32 are of the
# text with CRLF read as LF, D-REL-11) and a reader stricter than the thing
# it reads for is as wrong as one more forgiving (rule 10). Before this, a
# CRLF checkout's `^HELPER_PARTS = ($` never matched its CR-terminated line,
# so the split helper read as a one-file one -- exit 0, no parts -- and the
# slow trees would have staged the stub alone.
# F-HARNESS-50 (2026-10-26): the stub is read ONCE, into a variable, and the
# block is looked for there. It used to be `tr -d '\r' <stub | grep -q`, and
# every caller runs under `pipefail`: grep -q exits on the match (byte 6,294
# of the 9,137-byte stub), tr's next write takes SIGPIPE, the pipeline
# answers 141, and the `|| return 0` read that as "a one-file helper" -- no
# parts, status 0 -- 5 calls in 1500 under 2x CPU oversubscription, every
# time under a writer that pauses after 8,192 bytes. A stub that cannot be
# read at all is refused (1) rather than read as one with no block: the
# same failure, the writer's, masked the same way.
qa_helper_parts() {
  local root=$1 rel stub
  local -a parts=()
  [[ -f $root/bin/omarchy-iptv ]] || return 1
  stub=$(tr -d '\r' 2>/dev/null <"$root/bin/omarchy-iptv") || return 1
  [[ $'\n'$stub$'\n' == *$'\nHELPER_PARTS = (\n'* ]] || return 0
  mapfile -t parts < <(sed -n '/^HELPER_PARTS = ($/,/^)$/s/^    ("\([0-9][0-9]-[a-z][a-z0-9-]*\.py\)", [1-9][0-9]*, 0x[0-9a-f]\{8\}),$/\1/p' <<<"$stub")
  (( ${#parts[@]} > 0 )) || return 1
  for rel in "${parts[@]}"; do [[ -f $root/bin/helper/$rel ]] || return 1; done
  for rel in "${parts[@]}"; do printf '%s\n' "$root/bin/helper/$rel"; done
}

# ------------------------------------------------------------- the service

# qa_service_files <plugin-root>
# The service's files (D-REL-14), one absolute path per line: Service.qml
# first, then each code-behind its `import "<file>.js" as <Qualifier>` lines
# declare, in their order -- Service.qml alone on every tree before the split.
# The list is read out of Service.qml by scripts/service_files.py, the one
# reader of it in python (tests/service-files.js is node's, and
# tests/test_service_files.py proves the two agree), so there is no second
# list here: a code-behind Service.qml does not declare is one the engine
# never loads. Exit 1 (and nothing printed) when Service.qml is missing, is
# not UTF-8, or imports a script in any other form, or when a file it declares
# is not there: a copy of the tree that leaves a code-behind behind is a
# service that cannot load. The reader keeps a CR as text and its declaration
# takes one before the line's end, so a CRLF checkout (F-HARNESS-34's shape)
# names the same files.
qa_service_files() {
  local root=$1 names name lib=${BASH_SOURCE[0]%/*}
  local -a list=()
  [[ $lib == "${BASH_SOURCE[0]}" ]] && lib=.
  names=$(python3 -I "$lib/service_files.py" names "$root" 2>/dev/null) || return 1
  mapfile -t list <<<"$names"
  [[ ${#list[@]} -gt 0 && -n ${list[0]} ]] || return 1
  for name in "${list[@]}"; do [[ -f $root/$name ]] || return 1; done
  for name in "${list[@]}"; do printf '%s\n' "$root/$name"; done
}

# qa_service_text <plugin-root>
# The service as one text (D-REL-14): Service.qml with each declaration line
# dropped and each forwarder line read as the function it forwards to, with
# the comment block above it -- the one-file Service.qml a split was cut from,
# and Service.qml's own text, byte for byte, while it declares nothing. So a
# seam names what the service holds, not which file holds it. Printed as is
# by scripts/service_files.py, which reads every file whole before it writes
# a byte: exit 1 and nothing printed when it refuses (a declared code-behind
# missing, a forwarder it cannot read as one), so a count over its output is
# never a count over nothing.
qa_service_text() {
  local lib=${BASH_SOURCE[0]%/*}
  [[ $lib == "${BASH_SOURCE[0]}" ]] && lib=.
  python3 -I "$lib/service_files.py" text "$1" 2>/dev/null
}

# ------------------------------------------------------------- sentinels

# The tooling must never answer a question with the same value a healthy run
# would produce. `field` printing "" on a dead IPC is indistinguishable from
# "the service says this is unset", and three P14 assertions demanded exactly
# "". These sentinels are non-empty and are not a legal service value.
QA_NO_STATE=NOSTATE      # the IPC did not answer, or answered unparseable JSON
QA_NO_FIELD=NOFIELD      # it answered, and the field is absent (qa_json_field) or absent-or-null (qa_field)
QA_NULL=NULL             # it answered, the key is PRESENT, and its value is JSON null (qa_json_field only)
QA_NO_FILE=NOFILE        # the file is missing or unparseable
QA_NO_SESSION=NOSESSION  # the file parsed, and it holds no session record
QA_NO_DELTA=NODELTA      # one side of a before/after pair was not a number

# qa_value <answer>: true only for a real answer - not empty, not a sentinel.
# Use this wherever a check used to say [[ -n "$x" ]].
qa_value() {
  case ${1-} in
    "" | "$QA_NO_STATE" | "$QA_NO_FIELD" | "$QA_NULL" | "$QA_NO_FILE" | "$QA_NO_SESSION" | "$QA_NO_DELTA") return 1 ;;
  esac
  return 0
}

# qa_delta <before> <after>: the difference between two counter readings.
#   0  both sides were integers; the difference is on stdout
#   2  VACUOUS - a side was empty, a sentinel or anything else non-numeric;
#      QA_NO_DELTA is on stdout, which no expected value will ever match
# ALWAYS prints exactly one line and ALWAYS succeeds as a substitution, which
# is the whole point: `$(( $(counter) - before ))` dies as an arithmetic
# EXPANSION the moment the counter answers NOFIELD or "", and a failed
# expansion stops bash from running the `is` whose word it was - no pass, no
# fail, exit 0. That is D-PLY-9 exactly, and a counter read over IPC has far
# more ways to answer non-numerically than a grep does.
qa_delta() {
  local before=${1-} after=${2-}
  if [[ $before =~ ^-?[0-9]+$ && $after =~ ^-?[0-9]+$ ]]; then
    printf '%s\n' "$(( after - before ))"
    return 0
  fi
  printf '%s\n' "$QA_NO_DELTA"
  return 2
}

# qa_min_skipped <ticks> [denominator]: how many of <ticks> periodic samples a
# duty-cycle control must observe as SKIPPED before it has observed anything.
# Prints the number; prints QA_NO_DELTA and returns 2 for a non-integer.
#
# It exists because a bound written as "at least one of the N ticks" WEAKENS
# when N grows, and the arithmetic hides it. rewind-scenario.sh's R16 held
# `bstatus <= TICKS - 1` while TICKS went 3 -> 6 with the busy window (F-RWD-25,
# 32 s -> 62 s): that is 1-in-3 occupancy becoming 1-in-6, a control at half its
# old strength, under a note saying the bound "follows on its own" -- which is
# true as arithmetic and false as a statement about strength. Found by the first
# review of the transcript change. A proportional floor keeps the strength the
# shorter window had, so the next time the window grows the control grows with
# it instead of quietly relaxing.
#
# Integer division, floored, never below 1: a one-tick window can still only
# demand one, and demanding zero would make the control vacuous.
qa_min_skipped() {
  local ticks=${1-} denom=${2:-3} n
  if [[ ! $ticks =~ ^[0-9]+$ || ! $denom =~ ^[1-9][0-9]*$ ]]; then
    printf '%s\n' "$QA_NO_DELTA"
    return 2
  fi
  n=$(( ticks / denom ))
  (( n < 1 )) && n=1
  printf '%s\n' "$n"
  return 0
}

# qa_decimal <value> <min> <max>: <value> as the decimal whole number its
# digits spell, when that lies in <min>..<max>. Prints the number without
# leading zeros and returns 0; prints nothing and returns 1 for a value that
# is not all digits or lies outside the range; returns 2 for a bound that is
# not a whole number written without a leading zero.
#
# F-HARNESS-126. It exists because bash's arithmetic reads a leading zero as
# octal and the program handed the same string does not: run.sh checked
# `(( ENTRY_MS >= 400 && ENTRY_MS <= 5000 ))`, where 07000 is 3584 and
# passed, and exported the string, which the harness shell reads with
# parseInt(..., 10) as 7000, outside the range the check enforced; 0500 was
# refused as 320, and 0800 printed bash's own "value too great for base". So
# a caller compares, and passes on, what this prints, never what it was
# given. The zeros come off as text and a number of more than 15 digits is
# out of every range, so no value reaches the arithmetic that could wrap it.
qa_decimal() {
  local v=${1-} min=${2-} max=${3-}
  [[ $min =~ ^(0|[1-9][0-9]{0,14})$ && $max =~ ^(0|[1-9][0-9]{0,14})$ ]] || return 2
  [[ $v =~ ^[0-9]+$ ]] || return 1
  v=${v#"${v%%[!0]*}"}
  [[ -n $v ]] || v=0
  (( ${#v} <= 15 )) || return 1
  (( v >= min && v <= max )) || return 1
  printf '%s\n' "$v"
}

# qa_outcome <stream-hits> <failure-mark>
# D-SINK-13. What the ATTACKER saw, in one word, from two observations: how
# many GETs of this channel's path its server logged, and whether the service
# reached its own failure verdict for that channel.
#   0  played    the hit count is a positive integer. The attacker has the
#                bytes, the URL's credentials and the provider headers, and
#                nothing the service decides AFTERWARDS takes that back -- so a
#                logged GET wins any tie with a failure mark.
#   0  refused   no GET, and the service marked the channel failed.
#   1  undecided neither yet. NEVER a pass: a zero measured after a timeout is
#                not evidence that anything was refused, which is the whole
#                reason tls-scenario.sh waits for one of these two signals
#                instead of sleeping and reading a counter.
#   2  VACUOUS   the hit count is not a number at all. qa_count always prints
#                one integer, so this cannot happen through it -- and it is
#                refused anyway, because the one thing this predicate must
#                never do is read "I could not count" as "nothing was fetched".
#
# It lives here rather than inside the scenario because the scenario needs a
# display, a server and five harnesses to run, and this decision needs none of
# them: scripts/qa-lib-test.sh calls THIS function, the one the scenario calls,
# rather than a copy of its logic (CLAUDE.md rule 12). The obvious way to write
# it -- ask about the failure mark first -- reports `refused` for a tree that
# served the stream and then failed, which is exactly the tree D-SINK-13 is
# about; that counter-case is driven in qa-lib-test.sh.
qa_outcome() {
  local hits=${1-} mark=${2-}
  if [[ ! $hits =~ ^[0-9]+$ ]]; then
    printf '%s\n' "$QA_NO_DELTA"
    return 2
  fi
  if (( hits > 0 )); then
    printf 'played\n'
    return 0
  fi
  if qa_value "$mark"; then
    printf 'refused\n'
    return 0
  fi
  printf 'undecided\n'
  return 1
}

# qa_adopted <reported-pid> <staged-pid> <staged-alive 0|1> [<replaced 0|1>]
# D-SINK-16. Did the shell that came up after the upgrade MEET the player that
# was already running, or did it start one of its own? Nothing else in the
# adoption scenario means anything until that is settled: a run where the new
# shell quietly spawned a fresh player is a run that re-tested the launch path
# and called it the reattach path.
#   0  pid    the service names the staged player's own pid. Adoption, observed
#             directly, and the player is still there.
#   0  gone    the staged player is no longer running. Within the window the
#             caller establishes, nothing but the new shell can have ended it,
#             and both rulings for a player that cannot be made safe end this
#             way (reload it, or stop it). THE CALLER OWES THAT WINDOW: it must
#             have seen the process alive after the old shell went away, and the
#             stream it is reading must outlast the measurement, or "gone" is
#             just a player that reached the end of its file.
#   0  replaced  (F-HARNESS-94, 2026-12-29; only with the fourth argument 1)
#             the service names a DIFFERENT pid, the staged player is gone,
#             and the caller read in the shell's own log that it replaced
#             another build's player and rejected none. Restart on adoption
#             makes that a legitimate order: the shell meets the staged
#             player, ladders it down and names its own launch, and a witness
#             whose first poll comes after that never sees the staged pid
#             named. THE CALLER OWES THE LOG READING: exactly the
#             replacement's line and no rejection line, or it passes 0.
#   1  other   the service names a DIFFERENT live pid and nothing above
#             holds: with the staged one still running it spawned instead of
#             adopting; with it gone and no replacement read, it may have
#             rejected it. Never a pass -- this is the vacuous run the
#             predicate exists to catch.
#   1  none    neither yet. Keep waiting; never a pass.
#   2  VACUOUS the staged pid is not a pid, or the alive flag is not 0/1, or
#             a fourth argument is given and is not 0/1. A caller that cannot
#             say whether the process is there, or what the log said, gets no
#             answer rather than a reassuring one.
#
# Every sentinel qa_field can produce -- NOSTATE, NOFIELD, "" -- has to read as
# "not named", for the F1 reason: a shell that is not answering must not look
# like a shell that adopted. qa-lib-test.sh drives all three, and drives the two
# natural ways to write this that pass a run with no adoption in it.
qa_adopted() {
  local reported=${1-} staged=${2-} alive=${3-} replaced=0
  if [[ ! $staged =~ ^[1-9][0-9]*$ || ! $alive =~ ^[01]$ ]]; then
    printf '%s\n' "$QA_NO_DELTA"
    return 2
  fi
  if (( $# >= 4 )); then
    replaced=$4
    if [[ ! $replaced =~ ^[01]$ ]]; then
      printf '%s\n' "$QA_NO_DELTA"
      return 2
    fi
  fi
  if [[ $reported == "$staged" ]]; then
    printf 'pid\n'
    return 0
  fi
  # A DIFFERENT live reported pid is positive evidence that the shell spawned
  # its own player, and that is true whatever became of the staged process.
  # This arm used to sit BELOW the `alive == 0` one, so a run in which the
  # shell REJECTED the staged player -- killing it and starting its own --
  # answered `gone` and passed: `qa_adopted 9191 4242 0` printed `gone` and
  # returned 0. Every downstream check then passed through the LAUNCH fix
  # instead of the adoption fix, which would have certified D-SINK-16 having
  # measured nothing of it. Found by the review of the lane that wrote this.
  # Neither legitimate arm is affected: the reload case has reported ==
  # staged and the stop case has no reported pid at all.
  if [[ $reported =~ ^[1-9][0-9]*$ ]]; then
    # F-HARNESS-94: the one way a different pid is not a vacuous run. The
    # staged player must be gone (a replacement ladders it down before it
    # spawns) AND the caller must have read the replacement in the log, so
    # the rejection above still answers `other`.
    if (( alive == 0 && replaced == 1 )); then
      printf 'replaced\n'
      return 0
    fi
    printf 'other\n'
    return 1
  fi
  if (( alive == 0 )); then
    printf 'gone\n'
    return 0
  fi
  printf 'none\n'
  return 1
}

# qa_stream_stopped <closed-count> <chunks-at-close> <chunks-after-settle>
# D-SINK-16, the other half: an adopted player's ALREADY-OPEN stream must stop
# being fed, not merely stop being chosen. The three numbers come from the
# attacker's own log -- how many times it saw this connection end, and how many
# paced pieces of the body it had written at that moment and after a settle.
#   0  stopped  the server saw the connection end, and wrote nothing more.
#   1  fed      it went on writing. Never a pass, and this is the case the
#               obvious form gets wrong: a connection that was fed for another
#               two hundred pieces and THEN closed satisfies "closed > 0".
#   1  open     the server never saw it end: the player is still reading the
#               stream nobody authenticated.
#   2  VACUOUS  a count is not a number.
# It decides nothing about WHY the connection ended -- a reload, a stop and the
# process exiting all read the same here, and all three are the fix doing its
# job.
qa_stream_stopped() {
  local closed=${1-} at=${2-} after=${3-}
  if [[ ! $closed =~ ^[0-9]+$ || ! $at =~ ^[0-9]+$ || ! $after =~ ^[0-9]+$ ]]; then
    printf '%s\n' "$QA_NO_DELTA"
    return 2
  fi
  if (( after > at )); then
    printf 'fed\n'
    return 1
  fi
  if (( closed > 0 )); then
    printf 'stopped\n'
    return 0
  fi
  printf 'open\n'
  return 1
}

# qa_field <python-expr over d> <json>: the service half of the harness state.
# Prints NOSTATE when the JSON is not there, NOFIELD when the expression does
# not resolve, booleans as JSON, everything else as python prints it.
qa_field() {
  python3 -c '
import json, sys
raw = sys.argv[2]
try:
    d = json.loads(raw)["service"]
except Exception:
    print("NOSTATE"); raise SystemExit(0)
try:
    v = eval(sys.argv[1])
except Exception:
    v = None
print(json.dumps(v) if isinstance(v, bool) else ("NOFIELD" if v is None else v))' "$1" "$2" 2>/dev/null \
    || printf '%s\n' "$QA_NO_STATE"
}

# qa_json_field <python-expr over d> <json>: the whole answer, not its
# "service" half. This is what the M2-03 number verbs answer with
# (`numberState`, `number`, `commitNumber`, `cancelNumber`), and the sentinels
# matter more here than anywhere: a harness pointed at a tree WITHOUT those
# verbs answers `{"ok":false,"error":"no_verb","active":null,...}`, and a check
# written as [[ "$(field active)" == "false" ]] would then read "the entry is
# not active" and PASS against a tree that cannot answer at all. NOFIELD is
# not "false", so it fails instead.
#
# A PRESENT null and an ABSENT key are two different answers (D-SINK-19
# round 4, the live review's P3): one sentinel for both let `held:NOFIELD`
# read "nothing held" on a tree with no instrument at all. So: the
# expression raising (KeyError, TypeError, IndexError -- the key is not
# there) is NOFIELD; the expression answering None (the key is there and
# holds null) is NULL. A want that means "present and empty" says NULL and
# cannot be satisfied by a missing field -- PROVIDED the instrument lets
# the field be missing. Round 5 split this reader and left the instrument
# folding: `ipc pointerState` reported a property the tree lacked as null
# (`s.pendingEntryKey === undefined ? null : ...`), so the absence never
# reached this layer and `held:NULL` was green on f275bde (round-5 live
# lens, P2). Since round 6 pointerState is HarnessLib.pointerStateOf, which
# OMITS a property the service does not have, and qa-lib-test.sh drives it
# through this function: a service without pendingEntryKey reads NOFIELD,
# one holding nothing reads NULL.
#
# qa_field and qa_guide_field keep the one-sentinel fold on purpose
# (DQ-B15, rule 15 applied in round 6 and recorded rather than changed):
#   qa_field        the split would MOVE wants, and not all of them can be
#                   re-graded on this headless seat: chno-entry N8
#                   (`sf "['nowPlaying']" == NOFIELD`, a present null),
#                   player-scenario P14 (`d['failedAt'].get('t:live1')` ==
#                   NOFIELD, where `.get` turns the ABSENT mark into None, so
#                   the split would read the absence as NULL and invert the
#                   want), and qa-lib-test's `an absent field is NOFIELD`
#                   pair, written with the same `.get`. P14 needs the player
#                   arm, which this lane did not run.
#   qa_guide_field  no want moves, and that is the reason NOT to split it:
#                   the instrument behind it, shell.qml's state() guide half,
#                   folds `=== undefined ? null` too, so the reader could not
#                   tell an absence from a null either way -- a split that
#                   cannot go red for the thing it would be named for.
#                   Fixing it means doing to state() what round 6 did to
#                   pointerState, under readers (rewind R13 types into the
#                   guide with wtype) this seat cannot drive.
qa_json_field() {
  python3 -c '
import json, sys
raw = sys.argv[2]
try:
    d = json.loads(raw)
except Exception:
    print("NOSTATE"); raise SystemExit(0)
try:
    v = eval(sys.argv[1])
except Exception:
    print("NOFIELD"); raise SystemExit(0)
print(json.dumps(v) if isinstance(v, bool) else ("NULL" if v is None else v))' "$1" "$2" 2>/dev/null \
    || printf '%s\n' "$QA_NO_STATE"
}

# qa_guide_field <python-expr over d> <json>: the GUIDE half of `state()`,
# the half every number-entry scenario reads. NOSTATE when there is no guide
# in the answer at all - an overlay that failed to load answers `null` there,
# and `null` must not be able to satisfy a check.
qa_guide_field() {
  python3 -c '
import json, sys
try:
    d = json.loads(sys.argv[2])["guide"]
except Exception:
    print("NOSTATE"); raise SystemExit(0)
if d is None:
    print("NOSTATE"); raise SystemExit(0)
try:
    v = eval(sys.argv[1])
except Exception:
    v = None
print(json.dumps(v) if isinstance(v, bool) else ("NOFIELD" if v is None else v))' "$1" "$2" 2>/dev/null \
    || printf '%s\n' "$QA_NO_STATE"
}

# qa_session_id <state.json>: the session record a later shell would read.
qa_session_id() {
  python3 -c '
import json, sys
try:
    d = json.load(open(sys.argv[1]))
except Exception:
    print("NOFILE"); raise SystemExit(0)
s = d.get("session")
if not isinstance(s, dict) or not s.get("id"):
    print("NOSESSION"); raise SystemExit(0)
print(s["id"])' "$1" 2>/dev/null || printf '%s\n' "$QA_NO_FILE"
}

# qa_p13_class <landed 0|1> <attached_ms|-> <letgo_ms|-> <kept 0|1>
#   D-PLY-28 (lane-ply28fix, 2026-11-28): what one of player-scenario's P13
#   trials saw, in lane-ply28m's classes. `landed` is whether the new shell
#   accepted the play at all; `attached_ms` the first reading, in ms after
#   the play landed, with the observer on a player (socketAttached) and the
#   play's channel named; `letgo_ms` the first reading with nothing named;
#   `kept` whether the attached play was still named, and observed, 2 s on.
#     OK       observed within QA_P13_BOUND_MS and kept
#     SLOW     observed later, within the QA_P13_SLOW_MS the poll runs, kept
#     DROPPED  let go (nothing named), and not observed and kept
#     OTHER    anything else: not landed, or neither kept nor let go
#   P13 read `playing`, which the start owed behind the start-up probe makes
#   true within 0.1-0.3 s of the play, and then the record on disk, which
#   the play writes within about 2 s and nothing had cleared yet, so a play
#   lost after that read as nothing at all (lane-ply28fix2; this said "as
#   nothing but a lost record" until the measure recheck), and the "DROPPED"
#   lines of 2026-10-26 and 2026-11-02 said nothing of which of three things
#   they were. The bound: the slowest of lane-ply28m's 224 caged trials was
#   observed at 4.50 s (load 7.97), at most 2.45 s at load 3-6 on 7fd4dca
#   (2.54 s on 0.16.0's code; this said 2.57 s, LOADED t01 at load 2.37,
#   until the measure recheck re-read the trial tables), so 15 s, P13's own
#   figure, is 3.3 times the slowest measured. The poll's own limit
#   outlasts a start's watchdog, past which a play is no longer slow but
#   failed: 58.25 s when 60 s was set, 62.45 s since the say-why's exchange
#   (J1026), which 60 s no longer outlasted (J1040). 70 s is that watchdog,
#   the 2 s a play observed at its edge must then be kept, and a margin of
#   5.55 s for the poll's 0.2 s steps and each reading's own round trip.
#   UNRUN at 70 s: P13 runs in a nested cage with a real player, and the
#   round that set it ran no cage (qa-lib-test.sh holds the arithmetic
#   against tests/fixtures/player-bounds.json's start watchdog).
QA_P13_BOUND_MS=15000
QA_P13_SLOW_MS=70000
qa_p13_class() {
  local landed=${1-} attached=${2--} letgo=${3--} kept=${4-0}
  [[ $landed == 1 ]] || { printf 'OTHER\n'; return 0; }
  if [[ $attached =~ ^[0-9]+$ && $kept == 1 ]]; then
    if (( attached <= QA_P13_BOUND_MS )); then printf 'OK\n'; else printf 'SLOW\n'; fi
    return 0
  fi
  if [[ $letgo =~ ^[0-9]+$ ]]; then printf 'DROPPED\n'; else printf 'OTHER\n'; fi
}

# qa_player_verbs <helper>: how many processes now run <helper>'s `player
# start`, `player restart` or `player stop` -- an argv item that resolves to
# <helper>, then the items `player` and the verb. D-PLY-28: P13 restarted the
# shell while the older shell's stop still waited for the lock behind that
# shell's own start, whose player then outlived the restart; a new shell
# could adopt it and see it laddered under a play of its own channel
# (D-PLY-80). The count is of the helper path, not of a socket: it does not
# read the verb's --socket, so a run of the same tree on another socket
# counts too, which a caller must not have going. [2026-11-28, D-PLY-80,
# the judge's correction: this said the socket is not on a start's argv,
# that it rides in the environment since D-SINK-47. It is on the argv of
# every lock verb, a start's included: Model.helperSpawn moves only the
# private values (HELPER_PRIVATE_VALUE in model/mpv.mjs holds neither
# --socket nor --seq), and the helper's own census, pending_player_verbs,
# reads both there. So the count could be narrowed to one socket; it has
# not been.] Read from /proc, so nothing here finds a pid by pattern.
qa_player_verbs() {
  python3 -I -c '
import os, sys
helper = os.path.realpath(sys.argv[1])
n = 0
for entry in os.listdir("/proc"):
    if not entry.isdigit() or int(entry) == os.getpid():
        continue
    try:
        with open("/proc/%s/cmdline" % entry, "rb") as handle:
            items = [os.fsdecode(i) for i in handle.read().split(b"\0")]
    except OSError:
        continue
    for at, item in enumerate(items[:-2]):
        if item.endswith("omarchy-iptv") and os.path.realpath(item) == helper:
            if items[at + 1] == "player" and items[at + 2] in ("start", "restart", "stop"):
                n += 1
            break
print(n)' "${1-}" 2>/dev/null || printf 'NOCOUNT\n'
}

# ------------------------------------------------------------ /proc reads

# qa_cmdline <pid>: the process command line, space separated.
# An EMPTY pid used to collapse /proc/$1/cmdline to /proc//cmdline, which the
# kernel resolves to /proc/cmdline - so six "no secret on mpv's argv" checks
# were comparing the secrets against the KERNEL command line and passing.
qa_cmdline() {
  local pid=${1-}
  [[ $pid =~ ^[0-9]+$ ]] || return 1
  [[ -r /proc/$pid/cmdline ]] || return 1
  local cmd
  cmd=$(tr '\0' ' ' <"/proc/$pid/cmdline" 2>/dev/null) || return 1
  [[ -n $cmd ]] || return 1
  printf '%s\n' "$cmd"
}

# qa_cmdline_sans_relay_pin <pid>: qa_cmdline's line with exactly one kind
# of item left out -- `--http-proxy=http://127.0.0.1:<port>`, the deny-all
# relay pin D-SINK-102 puts on every player this tree starts (a port of
# 1-65535 with no leading zero, no credential, nothing after the port) --
# so an S-03 sweep for "://" reads what a channel could have put on the
# argv and not the pin. Any other `--http-proxy=` item stays, and the sweep
# then reads it as the URL it is: a credential, another host, a path. Read
# as the NUL-split items the kernel wrote, never from the joined string, and
# refused the way qa_cmdline refuses (an empty, non-numeric or gone pid).
qa_cmdline_sans_relay_pin() {
  local pid=${1-} item out=""
  local -a items=()
  [[ $pid =~ ^[0-9]+$ && -r /proc/$pid/cmdline ]] || return 1
  mapfile -d '' -t items <"/proc/$pid/cmdline" 2>/dev/null || return 1
  (( ${#items[@]} > 0 )) || return 1
  for item in "${items[@]}"; do
    if [[ $item =~ ^--http-proxy=http://127\.0\.0\.1:([1-9][0-9]{0,4})$ ]] && (( BASH_REMATCH[1] <= 65535 )); then
      continue
    fi
    out+="$item "
  done
  printf '%s\n' "$out"
}

# qa_listener_owned <port> <needle>: whose is the TCP listener on
# 127.0.0.1:<port>? The pid is read from the LISTENER (`ss -ltnp`), never
# from `$!` -- behind setsid `$!` is the wrapper (CLAUDE.md, parallel rule 3).
#   0  a listener exists and its command line carries <needle>
#   1  a listener exists and it is someone else's (or its pid is unreadable)
#   2  nothing listens there, or the arguments are unusable
# F-HARNESS-21 / -22: the chno scenarios play every channel from run.sh's
# fixture server on its FIXED port, and three lanes share this machine. A
# second harness's server on that port serves the same file name from ITS
# directory, so "the stream played" would be evidence about the wrong
# process; the scenario asks this, with its own scratch directory as the
# needle, before it counts a single play.
qa_listener_owned() {
  local port=${1-} needle=${2-} line pid cmd
  [[ $port =~ ^[0-9]+$ && -n $needle ]] || return 2
  line=$(ss -ltnpH "sport = :$port" 2>/dev/null | grep -F "127.0.0.1:$port " | head -n 1)
  [[ -n $line ]] || return 2
  pid=$(grep -oE 'pid=[0-9]+' <<<"$line" | head -n 1 | cut -d= -f2)
  cmd=$(qa_cmdline "$pid") || return 1
  [[ $cmd == *"$needle"* ]] && return 0
  return 1
}

# qa_reap_players <scratch>: end every mpv bound to THIS harness's socket,
# by pid, and make sure it is gone.
#   0  none was left (or none existed)
#   1  one survived even SIGKILL; named on stderr
#   2  the scratch directory is not an absolute path
# Found by lane-clean-h on 2026-10-15, and it is the cost of the repair
# above: once a scenario really PLAYS (a served stream rather than a dead
# URL), its detached player can outlive the harness. run.sh's reap is
# `pkill -f` with TERM only, and six of the lane's first fourteen nested-cage
# runs left a player behind -- each one ignoring TERM, in futex_do_wait at
# 42-52 % of a core for 35-48 minutes, about 2.7 cores between them on a
# machine three lanes share, until a SIGKILL ended them. So: matched by
# EXACT process name (`pgrep -x mpv`, which cannot match the shell running
# it) and then by the command line naming this scratch directory's socket,
# TERM, a bounded wait, KILL, and a final look. A kill that is not
# confirmed is reported, never assumed.
qa_reap_players() {
  local scratch=${1-} needle pids="" alive="" p c i
  [[ $scratch == /* ]] || return 2
  scratch=${scratch%/}
  needle="input-ipc-server=$scratch/runtime/omarchy-iptv/mpv.sock"
  for p in $(pgrep -x mpv 2>/dev/null); do
    c=$(qa_cmdline "$p") || continue
    [[ $c == *"$needle"* ]] && pids="$pids $p"
  done
  [[ -n $pids ]] || return 0
  # F-HARNESS-152: these pids are not a $! -- found a moment ago by exact
  # name and by the command line naming this scratch directory's socket.
  # shellcheck disable=SC2086
  kill -TERM $pids 2>/dev/null
  for ((i = 0; i < 50; i++)); do
    alive=""
    for p in $pids; do kill -0 "$p" 2>/dev/null && alive="$alive $p"; done
    [[ -z $alive ]] && return 0
    sleep 0.1
  done
  echo "qa_reap_players: TERM ignored for 5 s by mpv$alive ($scratch); sending KILL" >&2
  # F-HARNESS-152: as above, each still alive at the last look.
  # shellcheck disable=SC2086
  kill -KILL $alive 2>/dev/null
  for ((i = 0; i < 30; i++)); do
    pids=$alive; alive=""
    for p in $pids; do kill -0 "$p" 2>/dev/null && alive="$alive $p"; done
    [[ -z $alive ]] && return 0
    sleep 0.1
  done
  echo "qa_reap_players: mpv$alive survived SIGKILL ($scratch)" >&2
  return 1
}

# qa_stop_pid <pid> [grace-seconds] [what]: end ONE process by its recorded
# pid and make sure it is gone -- the qa_reap_players ladder over a single
# pid: TERM, a bounded wait (default 5 s), KILL, a final look (3 s), the
# KILL named on stderr. The pid is polled with `kill -0` and never `wait`ed
# on, because the caller need not be its parent (`run.sh reap` ends a
# detached shell an earlier invocation started). A child of the caller that
# has exited is a ZOMBIE until collected, and `kill -0` on a zombie
# succeeds, so a zombie counts as gone (qa_pid_live reads the state) and is
# collected with `wait` where it is ours.
#   0  gone (also: no pid given, or it was gone already)
#   1  survived SIGKILL; named on stderr
#   2  <pid> is not a number
# F-HARNESS-32: run.sh's exit cleanup and `reap`, its stop_detached_shell,
# and the text, tls and sources scenarios used to end their shell or server
# with TERM alone (plus a `pkill -f` pattern in run.sh); the ladder existed
# for players (F-HARNESS-30, measured ignoring TERM) and for nothing else.
# What this never does: look a pid up by pattern. The caller records the pid
# when it starts the process, and anything it did not record it cannot end.
qa_stop_pid() {
  local pid=${1-} grace=${2:-5} what=${3:-process} i ticks
  [[ -n $pid ]] || return 0
  [[ $pid =~ ^[0-9]+$ ]] || return 2
  [[ $grace =~ ^[0-9]+$ ]] || grace=5
  qa_pid_live "$pid" || { qa_collect_child "$pid"; return 0; }
  # F-HARNESS-152: the caller vouches for <pid> -- its own child, asked of
  # qa_signal_child 0 first, or one whose command line it has just read.
  kill -TERM "$pid" 2>/dev/null
  ticks=$(( grace * 10 ))
  for ((i = 0; i < ticks; i++)); do
    qa_pid_live "$pid" || { qa_collect_child "$pid"; return 0; }
    sleep 0.1
  done
  echo "qa_stop_pid: TERM ignored for ${grace} s by $what $pid; sending KILL" >&2
  kill -KILL "$pid" 2>/dev/null  # F-HARNESS-152: alive at the last look
  for ((i = 0; i < 30; i++)); do
    qa_pid_live "$pid" || { qa_collect_child "$pid"; return 0; }
    sleep 0.1
  done
  echo "qa_stop_pid: $what $pid survived SIGKILL" >&2
  return 1
}

# qa_pid_live <pid>: 0 while the process exists and is not a zombie -- the
# state field of /proc/<pid>/stat, read after the last ')' so a comm with a
# space or a parenthesis cannot shift it (the helper's proc_start_time reads
# the same line the same way).
qa_pid_live() {
  local st
  kill -0 "$1" 2>/dev/null || return 1
  st=$(cat "/proc/$1/stat" 2>/dev/null) || return 1
  st=${st##*) }
  st=${st%% *}
  [[ $st != Z && $st != X ]]
}

# qa_pid_present <pid>: 0 while /proc holds a process at <pid> that is not
# a zombie, whatever account owns it -- qa_pid_live without its `kill -0`,
# which fails with EPERM for another account's process. For a judge that
# must not read a pid it cannot signal as gone (qa_cage_down's child, the
# lead's settle Y11 of F-HARNESS-114, 2026-12-05).
qa_pid_present() {
  local st
  [[ ${1-} =~ ^[1-9][0-9]*$ ]] || return 1
  st=$(cat "/proc/$1/stat" 2>/dev/null) || return 1
  st=${st##*) }
  st=${st%% *}
  [[ -n $st && $st != Z && $st != X ]]
}

# qa_collect_child <pid>: collect a finished child's status if it is ours;
# for a pid that is not our child bash says so and we say nothing. Only
# called once qa_pid_live says the process is gone or a zombie, so this
# never blocks.
qa_collect_child() { wait "$1" 2>/dev/null; return 0; }

# qa_signal_named <TERM|KILL|0> <needle> <pid>: send one signal to <pid>
# through a pidfd, and only once that pidfd's process has a command-line
# item that begins with <needle> (the items the kernel wrote, NUL-split, so
# a needle cannot match across two items): a pid that exits and is reused
# between the read and the signal is never reached, and a process whose
# command line does not name this run is never signalled at all.
#   0  sent
#   1  the process's command line carries no such item: left alone
#   2  unusable arguments, or the process is gone (or unreadable)
# D-SINK-102's conformance review, 2026-11-16: a test SIGKILLed a
# pid it read off a player's PARENT, which on a tree with no relay was the
# user's own `systemd --user` manager, and the desktop session ended three
# times. The harness's own signals of a pid it found by ancestry (a
# process's children, read off /proc or `pgrep -P`) go through this, with a
# needle naming this run.
qa_signal_named() {
  local sig=${1-} needle=${2-} pid=${3-}
  [[ $sig == TERM || $sig == KILL || $sig == 0 ]] || return 2
  [[ -n $needle && $pid =~ ^[1-9][0-9]*$ ]] || return 2
  python3 -I -c '
import os, signal, sys
number = {"TERM": signal.SIGTERM, "KILL": signal.SIGKILL, "0": 0}[sys.argv[1]]
needle, pid = os.fsencode(sys.argv[2]), int(sys.argv[3])
try:
    fd = os.pidfd_open(pid)
except OSError:
    sys.exit(2)
try:
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as handle:
            items = handle.read().split(b"\0")
    except OSError:
        sys.exit(2)
    if not any(item.startswith(needle) for item in items if item):
        sys.exit(1)
    try:
        signal.pidfd_send_signal(fd, number)
    except OSError:
        sys.exit(2)
finally:
    os.close(fd)
' "$sig" "$needle" "$pid" 2>/dev/null
}

# qa_signal_child <TERM|KILL|INT|STOP|CONT|0> <pid>...: send one signal to
# each <pid> through a pidfd, and only while that pidfd's process is still a
# child of the calling shell (`$BASHPID`: the shell that ran the `&` that
# recorded the pid in `$!`), read from /proc/<pid>/stat once the pidfd is
# open. bash reaps a background child that ends, so a pid recorded from `$!`
# is free for reuse from then on, and a bare `kill "$PID"` reaches whatever
# holds it next (F-HARNESS-152); a process that took the number is not this
# shell's child, so it is left alone. A child that has exited and not been
# collected is a zombie, still this shell's, and signalling it is harmless.
# Call it in the shell that started the child, never in a `$( )` or a pipe:
# there `$BASHPID` names the subshell, and the child is left alone.
#   0  sent to every pid
#   1  some pid is not this shell's child: left alone
#   2  unusable arguments, or some pid is gone (or unreadable): nothing sent
#      to it
# The largest of the per-pid answers is returned; every pid is tried.
qa_signal_child() {
  local sig=${1-}
  [[ $sig == TERM || $sig == KILL || $sig == INT || $sig == STOP \
     || $sig == CONT || $sig == 0 ]] || return 2
  shift
  (( $# )) || return 2
  local pid
  for pid in "$@"; do [[ $pid =~ ^[1-9][0-9]*$ ]] || return 2; done
  python3 -I -c '
import os, signal, sys
number = {"TERM": signal.SIGTERM, "KILL": signal.SIGKILL, "INT": signal.SIGINT,
          "STOP": signal.SIGSTOP, "CONT": signal.SIGCONT, "0": 0}[sys.argv[1]]
parent = int(sys.argv[2])
worst = 0
for text in sys.argv[3:]:
    pid = int(text)
    try:
        fd = os.pidfd_open(pid)
    except OSError:
        worst = max(worst, 2)
        continue
    try:
        try:
            with open("/proc/%d/stat" % pid, "rb") as handle:
                stat = handle.read()
            ppid = int(stat[stat.rindex(b")") + 2:].split()[1])
        except (OSError, ValueError, IndexError):
            worst = max(worst, 2)
            continue
        if ppid != parent:
            worst = max(worst, 1)
            continue
        try:
            signal.pidfd_send_signal(fd, number)
        except OSError:
            worst = max(worst, 2)
    finally:
        os.close(fd)
sys.exit(worst)
' "$sig" "$BASHPID" "$@" 2>/dev/null
}

# qa_stop_named <pid> <needle> [grace-seconds] [what]: qa_stop_pid's ladder
# (TERM, a bounded wait, KILL, a final look) with every signal sent through
# qa_signal_named, for a pid this run did not record itself.
#   0  gone (also: no pid given, or it was gone already)
#   1  survived SIGKILL; named on stderr
#   2  <pid> is not a number, or no needle
#   3  its command line does not name <needle>: left alone, named on stderr
qa_stop_named() {
  local pid=${1-} needle=${2-} grace=${3:-5} what=${4:-process} i ticks rc
  [[ -n $pid ]] || return 0
  [[ $pid =~ ^[0-9]+$ && -n $needle ]] || return 2
  [[ $grace =~ ^[0-9]+$ ]] || grace=5
  qa_pid_live "$pid" || { qa_collect_child "$pid"; return 0; }
  qa_signal_named TERM "$needle" "$pid"; rc=$?
  if (( rc == 1 )); then
    echo "qa_stop_named: $what $pid does not name this run; left alone" >&2
    return 3
  fi
  ticks=$(( grace * 10 ))
  for ((i = 0; i < ticks; i++)); do
    qa_pid_live "$pid" || { qa_collect_child "$pid"; return 0; }
    sleep 0.1
  done
  echo "qa_stop_named: TERM ignored for ${grace} s by $what $pid; sending KILL" >&2
  qa_signal_named KILL "$needle" "$pid"
  for ((i = 0; i < 30; i++)); do
    qa_pid_live "$pid" || { qa_collect_child "$pid"; return 0; }
    sleep 0.1
  done
  echo "qa_stop_named: $what $pid survived SIGKILL" >&2
  return 1
}

# qa_served_fixture <template> <out> <port>: the harness fixture with EVERY
# stream served by run.sh's fixture server on <port>, one distinct URL per
# row (`test.ts?ch=<name>`; python's http.server drops the query, so they
# are one file and twenty channel ids). Status 1, and no file, on a template
# with no dead stream line or nothing to write.
# F-HARNESS-21 / -22, the root cause the two chno scenarios shared: the
# template's streams are DEAD (127.0.0.1:9), so mpv exits about 1.4 s after
# every tune (measured under a nested cage, 2026-10-15) and the service
# clears nowPlaying ON ITS OWN. Every check that read "what is playing" a
# moment after a tune -- chno's N19 tail and N20, chno-entry's N3, N4 and
# N9 -- was reading a value with a timer on it. With a stream that stays up,
# nothing clears, and a check that reads nowPlaying reads a decision.
qa_served_fixture() {
  local template=${1-} out=${2-} port=${3-} dead
  [[ -f $template && -r $template && -n $out && $port =~ ^[0-9]+$ ]] || return 1
  dead=$(qa_count '^http://127\.0\.0\.1:9/dead/[A-Za-z0-9_-]+\.m3u8$' "$template")
  (( dead > 0 )) || return 1
  sed -E -e "s|__LIVE__|http://127.0.0.1:$port/test.ts|g" \
         -e "s|^http://127\\.0\\.0\\.1:9/dead/([A-Za-z0-9_-]+)\\.m3u8\$|http://127.0.0.1:$port/test.ts?ch=\\1|" \
         "$template" >"$out" 2>/dev/null || { rm -f "$out"; return 1; }
  # Nothing dead may survive the rewrite: a row still pointing at port 9
  # would be the race this exists to remove, back on one channel.
  if (( $(qa_count '127\.0\.0\.1:9/dead/' "$out") > 0 )); then rm -f "$out"; return 1; fi
  return 0
}

# ------------------------------------------------------- privacy sweeps

# qa_leak_scan <control-ere> <leak-ere> <file>...
#   0 clean, and the control proves the capture holds what we were sweeping
#   1 a leak - anywhere in the capture, not only on our own lines. Each leaking
#     line is printed as <file>:<line> and never its text: the text is the
#     leak, and a red that echoed it would copy it into the transcript the
#     run's evidence lives in (F-HARNESS-96's class, found by its sibling
#     search; tls-scenario.sh already counted rather than echoed, by hand).
#   2 vacuous: a file is missing, unreadable or EMPTY, or the control matched
#     nothing anywhere, so the capture is not evidence of anything
# A1: `grep -nE '<leak>' journal.txt qs-log.txt && echo FAILURE || echo ok`
# printed "redaction ok" for an empty file, for a journalctl that failed and
# wrote only an error, and for a capture window that caught nothing.
qa_leak_scan() {
  local control=$1 leak=$2
  shift 2
  local f hits
  for f in "$@"; do
    [[ -f $f && -r $f && -s $f ]] || return 2
  done
  [[ $(qa_count_multi "$control" "$@") -gt 0 ]] || return 2
  hits=$(for f in "$@"; do
    grep -naE -- "$leak" "$f" 2>/dev/null | cut -d: -f1 |
      while IFS= read -r n; do printf '%s:%s\n' "$f" "$n"; done
  done)
  [[ -z $hits ]] || { printf '%s\n' "$hits"; return 1; }
  return 0
}

# qa_leak_on_labelled <label-ere> <leak-ere> <file>
# The A4 shape: sweep only the lines that carry one of the labels, and refuse
# to call it clean when there are no such lines. `! grep -E <labels> log |
# grep -qE '://'` passed on an empty log AND on a log leaking a URL on a line
# that carried no label.
qa_leak_on_labelled() {
  local label=$1 leak=$2 file=$3 hits
  [[ -f $file && -r $file ]] || return 2
  [[ $(qa_count "$label" "$file") -gt 0 ]] || return 2
  # Locations only, as qa_leak_scan prints them; the leak is tested against
  # each labelled line's text, never against the number grep put before it.
  hits=$(grep -naE -- "$label" "$file" 2>/dev/null |
    while IFS= read -r line; do
      grep -qaE -- "$leak" <<<"${line#*:}" && printf '%s:%s\n' "$file" "${line%%:*}"
    done)
  [[ -z $hits ]] || { printf '%s\n' "$hits"; return 1; }
  return 0
}

# qa_answer_lacks <needle-ere> <answer>
#   0 the answer is non-empty and does not carry the needle
#   1 it carries it
#   2 the answer is empty - the IPC is dead, which is not evidence of anything
#
# QA_URL_PAST_HOST_ERE: the needle for "this answer carries a URL" that rule 5
# can be held to. Rule 5 REDACTS to scheme and host, so `http://127.0.0.1`
# is the redaction itself, not a leak -- and the bare `://` the R12 checks
# used matched it: chno-entry's state answer went red on
# `service.lastError` = "Failed to open http://127.0.0.1." after a dead
# tune (F-HARNESS-22, measured 2026-10-15). This matches a URL only when
# something follows its host: a path, a query, a fragment, or userinfo
# (the `@` the credentials ride in). A host is cut at the first of those,
# so `user:pass@host` is caught at its `@` and never read as a host.
QA_URL_PAST_HOST_ERE='[A-Za-z][A-Za-z0-9+.-]*://[^/"?#@ ]*[/?#@]'
qa_answer_lacks() {
  local needle=$1 answer=$2
  [[ -n $answer ]] || return 2
  grep -qE -- "$needle" <<<"$answer" && return 1
  return 0
}

# --------------------------------------------------------- file evidence

# qa_json_normalized <file>: sorted JSON on stdout, or status 1 and nothing.
# A3: diff <(jq -S . before) <(jq -S . after) exits 0 when BOTH jq calls fail,
# so "shell.json restored" printed on a missing snapshot or a malformed file.
qa_json_normalized() {
  local file=$1 out
  [[ -s $file ]] || return 1
  out=$(jq -S . "$file" 2>/dev/null) || return 1
  [[ -n $out ]] || return 1
  printf '%s\n' "$out"
}

# qa_tree_count <dir> [find args...]: how many paths a find under <dir>
# examined. Status 1 when the directory is not there - A2's `find $PLUGIN_DIR
# -newer ...` printed nothing for a directory that did not exist, and "no
# writes inside the plugin directory" read as proven.
# qa_openms <expected-view> <openMs-json>
# The guide's open-budget number, or a refusal. Prints "<ms-csv> <realised>"
# on 0; prints nothing and answers 1 or 2 otherwise.
#
# WHY THIS IS A PREDICATE AND NOT AN ARITHMETIC. `openMs` force-lays-out the
# channel view before it stops the clock, because the delegates are where the
# work is. Until 2026-09-25 it resolved the single literal objectName
# "resultList", and its ONLY caller -- a person reading the JSON -- had no way
# to know whether that resolution succeeded, because the return value was
# discarded and the payload never said. The comment above it asserted the
# opposite: that a changed id would be "visibly wrong rather than quietly
# optimistic". With a second channel view on the way, a run with that view on
# screen would have laid out nothing, created no delegates, and reported a
# fast, plausible number for an empty screen. That is the shape this whole
# file exists to stop: a measurement that cannot fail.
#
# So: a payload with no `view` field is VACUOUS (2), not a number -- that is
# the old instrument's exact payload and it must never be accepted again. A
# payload naming a DIFFERENT view than the caller expected is a failure (1),
# because the number is real but it is not the number that was asked for.
qa_openms() {
  python3 -c '
import json, sys
want, raw = sys.argv[1], sys.argv[2]
try:
    d = json.loads(raw)
except Exception:
    raise SystemExit(2)
if not isinstance(d, dict) or "ms" not in d:
    raise SystemExit(2)
# No `view` key at all is the pre-2026-09-25 instrument. It cannot say what it
# measured, so it did not measure anything we can use.
if "view" not in d:
    raise SystemExit(2)
view = str(d.get("view") or "")
if view == "":
    raise SystemExit(2)          # nothing was forced: no delegates, no number
if want and view != want:
    raise SystemExit(1)          # a real number, for the wrong screen
ms = d.get("ms")
if not isinstance(ms, list) or not ms:
    raise SystemExit(2)
print("%s %s" % (",".join(str(x) for x in ms), d.get("realised", -1)))
' "$1" "$2" 2>/dev/null
}

qa_tree_count() {
  local dir=$1
  shift
  [[ -d $dir ]] || return 1
  find "$dir" "$@" 2>/dev/null | wc -l | tr -d ' '
}

# qa_ref_commit <repo> <ref>: the short name of the COMMIT a ref names.
# F-HARNESS-53: the baseline-capable scenarios printed
# `rev-parse --short "$BASELINE"`, which for an annotated tag is the tag
# object: `--baseline v0.15.0` read `v0.15.0 (a204f9b)` where the commit
# exported is e710341, so a transcript named an object no log shows. A ref
# that names no commit (a tree, a blob, a typo) prints `no-commit` and
# returns 1, so a transcript line is never built from an empty answer.
qa_ref_commit() {
  local repo=$1 ref=$2 sha
  if sha=$(git -C "$repo" rev-parse --verify --quiet --short "$ref^{commit}" 2>/dev/null) && [[ -n $sha ]]; then
    printf '%s\n' "$sha"
    return 0
  fi
  printf 'no-commit\n'
  return 1
}

# qa_extract <file> <start-ERE> <end-ERE> [max-lines]: the text of every
# range that opens at a line matching <start> and closes at the first LATER
# line matching <end>, both lines included -- `sed -n '/start/,/end/p'`,
# except that it prints NOTHING and returns 1 unless every range it opened
# also closed, inside <max-lines> (default 60), and at least one opened.
# F-HARNESS-56: sed prints an unclosed range to the end of the file, and the
# suite then sourced that text, so a scenario whose end anchor had moved
# would have handed the shell its whole top level, which starts a harness
# (the held F-HARNESS-46 test did exactly that on b43c4a4). Text taken out
# of a script to be RUN goes through here; the patterns are EREs, so a
# literal `(`, `)`, `{` or `}` is written with a backslash.
qa_extract() {
  local file=$1
  [[ -f $file && -r $file ]] || return 1
  QA_X_START=$2 QA_X_END=$3 QA_X_MAX=${4:-60} awk '
    BEGIN { s = ENVIRON["QA_X_START"]; e = ENVIRON["QA_X_END"]; max = ENVIRON["QA_X_MAX"] + 0 }
    !open { if ($0 ~ s) { open = 1; len = 1; found = 1; buf[++n] = $0 } ; next }
    { buf[++n] = $0; len++
      if (len > max) { bad = 1; exit }
      if ($0 ~ e) open = 0 }
    END { if (bad || open || !found) exit 1
          for (i = 1; i <= n; i++) print buf[i] }' "$file"
}

# qa_same_file <src> <dst>: byte-identical, both present. C1 discarded the
# status of the cp that stages the tree under test, so a failed copy left the
# PREVIOUS run's Model.js in place while the rest of the tree moved on.
qa_same_file() {
  local src=$1 dst=$2
  [[ -f $src && -f $dst ]] || return 1
  cmp -s "$src" "$dst"
}

# qa_wait_nonempty <file> <secs>: poll for a file with content in it.
# C6 read a background server's port file after a flat `sleep 0.3` and built
# http://127.0.0.1:/slow.m3u out of the empty answer.
qa_wait_nonempty() {
  local file=$1 secs=$2 i
  for ((i = 0; i < secs * 10; i++)); do
    [[ -s $file ]] && return 0
    sleep 0.1
  done
  return 1
}

# --------------------------------------------------- capability probes

# qa_case_arm <file> <token>: does <file> PARSE this option, rather than merely
# mention it? D1 used a bare `grep -q -- --detach run.sh`, which the file's own
# header comment satisfies, so deleting the case arm left the gate green.
qa_case_arm() {
  local file=$1 token=$2
  # Only option/verb spellings, so the token is its own ERE (- is literal).
  [[ $token =~ ^[A-Za-z0-9_-]+$ ]] || return 2
  grep -qE "^[[:space:]]*${token}\)" "$file"
}

# qa_defines_function <file> <name>: `function <name>(` - an anchor a comment
# mentioning the name does not satisfy.
qa_defines_function() {
  grep -qE "function[[:space:]]+$2[[:space:]]*\(" "$1"
}

# ------------------------------------------------------------- shell env

# qa_safe_path <path>: true only for a path that cannot act as shell text.
# F4/C2: these scripts interpolate an environment-supplied scratch path into
# `bash -c` snippets and into a sourced env file. Until every snippet takes its
# data as argv, the defence is to refuse data that could be code: quotes,
# backquotes, $, \, ;, &, |, <, >, (), {}, *, ?, newline.
qa_safe_path() {
  local p=${1-}
  [[ -n $p ]] || return 1
  [[ $p == /* ]] || return 1
  [[ $p != *[\'\"\`\$\\\;\&\|\<\>\(\)\{\}\*\?]* ]] || return 1
  [[ $p != *$'\n'* ]] || return 1
  return 0
}

# qa_env_line <NAME> <value>: one `export NAME=<quoted>` line that a later
# `.` re-reads as the same bytes. C2 wrote export X="$value" by hand, so a
# path carrying $, a backquote, a backslash or a double quote was re-expanded
# - or executed - when restart-shell sourced it.
qa_env_line() {
  printf 'export %s=%q\n' "$1" "$2"
}

# -------------------------------------------------------- container modes
#
# D-SINK-18. The plugin writes provider URLs into ~/.config/omarchy/shell.json,
# a file it does not own. The packaged default is 0644, and the host's atomic
# `FileView` writer preserves whatever mode the file already has -- both
# MEASURED by the lead on 2026-10-09 with a purpose-built probe, recorded in
# docs/QA-RESULTS.md under "Fourth maintainer finding". Neither measurement is
# this lane's; this lane holds no display and could not retake them. What they
# settle is that "is the container private?" is a question the plugin has to
# ASK rather than assume, and these three predicates are how a test asks it.
#
# THE MASK IS 077 AND ITS TWO HALVES ARE REPORTED APART. That is the
# qa_transcript_start lesson repeated rather than relearned: its first version
# was graded only against /tmp, which is 1777 and so trips every candidate
# mask, and weakening 077 to 004 reddened nothing. A 0640 shell.json is
# exactly as exposed to everyone in the owning group as a 0644 one is to the
# world, and a predicate that reads only the world bit calls it private.

# qa_mode_private <path>
#   private  mode & 077 == 0 -- nobody but the owner can read it
#   group    only the group half is set (0640, 0660, ...)
#   other    only the world half is set (0604, 0606, ...)
#   both     both halves (0644, 0666, ...)
#   NOFIELD  no such file, or stat answered something that is not an octal mode
# A vacuous answer is never a pass: a file that is not there is not a private
# one, and a credential must not be written into a container nobody measured.
qa_mode_private() {
  local p=${1-} m g o
  m=$(stat -c '%a' -- "$p" 2>/dev/null)
  if [[ -z $m || ! $m =~ ^[0-7]+$ ]]; then
    printf '%s\n' "$QA_NO_FIELD"
    return 2
  fi
  g=$(( 0$m & 070 ))
  o=$(( 0$m & 007 ))
  if (( g && o )); then printf 'both\n';  return 1; fi
  if (( g ));      then printf 'group\n'; return 1; fi
  if (( o ));      then printf 'other\n'; return 1; fi
  printf 'private\n'
  return 0
}

# qa_file_stamp <path>: one line of four fields -- sha256, octal mode, mtime
# and ctime at nanosecond resolution -- or NOFIELD for anything that is not a
# readable regular file. Handed to qa_file_untouched to say that a run left a
# file completely alone.
qa_file_stamp() {
  local p=${1-} s line
  [[ -f $p ]] || { printf '%s\n' "$QA_NO_FIELD"; return 2; }
  s=$(sha256sum -- "$p" 2>/dev/null | cut -d' ' -f1)
  if [[ ! $s =~ ^[0-9a-f]{64}$ ]]; then
    printf '%s\n' "$QA_NO_FIELD"
    return 2
  fi
  line=$(stat -c "%a %.9Y %.9Z" -- "$p" 2>/dev/null)
  if [[ ! $line =~ ^[0-7]+\ [0-9.]+\ [0-9.]+$ ]]; then
    printf '%s\n' "$QA_NO_FIELD"
    return 2
  fi
  printf '%s %s\n' "$s" "$line"
  return 0
}

# qa_file_untouched <path> <stamp-from-qa_file_stamp>
#   untouched  all four fields match
#   content    the bytes changed
#   mode       the mode changed
#   mtime      the contents' clock moved
#   ctime      ONLY the inode's clock moved
#   NOFIELD    the file is gone, or either stamp is unreadable
#
# WHY ctime IS A FIELD, AND WHY IT IS THE ONE THAT MATTERS HERE. Measured in
# this worktree on 2026-10-09: `chmod 0600` on a file that is ALREADY 0600
# leaves the bytes and mtime byte-identical and moves ctime every single time
# -- three chmods, one mtime, three different ctimes. So the obvious pair to
# watch, content and mtime, CANNOT GO RED for an unconditional chmod of an
# already-private file, which is exactly the needless write into a user's own
# config that this is here to catch. ctime is the only clock that sees it.
# Rule 14: a check that cannot go red for the failure it guards is not a check.
qa_file_untouched() {
  local p=${1-} want=${2-} now ns nm nmt nct ws wm wmt wct
  now=$(qa_file_stamp "$p")
  if [[ $now == "$QA_NO_FIELD" || -z $want || $want == "$QA_NO_FIELD" ]]; then
    printf '%s\n' "$QA_NO_FIELD"
    return 2
  fi
  # Four fields, or the comparison below would silently compare nothing.
  if [[ $want != *' '*' '*' '* ]]; then
    printf '%s\n' "$QA_NO_FIELD"
    return 2
  fi
  if [[ $now == "$want" ]]; then printf 'untouched\n'; return 0; fi
  read -r ns nm nmt nct <<<"$now"
  read -r ws wm wmt wct <<<"$want"
  if [[ $ns != "$ws" ]];   then printf 'content\n'; return 1; fi
  if [[ $nm != "$wm" ]];   then printf 'mode\n';    return 1; fi
  if [[ $nmt != "$wmt" ]]; then printf 'mtime\n';   return 1; fi
  # Named rather than left as a fallthrough: the four fields are compared one
  # by one so that a FIFTH field added here later cannot be read as a ctime
  # move, which is the only difference this line is entitled to claim.
  if [[ $nct != "$wct" ]]; then printf 'ctime\n';   return 1; fi
  printf '%s\n' "$QA_NO_FIELD"
  return 2
}

# ------------------------------------------------------------ harness home
#
# F-HARNESS-20. The harness replaced XDG_CACHE_HOME, XDG_STATE_HOME,
# XDG_RUNTIME_DIR and XDG_CONFIG_HOME and left HOME real. That was a safety
# hole from the day the D-SINK-18 repair made the helper derive the host's
# settings file from $HOME (host_config_path(), mirroring the host's own
# shell.qml, which reads `home + "/.config/omarchy/shell.json"`), because the
# service runs `config shield` at EVERY start: every harness run, from every
# lane, aimed a chmod at the developer's live ~/.config/omarchy/shell.json.
# It changed nothing on the machine it was found on only because that file
# was already 0600.
#
# The ruling: the fix lives in the HARNESS, never in shipped code. No
# override flag, no variable the helper or the service reads, no path
# argument -- the helper takes its home from $HOME exactly as the host does,
# so the harness gives every process it starts a HOME of its own.
#
# qa_harness_home <scratch>
#   Exports, for this shell and everything it starts:
#     HOME             <scratch>/home
#     XDG_CONFIG_HOME  <scratch>/home/.config   (agrees with $HOME/.config,
#                      as on an ordinary machine -- the host and the helper
#                      read $HOME/.config, fontconfig and mpv read this)
#     XDG_DATA_HOME    <scratch>/home/.local/share
#     XDG_CACHE_HOME   <scratch>/cache          (the harness's existing layout)
#     XDG_STATE_HOME   <scratch>/state
#   and UNSETS the per-user location overrides that name a path inside the
#   real home, because a scratch HOME does nothing about a variable that
#   bypasses it: MPV_HOME (mpv's whole config directory) and XCOMPOSEFILE
#   (the compose table the shell's keyboard input reads). Either one set
#   somewhere ELSE -- tls-scenario.sh points MPV_HOME at its own work
#   directory on purpose -- is left alone.
#   XDG_RUNTIME_DIR and WAYLAND_DISPLAY are NOT touched here: a scenario
#   driver keeps the real runtime directory (its own SCRATCH default and
#   run.sh's are both derived from it), and run.sh's harness_env moves the
#   runtime directory for the processes IT starts.
#   PATH is inherited unchanged and that is deliberate: it is a search path
#   for programs that are executed, never written (on the machine this was
#   written on, node resolves into a version manager under the real home).
#
#   OMARCHY_IPTV_HARNESS_REAL_HOME records the home this replaced, the first
#   time only, so a run.sh started by a driver that already isolated itself
#   still knows where the real one was. It is read by THIS FILE and run.sh
#   (the theme copy, the unset rule above) and by nothing the plugin ships.
#
#   Exports and nothing else: it creates no directory, because the gate runs
#   the check-tree halves of scenarios that call it and a gate step may leave
#   nothing behind. run.sh's prepare_root makes <scratch>/home (0700) before
#   anything that could write into it starts; until then a HOME that does not
#   exist is a HOME nothing can write through.
#     0  exported
#     2  refused, nothing exported: <scratch> is not absolute
qa_harness_home() {
  local scratch=${1-} real var val
  if [[ $scratch != /* ]]; then
    echo "qa_harness_home: the scratch directory must be absolute, got '${scratch}'" >&2
    return 2
  fi
  scratch=${scratch%/}
  real=$(qa_harness_real_home "$scratch")
  # qa_harness_real_home already prefers an existing record, so this keeps
  # the FIRST home through any number of nested calls.
  export OMARCHY_IPTV_HARNESS_REAL_HOME="$real"
  export HOME="$scratch/home"
  export XDG_CONFIG_HOME="$scratch/home/.config"
  export XDG_DATA_HOME="$scratch/home/.local/share"
  export XDG_CACHE_HOME="$scratch/cache"
  export XDG_STATE_HOME="$scratch/state"
  for var in MPV_HOME XCOMPOSEFILE; do
    val=${!var-}
    [[ -n $val ]] || continue
    if [[ -n $real && ( $val == "$real" || $val == "$real"/* ) ]]; then
      unset "$var"
    fi
  done
  return 0
}

# qa_harness_real_home <scratch>: the home qa_harness_home replaces, on one
# line. The recorded one when a caller already isolated itself; otherwise
# $HOME, unless $HOME is already inside <scratch> (then the password
# database's). May print "" when nothing names one; the callers treat that
# as "nothing to copy, nothing to compare against".
qa_harness_real_home() {
  local scratch=${1%/} h=${OMARCHY_IPTV_HARNESS_REAL_HOME:-}
  if [[ -z $h ]]; then
    h=${HOME:-}
    if [[ -z $h || $h != /* || $h == "$scratch" || $h == "$scratch"/* ]]; then
      h=$(getent passwd "$(id -u)" 2>/dev/null | cut -d: -f6)
    fi
  fi
  printf '%s\n' "${h%/}"
}

# ---------------------------------------------------------- harness target

# qa_harness_target <runtime-dir>
#   The display scripts/dev-harness/run.sh drives, as ONE absolute socket
#   path: WAYLAND_DISPLAY (wayland-1 when it is unset or empty) as it is
#   when it is a path, else joined to <runtime-dir> (run.sh's REAL_RUNTIME,
#   the caller's XDG_RUNTIME_DIR or /run/user/<uid>). Printed on stdout;
#   status 1 when the display is a name and <runtime-dir> is not absolute.
#   F-HARNESS-148 (2026-12-05, the lead's call Y2 under the owner's standing
#   authority of 2026-11-09): every guard and every tool in run.sh asks this
#   function for the display and none repeats the expression: harness_env's
#   export, the lock guard and the focus guard ask it, and key's primer and
#   wtype and shot's grim are handed it as WAYLAND_DISPLAY (shot's hyprctl,
#   which reads no display, the instance it is: qa_desk_instance). Until
#   then `key` judged `${WAYLAND_DISPLAY:-wayland-1}` under REAL_RUNTIME and
#   then exec'd wtype with the caller's own environment, and `shot` ran grim
#   the same way, so libwayland connected each where its own order leads:
#   WAYLAND_SOCKET's descriptor when that is set, wayland-0 when
#   WAYLAND_DISPLAY is unset, and nothing when XDG_RUNTIME_DIR is unset.
#   libwayland takes an absolute
#   WAYLAND_DISPLAY as it is and needs no XDG_RUNTIME_DIR beside it (READ in
#   its documented order; RAN as harness_env's export in every caged run).
#   In qa-lib.sh, not run.sh, because the tests that drive harness_env take
#   it out of run.sh alone and source this file.
qa_harness_target() {
  local wl=${WAYLAND_DISPLAY:-wayland-1} rt=${1-}
  if [[ $wl == /* ]]; then
    printf '%s\n' "$wl"
    return 0
  fi
  printf '%s\n' "$rt/$wl"
  [[ $rt == /* ]]
}

# qa_target_nested <wayland-display> <real-runtime-dir>
#   Is the compositor a harness is pointed at NESTED -- anything other than
#   the session's own Hyprland? F-HARNESS-47 and -48 (2026-10-26). One
#   definition, read by run.sh's harness_env (what the processes it starts
#   may inherit) and by qa_key_skippable (whether a refused key is the
#   display's doing), so the two cannot disagree about where the harness is.
#     1  the session's own: HYPRLAND_INSTANCE_SIGNATURE names an instance
#        whose lock file ($rt/hypr/<sig>/hyprland.lock, 0644, written by
#        Hyprland: pid on line 1, its Wayland socket's name on line 2 --
#        read on 0.56.2) names the socket <wayland-display> resolves to, and
#        no wlroots variable says this process is a nested compositor's
#        child (a cage's child inherits WLR_BACKENDS / WLR_RENDERER from the
#        cage's own environment; no Hyprland session carries either).
#     0  anything else: nested, or not shown to be the session's own. That
#        includes no signature, a signature naming no instance, a lock that
#        cannot be read, and a target that is not the socket the lock names.
#   It reads one small file and connects to nothing.
#   [2026-12-05, F-HARNESS-145: no judge of the desk asks this bare any
#   more. Asked once, under the caller's runtime folder and signature, it
#   read a dropped signature, an absolute path or a link to the desk's socket
#   under a scratch runtime folder, and a stray WLR_ variable as nested, so
#   every judge now asks qa_desk_verdict below, which asks this predicate
#   the four ways the a11y probe's guard learned to (F-HARNESS-143).]
qa_target_nested() {
  local wl=${1-} rt=${2-} sig=${HYPRLAND_INSTANCE_SIGNATURE:-} lock sock a b
  [[ -n ${WLR_BACKENDS:-}${WLR_RENDERER:-} ]] && return 0
  [[ -n $wl && $rt == /* && $sig =~ ^[A-Za-z0-9_]+$ ]] || return 0
  lock="$rt/hypr/$sig/hyprland.lock"
  [[ -f $lock && -r $lock ]] || return 0
  sock=$(sed -n '2{p;q}' "$lock" 2>/dev/null)
  [[ $sock =~ ^[A-Za-z0-9._/-]+$ ]] || return 0
  [[ $sock == /* ]] || sock="$rt/$sock"
  [[ $wl == /* ]] || wl="$rt/$wl"
  a=$(realpath -m -- "$wl" 2>/dev/null) b=$(realpath -m -- "$sock" 2>/dev/null)
  [[ -n $a && $a == "$b" ]] && return 1
  return 0
}

# qa_desk_verdict <wayland-display> <runtime-dir>
#   May the compositor a harness is pointed at be the DESK -- the session's
#   own Hyprland? F-HARNESS-145 (2026-12-05): ONE form, for every judge of
#   the desk in the harness. It asks exactly what scripts/a11y-probe.sh's
#   guard asked after five reviews (F-HARNESS-143, docs/QA-RESULTS.md
#   "D-A11Y-13 and D-A11Y-16"); the probe's guard is now a caller of it.
#   Until this day each judge asked qa_target_nested once, under the
#   caller's runtime folder and signature, and so read four mistaken calls
#   as nested: a dropped HYPRLAND_INSTANCE_SIGNATURE, an absolute path or a
#   link to the desk's socket under a scratch runtime folder, and a stray
#   WLR_BACKENDS or WLR_RENDERER. The worst was qa_screen_locked, which
#   answered "not locked" on that answer before it asked the host.
#
#   <wayland-display>  the display the caller's clients will connect to, as
#       WAYLAND_DISPLAY names it: a name, or an absolute path. A caller that
#       hands its clients WAYLAND_DISPLAY unchanged passes
#       "${WAYLAND_DISPLAY-wayland-0}" (libwayland's default), so a set and
#       empty one arrives empty; the harness passes the target it exports
#       ("${WAYLAND_DISPLAY:-wayland-1}", run.sh's harness_env).
#       [2026-12-05, F-HARNESS-148: run.sh passes qa_harness_target's
#       absolute path, the same display made absolute.]
#   <runtime-dir>  the folder a name is joined to: the caller's
#       XDG_RUNTIME_DIR, or REAL_RUNTIME, which the harness reads from it.
#
#   Its answer is its status, and its reason one line on stdout:
#     0  nothing printed: no question shows the target to be the session's
#        own. Off the desk, or not shown to be on it (what stays open, below).
#     1  a question shows the target is the session's own compositor.
#     2  it cannot judge, and refuses outright: WAYLAND_SOCKET set (empty
#        included: libwayland takes the descriptor it names before
#        WAYLAND_DISPLAY, and no file names where a descriptor leads); an
#        empty <wayland-display> (libwayland takes a set and empty
#        WAYLAND_DISPLAY as the name "", not wayland-0); realpath, sed or id
#        missing; an `id` that names no uid; a <wayland-display> that is a
#        name while <runtime-dir> is empty or not absolute (libwayland
#        connects to a name nowhere else).
#   A caller acts as off the desk ONLY on 0 (qa_off_desk, below): 1 and 2
#   take the branch the caller takes for the desk.
#   [2026-12-05, F-HARNESS-148: a third argument, `instance`, changes what a
#   1 prints and nothing else: the signature and runtime folder of the
#   instance the first answering question found, in place of the reason
#   (qa_desk_instance, below).]
#
#   The questions, each of the one predicate, qa_target_nested, about the
#   ABSOLUTE target (<wayland-display>, joined to <runtime-dir> when it is a
#   name; /run/user/<uid> stands in for a runtime folder that is not
#   absolute beside an absolute display):
#     (i)   under <runtime-dir>, with the caller's signature;
#     (ii)  under /run/user/<uid>, with the caller's signature;
#     (iii) under /run/user/<uid>, with each instance folder there
#           (hypr/<sig>/) as the signature;
#     (iv)  under the folder the RESOLVED target sits in (`realpath -m`, its
#           parent), with each instance folder there.
#   Any answer "the session's own" is the desk. <uid> is the process's own,
#   read with `id -u`, never bash's $UID, which bash takes from the
#   environment when it is there (an exported UID moved (ii) and (iii) to an
#   empty folder). (iv) asks no uid, so an `id` that lies, fakeroot or a
#   user namespace cannot move it off the desk's runtime folder; (ii) and
#   (iii) are a belt on this machine, answering alone only for a desk whose
#   socket sits outside its own runtime folder, which no test can build
#   without writing under /run/user. [The lead's settle, 2026-12-05, on the
#   code recheck: (i) is a belt too. It answers alone only where the lock
#   names an absolute socket, or the desk's own socket path is itself a
#   symlink elsewhere, and Hyprland does neither; dropping it leaves every
#   test green. (iv) is the one question load-bearing in every environment
#   the suite builds.] The predicate resolves symlinks
#   (realpath), so a link to the desk's socket is the desk's socket.
#   Every question is asked with WLR_BACKENDS and WLR_RENDERER unset: the
#   predicate reads either as "a cage's child", and a stray one in the
#   desk's environment passed the desk. The question is whether the SOCKET
#   is the desk's; a cage's child is off the desk because no Hyprland lock
#   in the folders asked names its socket (a stale lock that names it reads
#   as the desk, which fails closed). Globbing is put back first (`set +f`,
#   failglob and nullglob off), because bash takes SHELLOPTS and BASHOPTS
#   from its environment: an inherited noglob listed no instance folder and
#   passed the desk, an inherited failglob read a cage's child as the desk.
#   An inherited GLOBIGNORE is no lever: bash imports its value and does not
#   apply it (measured 2026-12-05, bash 5.3.20). The body runs in a
#   subshell, so none of this reaches the caller: its options and its
#   wlroots variables are its own after the call.
#
#   What stays open, stated, for every caller: a path to the desk's socket
#   that realpath cannot see through -- a hard link, a bind mount, a
#   /proc/<pid>/root path into another mount namespace -- and a desk
#   compositor that is not Hyprland and writes no hyprland.lock; and the
#   predicate's own answers when it cannot tell -- an unreadable lock, a
#   lock whose socket line falls outside [A-Za-z0-9._/-], an instance folder
#   whose name falls outside [A-Za-z0-9_] -- all of which read as off the
#   desk. None of the predicate's holds on this machine, and no mistaken
#   environment makes one hold, because (ii), (iii) and (iv) read the real
#   lock. A caller who replaces a tool or library this runs (bash, realpath,
#   sed, id, or code loaded with LD_PRELOAD), or runs code in the caller's
#   shell (an exported bash function, BASH_ENV, a PS4 that expands a command
#   under an inherited xtrace, an inherited BASH_SOURCE beside a planted
#   qa-lib.sh), can make it answer what it likes: a deliberate act, not a
#   mistaken call, and out of its scope. [The lead's settle, 2026-12-05: so
#   is a realpath that is present but cannot do `-m` (busybox's, or one that
#   fails). Every question then reads as off the desk, because the
#   predicate takes an empty resolution as nested. Measured by the code
#   recheck of 5ed4e05 with a stand-in realpath first on PATH: 0, and
#   qa_screen_locked did not ask the host. coreutils' realpath is this
#   machine's; the form refuses a MISSING one, not a broken one.]
#   tests/test_desk_judges.py drives it
#   alone, and every judge that asks it, with no compositor, Qt, player,
#   wtype, grim or hyprctl in reach.
qa_desk_verdict() (
  qd_wl=${1-} qd_rt=${2-}
  set +f
  shopt -u failglob nullglob
  unset WLR_BACKENDS WLR_RENDERER
  if [[ -v WAYLAND_SOCKET ]]; then
    printf '%s\n' "WAYLAND_SOCKET (${WAYLAND_SOCKET}) is set, and libwayland takes it before WAYLAND_DISPLAY: an inherited connection whose compositor cannot be judged, or, empty, none at all"
    exit 2
  fi
  if [[ -z $qd_wl ]]; then
    printf '%s\n' "the display is empty (WAYLAND_DISPLAY set and empty), which libwayland takes as the name \"\" rather than wayland-0, so no client connects, and a Qt client aborts, which outside a debugger is a core dump and a crash card"
    exit 2
  fi
  if ! command -v realpath >/dev/null 2>&1 || ! command -v sed >/dev/null 2>&1 \
     || ! command -v id >/dev/null 2>&1; then
    printf '%s\n' "cannot judge where $qd_wl leads without realpath, sed and id on PATH"
    exit 2
  fi
  qd_uid=$(id -u 2>/dev/null)
  if [[ ! $qd_uid =~ ^[0-9]+$ ]]; then
    printf '%s\n' "cannot read its own uid, so cannot find the session's runtime folder to judge where $qd_wl leads"
    exit 2
  fi
  qd_real=/run/user/$qd_uid
  if [[ $qd_wl != /* && $qd_rt != /* ]]; then
    printf '%s\n' "$qd_wl is a name and the runtime folder (XDG_RUNTIME_DIR) is unset or not absolute, so libwayland will not connect to it, and a Qt client aborts, which outside a debugger is a core dump and a crash card"
    exit 2
  fi
  [[ $qd_rt == /* ]] || qd_rt=$qd_real
  qd_target=$qd_wl
  [[ $qd_target == /* ]] || qd_target="$qd_rt/$qd_target"
  qd_own=0 qd_isig= qd_irt=
  # qd_hit <signature> <runtime-folder>: a question answered "the session's
  # own"; the first one's instance is kept for qa_desk_instance.
  qd_hit() { (( qd_own )) || { qd_isig=$1 qd_irt=$2; }; qd_own=1; }
  qa_target_nested "$qd_target" "$qd_rt" || qd_hit "${HYPRLAND_INSTANCE_SIGNATURE-}" "$qd_rt"
  qa_target_nested "$qd_target" "$qd_real" || qd_hit "${HYPRLAND_INSTANCE_SIGNATURE-}" "$qd_real"
  for qd_d in "$qd_real"/hypr/*/; do
    [[ -d $qd_d ]] || continue
    qd_s=${qd_d%/}; qd_s=${qd_s##*/}
    HYPRLAND_INSTANCE_SIGNATURE=$qd_s qa_target_nested "$qd_target" "$qd_real" || qd_hit "$qd_s" "$qd_real"
  done
  qd_tdir=$(realpath -m -- "$qd_target" 2>/dev/null) && qd_tdir=${qd_tdir%/*} || qd_tdir=
  if [[ -n $qd_tdir ]]; then
    for qd_d in "$qd_tdir"/hypr/*/; do
      [[ -d $qd_d ]] || continue
      qd_s=${qd_d%/}; qd_s=${qd_s##*/}
      HYPRLAND_INSTANCE_SIGNATURE=$qd_s qa_target_nested "$qd_target" "$qd_tdir" || qd_hit "$qd_s" "$qd_tdir"
    done
  fi
  if (( qd_own )); then
    if [[ ${3-} == instance ]]; then
      printf '%s\n%s\n' "$qd_isig" "$qd_irt"
    else
      printf '%s\n' "$qd_wl ($qd_target) is the session's own compositor"
    fi
    exit 1
  fi
  exit 0
)

# qa_desk_instance <wayland-display> <runtime-dir>
#   WHICH Hyprland instance qa_desk_verdict found the target to be: its
#   status, with, on 1, two things on stdout in place of the reason -- the
#   instance's signature on the first line (a word of [A-Za-z0-9_], which
#   the predicate requires) and, from the second line on, the runtime folder
#   whose hypr/<signature>/hyprland.lock names the target -- for the first
#   question that answered, in the questions' order. On 0 nothing is
#   printed; on 2 the reason, as qa_desk_verdict prints it.
#   F-HARNESS-148 (2026-12-05): run.sh `shot` names the focused monitor of
#   the desk with hyprctl, and hyprctl reads no Wayland display: it connects
#   to $XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/.socket.sock (or
#   the instance `--instance` names), /run/user/<uid> standing in for an
#   unset XDG_RUNTIME_DIR (READ in hyprctl 0.56.2's own strings and help).
#   So the caller's own signature asked whatever instance that names, or
#   none when it was dropped, beside a capture of the display the guards
#   judged. `shot` hands hyprctl this instance instead.
qa_desk_instance() { qa_desk_verdict "${1-}" "${2-}" instance; }

# qa_off_desk <wayland-display> <runtime-dir>
#   True only when qa_desk_verdict answers 0: no question shows the target
#   to be the session's own and nothing was refused. Prints nothing. The
#   one-line form every judge of the desk asks (F-HARNESS-145).
qa_off_desk() { qa_desk_verdict "$@" >/dev/null; }

# qa_screen_locked <wayland-display> <real-runtime-dir>
#   Is the screen a keystroke would land on LOCKED? F-HARNESS-85 (2026-11-16).
#   The guard used to be `pgrep -x hyprlock` alone, in run.sh and copied into
#   five scenarios, and on Omarchy 4 it could never fire: hyprlock is gone and
#   the shell locks the session itself, with an editable password field. One
#   definition now, so the next host change is answered once.
#     0  locked: hyprlock is running, or the target is the session's own
#        Hyprland and the host's own query says a session lock is held.
#     1  not locked: neither of those, on a host whose answer can be read; or
#        the target is nested (qa_target_nested), where the desk's lock takes
#        no key from a harness and only hyprlock is asked.
#        [2026-12-05, F-HARNESS-145: "nested" is qa_off_desk's answer now,
#        true only when qa_desk_verdict shows the target off the desk. Its
#        bare predicate read a dropped signature, an absolute path or a link
#        to the desk's socket under a scratch runtime folder, and a stray
#        WLR_ variable as nested and answered 1 here without asking the
#        host, so qa_unlocked let a scenario type whatever the lock said.
#        The desk, and anything the shared form refuses to judge, now fall
#        through to the host's query below, as the desk always did.]
#     2  cannot tell: the target is the session's own and the host's query is
#        absent on a host with no hyprlock either, or it answered anything but
#        0 or 1 (its own 2, "undetermined", included), or it did not answer
#        within 5 s. A caller treats 2 as locked: a guard that reads "I could
#        not ask" as "unlocked" is the defect this replaces.
#        [2026-12-05, Y10 below: and a target qa_desk_verdict will not judge
#        (its 2), without asking the host.]
#   The host's query is `omarchy-hyprland-session-locked` (Omarchy 4: exit 0
#   locked, 1 unlocked, 2 undetermined; it reads `hyprctl -j monitors` and
#   writes nothing), found on PATH or under ${OMARCHY_PATH:-/usr/share/omarchy}.
#   `-x` on the pgrep is load-bearing: `-f` matched an ancestor shell whose
#   command line held the word and refused every key with nothing locked.
#   [2026-12-05, the lead's settle of F-HARNESS-148 (call Y10, under the
#   owner's standing authority of 2026-11-09), on the code recheck's
#   finding: the host's query is `hyprctl -j monitors`, and hyprctl reads no
#   Wayland display -- it asks the instance $XDG_RUNTIME_DIR and
#   $HYPRLAND_INSTANCE_SIGNATURE name (READ in the query and in hyprctl
#   0.56.2's strings). It ran with the caller's own, so with two Hyprland
#   instances of this uid and the caller's signature naming the unlocked
#   one, a guard that judged the locked one read "unlocked". The query is
#   now handed the instance qa_desk_instance found the target to be, as
#   run.sh `shot` hands its hyprctl. And what the shared form will not judge
#   (its 2) is "cannot tell" (2) here, asking nothing: there is no instance
#   to hand, and until now it asked the host with the caller's own, which is
#   this defect again. F-HARNESS-145's contract said such a target asks the
#   host; this replaces that half of it.]
qa_screen_locked() {
  local wl=${1-} rt=${2-} q rc inst irc=0 isig irt
  pgrep -x hyprlock >/dev/null 2>&1 && return 0
  inst=$(qa_desk_instance "$wl" "$rt") || irc=$?
  case $irc in
    0) return 1 ;;
    1) ;;
    *) return 2 ;;
  esac
  isig=${inst%%$'\n'*} irt=${inst#*$'\n'}
  q=$(command -v omarchy-hyprland-session-locked 2>/dev/null) \
    || q="${OMARCHY_PATH:-/usr/share/omarchy}/bin/omarchy-hyprland-session-locked"
  if [[ ! -x $q ]]; then
    command -v hyprlock >/dev/null 2>&1 && return 1
    return 2
  fi
  env -u WAYLAND_SOCKET XDG_RUNTIME_DIR="$irt" HYPRLAND_INSTANCE_SIGNATURE="$isig" \
    timeout 5 "$q" >/dev/null 2>&1; rc=$?
  case $rc in
    0) return 0 ;;
    1) return 1 ;;
    *) return 2 ;;
  esac
}

# qa_unlocked <wayland-display> <real-runtime-dir>
#   True only when qa_screen_locked says "not locked" (its 1). Locked and
#   cannot-tell are both false, so a scenario's own refusal is one line:
#     qa_unlocked "${WAYLAND_DISPLAY:-wayland-1}" "$REAL_RUNTIME" || { ...; exit 2; }
qa_unlocked() {
  local rc=0
  qa_screen_locked "$@" || rc=$?
  (( rc == 1 ))
}

# ------------------------------------------------------- offscreen Qt steps

# qa_display_reachable
# F-HARNESS-105 (2026-11-18). An offscreen Qt step still loads the platform
# theme QT_QPA_PLATFORMTHEME names, and the Omarchy session sets it to gtk3
# (/usr/share/omarchy/default/hypr/envs.lua). That theme runs gtk_init, and
# GTK, finding no display, exits the whole process with status 1 before any
# QML runs (measured 2026-11-09 on qt6-base 6.12.0-3: rc 1 in 3 of 3 for qml
# and for qmltestrunner with the variable, rc 0 in 3 of 3 without). So the
# gate's offscreen steps, run headless the way a caged lane must run them,
# went red with nothing wrong in the tree. A step asks this and drops the
# theme only when no display is reachable; with one reachable it keeps the
# theme and loads exactly what it always loaded, so a run on the desk is
# unchanged.
#     0  a display GTK could open is reachable, or this cannot tell
#     1  none is
# Reachable, in the order libwayland and Xlib look:
#   - WAYLAND_SOCKET is set (a connected descriptor was handed down);
#   - the socket WAYLAND_DISPLAY names, or wayland-0 when it is unset or
#     empty, exists: an absolute name as it is, a relative one under
#     XDG_RUNTIME_DIR (libwayland opens a relative name nowhere else);
#   - DISPLAY names a local X display (":N" or ":N.S") whose socket exists
#     under QA_X11_SOCKET_DIR (default /tmp/.X11-unix, the tests' lever);
#   - DISPLAY names anything else (a host form this cannot judge): read as
#     reachable, so the step behaves as it did before this function.
qa_display_reachable() {
  local wl=${WAYLAND_DISPLAY:-wayland-0} xdir=${QA_X11_SOCKET_DIR:-/tmp/.X11-unix}
  [[ -n ${WAYLAND_SOCKET:-} ]] && return 0
  if [[ $wl == /* ]]; then
    [[ -S $wl ]] && return 0
  elif [[ -n ${XDG_RUNTIME_DIR:-} && -S $XDG_RUNTIME_DIR/$wl ]]; then
    return 0
  fi
  [[ -z ${DISPLAY:-} ]] && return 1
  if [[ $DISPLAY =~ ^:([0-9]+)(\.[0-9]+)?$ ]]; then
    [[ -S $xdir/X${BASH_REMATCH[1]} ]] && return 0
    return 1
  fi
  return 0
}

# ------------------------------------------------------ AF_UNIX socket paths

# F-HARNESS-104 (2026-11-09). Between 19:29 on 2026-11-08 and 03:15 the next
# morning four nested cage runs ABORTED (SIGABRT in wl_display_destroy, during
# cage's start-up cleanup), each leaving a core under
# /var/lib/systemd/coredump and a journal entry, from which the host's crash
# watcher draws a card on the owner's desktop whatever the core limit says
# (F-HARNESS-45). All four were `cage -- <tmp>/omarchy-iptv-clip.*/child.sh`,
# the clip preflight scripts/check.sh runs. The cause, found by the lanes that
# hit it: cage makes its Wayland socket under the caller's XDG_RUNTIME_DIR,
# and scratch runtime directories of 113 to 123 bytes (the four entries'
# COREDUMP_ENVIRON: 123, 114, 113 and 122), each past sun_path's 108 on its
# own, left that path no room. With a short one the same preflight passed 7
# of 7.
#
# Read, not measured (nothing here starts cage with a long path, and nothing
# may): libwayland 1.26's wl_display_add_socket_auto tries wayland-0 upwards
# to wayland-32 and refuses a path that does not fit, NUL included, in 108
# bytes ("socket path ... plus null terminator exceeds 108 bytes" and
# "XDG_RUNTIME_DIR is invalid or not set in the environment" are both in the
# installed library's strings), and cage 0.3.1 answers the NULL with `goto
# end`, whose cleanup calls wl_display_destroy (cage.c at v0.3.1). So an empty
# or relative XDG_RUNTIME_DIR, which libwayland refuses, one that is not a
# directory this user can write, and one too long for the socket all end in
# the same abort. An UNSET one does not reach libwayland: cage 0.3.1 checks
# getenv("XDG_RUNTIME_DIR") before it creates a display, logs "XDG_RUNTIME_DIR
# is not set in the environment" (in the installed binary's strings too) and
# returns 1 -- no display, no cleanup, no abort, no card. [The review of
# cce5548: this said an unset one aborted the same way.] It is refused here
# all the same, and on purpose: such a cage measures nothing, and before this
# guard the clip preflight waited 10 s for its display and answered 77, which
# CLIP_PREFLIGHT_SKIP_OK accepts. A skip is for a machine that cannot run the
# check; a caller's environment without a runtime directory is fixed by giving
# it one (every login session has one), as a long one is, so it gets the same
# exit 2 and the same one line, never a skip a lever set for another reason
# would silence.
#
# The longest name each socket-maker can put in its directory, written out at
# full length, so a suffix's length IS the bytes it adds:
QA_SUN_PATH_ROOM=108
#   cage (libwayland): wayland-0 .. wayland-32, so two digits.
QA_SOCK_CAGE=/wayland-NN
#   quickshell's IPC socket: by-id/<instance id>/ipc.sock under
#   $XDG_RUNTIME_DIR/quickshell (src/core/paths.cpp), the id base36(pid) and
#   base36(launch seconds) (src/launch/launch.cpp): at most 5 characters for a
#   pid under the kernel's 4,194,304 ceiling and 6 for the seconds until
#   2038-12-24, 11 in all.
QA_SOCK_QUICKSHELL=/quickshell/by-id/XXXXXXXXXXX/ipc.sock
#   the helper's player socket, default_socket_path (bin/helper/01-core.py).
QA_SOCK_PLAYER=/omarchy-iptv/mpv.sock
#   dbus-daemon 1.16's `unix:dir=` listener: "dbus-" and 10 random characters
#   (dbus-server-socket.c), and dbus refuses a path over its own
#   _DBUS_MAX_SUN_PATH_LENGTH of 99 bytes ("Socket name too long"), so 100
#   with the NUL, not 108.
QA_SOCK_DBUS=/dbus-XXXXXXXXXX
QA_DBUS_ROOM=100

# qa_sock_fits <who> <label> <dir> </suffix> [<room>]
#   Will the socket <who> makes at <dir><suffix> fit, NUL included, in <room>
#   bytes (default QA_SUN_PATH_ROOM)? <suffix> is everything the socket's
#   maker and the caller add below <dir>, at full length: a QA_SOCK_* name,
#   or one behind a path of the caller's own ("/runtime$QA_SOCK_QUICKSHELL").
#   <label> is what the caller can change (a variable's name), and it is what
#   the refusal names. Bytes, never characters: the locale is C for
#   the count, because sun_path holds bytes and a UTF-8 name holds more of
#   them than it has characters.
#     0  it fits
#     1  it does not, or <dir> is empty: ONE line on stderr, beginning
#        "REFUSING to start <who>:", naming <label>, the bytes and the limit
#     2  usage
#   A refusal is a reason to start nothing, never a SKIP: a caller exits 2,
#   which no *_SKIP_OK in scripts/check.sh can accept.
qa_sock_fits() {
  local who=${1-} label=${2-} dir=${3-} suffix=${4-} room=${5:-$QA_SUN_PATH_ROOM} need
  if [[ -z $who || -z $label || $suffix != /* || ! $room =~ ^[1-9][0-9]*$ ]]; then
    echo "qa_sock_fits: usage: qa_sock_fits <who> <label> <dir> </suffix> [<room>]" >&2
    return 2
  fi
  if [[ -z $dir ]]; then
    printf 'REFUSING to start %s: %s is empty, so %s has no directory to make its socket in (F-HARNESS-104)\n' \
      "$who" "$label" "$who" >&2
    return 1
  fi
  local LC_ALL=C
  need=$(( ${#dir} + ${#suffix} + 1 ))
  if (( need > room )); then
    printf 'REFUSING to start %s: %s is %d bytes (%s), so the socket $%s%s needs %d bytes with its NUL, past the %d-byte limit, and %s could not make it (F-HARNESS-104); give %s at most %d bytes\n' \
      "$who" "$label" "${#dir}" "$dir" "$label" "$suffix" "$need" "$room" "$who" "$label" "$(( room - ${#suffix} - 1 ))" >&2
    return 1
  fi
  return 0
}

# qa_cage_runtime_fits
#   May a nested cage start in this environment? Asked by EVERY script under
#   scripts/ that starts cage, above the cage line and above whatever the
#   script would start first (the scenarios do it with their other refusals,
#   above the transcript), and by private-bus.sh for the command it runs,
#   which on every documented use is or starts a cage (CLAUDE.md, parallel
#   6b). The environment is the one cage will inherit: none of those scripts
#   assigns XDG_RUNTIME_DIR between the call and the cage line.
#     0  cage can make its socket: XDG_RUNTIME_DIR is absolute, a directory
#        this user can write, and short enough for $QA_SOCK_CAGE
#     1  refused: ONE line on stderr beginning "REFUSING to start cage:"
qa_cage_runtime_fits() {
  local rt=${XDG_RUNTIME_DIR-}
  if [[ -z ${XDG_RUNTIME_DIR+set} ]]; then
    printf 'REFUSING to start cage: XDG_RUNTIME_DIR is unset, so cage would exit 1 before it makes a display (no abort) and measure nothing (F-HARNESS-104); give it a directory of at most 96 bytes\n' >&2
    return 1
  fi
  if [[ $rt != /* ]]; then
    if [[ -z $rt ]]; then rt="empty"; else rt="not absolute ($rt)"; fi
    printf 'REFUSING to start cage: XDG_RUNTIME_DIR is %s, so libwayland makes no socket and cage aborts (F-HARNESS-104)\n' "$rt" >&2
    return 1
  fi
  if [[ ! -d $rt || ! -w $rt ]]; then
    printf 'REFUSING to start cage: XDG_RUNTIME_DIR (%s) is not a directory this user can write, so cage could make no socket there and would abort (F-HARNESS-104)\n' "$rt" >&2
    return 1
  fi
  qa_sock_fits cage XDG_RUNTIME_DIR "$rt" "$QA_SOCK_CAGE"
}

# ------------------------------------------------------------ the nested cage
#
# F-HARNESS-114's open half (2026-12-05, the lead's call Y1 under the owner's
# standing authority of 2026-11-09). The caged scenarios -- clip-, key-,
# logo-, open- and rewind-scenario.sh and spikes/first-open/run.sh -- start a
# nested headless cage whose child writes the display cage gave it and its
# own pid, then sleeps under a bound; cage exits when its child does, so the
# teardown is "TERM the child" (SIGTERM to cage itself is ignored for 10 s
# and leaves a stale socket: docs/SPIKE-CAGE-HEADLESS.md). Five of the six
# TERMed that pid unchecked, and KILLed cage's own pid unchecked: the child
# REPORTED its pid (a file it wrote) and then exec'd `sleep`, whose command
# line named nothing of the run, so a child that had died and whose pid was
# reused handed the TERM to whatever held it then. rewind-scenario.sh had
# the fixed form; this pair is that form, lifted, and each script's own
# cage_start and cage_stop call it and keep their own extras (the SKIP and
# refusal wording, clip's held keyboard, rewind's qa_off_desk check,
# first-open's pid record, each one's verdict variable).
# [2026-12-05, F-HARNESS-149 (lane-h150, the lead's call Z1 under the
# owner's standing authority of 2026-11-09): the barconfig-window and
# codebehind-reload spikes call the pair too, from their `cage_start` and
# `stop_cage`, eight scripts in all.]
#
# qa_cage_up <work> <secs> <cage-bin>
#   Starts <cage-bin> (headless, pixman, no input devices, DISPLAY,
#   WAYLAND_DISPLAY and WAYLAND_SOCKET unset) under `timeout -k 5 <secs>+10`
#   over <work>/cage-child.sh, whose child writes <work>/display and
#   <work>/child.pid and then runs `sleep <secs>` AS <work>/cage-child
#   (`exec -a`), so every signal qa_cage_down sends goes through a pidfd
#   whose process still names this run (qa_signal_named). Sets the caller's
#   CAGE_PID (the pid bash handed it, `timeout`, whose command line names
#   <work>/cage-child.sh), NESTED (the display the child reports) and
#   CAGE_CHILD (the pid the child reports). Run it in the caller's own shell,
#   never in $(...): CAGE_PID must be the caller's child.
#     0  the child reported both within 10 s
#     1  it did not (the caller SKIPs; CAGE_PID is set, so qa_cage_down ends
#        what started)
#     2  refused, nothing started, the reason on stderr: an argument that is
#        unusable, or WAYLAND_SOCKET set -- the tools a scenario hands
#        WAYLAND_DISPLAY=$NESTED would connect to the descriptor it names
#        before the cage's display (libwayland's order; F-HARNESS-148's
#        sibling, found by this round's rule-15 search)
qa_cage_up() {
  local work=${1-} secs=${2-} bin=${3-} i
  CAGE_PID="" CAGE_CHILD="" NESTED=""
  if [[ $work != /* || ! -d $work || ! $secs =~ ^[1-9][0-9]{0,5}$ || -z $bin ]]; then
    printf 'REFUSING to start cage: qa_cage_up takes an absolute work folder, a bound in seconds and a cage\n' >&2
    return 2
  fi
  if [[ -v WAYLAND_SOCKET ]]; then
    printf 'REFUSING to start cage: WAYLAND_SOCKET is set (%s), and libwayland would connect every tool handed the cage'"'"'s display to the descriptor it names instead (F-HARNESS-148); unset it\n' "${WAYLAND_SOCKET:-empty}" >&2
    return 2
  fi
  rm -f "$work/display" "$work/child.pid"
  {
    printf '#!/bin/bash\n'
    printf 'echo "$WAYLAND_DISPLAY" >%q\n' "$work/display"
    printf 'echo $$ >%q\n' "$work/child.pid"
    printf 'exec -a %q sleep %d\n' "$work/cage-child" "$secs"
  } >"$work/cage-child.sh" || return 2
  chmod 0700 "$work/cage-child.sh" || return 2
  env -u WAYLAND_DISPLAY -u WAYLAND_SOCKET -u DISPLAY \
    WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1 \
    timeout -k 5 $((secs + 10)) "$bin" -- "$work/cage-child.sh" >"$work/cage.log" 2>&1 &
  CAGE_PID=$!
  for ((i = 0; i < 100; i++)); do [[ -s $work/display && -s $work/child.pid ]] && break; sleep 0.1; done
  NESTED=$(cat "$work/display" 2>/dev/null)
  CAGE_CHILD=$(cat "$work/child.pid" 2>/dev/null)
  [[ -n $NESTED && -n $CAGE_CHILD ]]
}

# qa_cage_down <work> <runtime-dir>
#   Ends what qa_cage_up started and judges it, in QA_CAGE_VERDICT: "gone"
#   when the child, cage and the nested socket are all gone within the
#   bound, else "left:" and what survived. Every signal goes through
#   qa_signal_named against <work>/cage-child, so a pid that does not name
#   this run is never signalled:
#   - the child: TERMed when a live process holds its pid. A pid that holds
#     no live process (or a zombie) is gone already, nothing to signal. One
#     that qa_signal_named will not signal -- it does not name the run (1),
#     or it went or could not be read or signalled (2), or the reported pid
#     is not a number -- is counted `left: child(...)`, never gone.
#     [2026-12-05, the lead's settle (Y11): "a live process" is one /proc
#     holds (qa_pid_present), another account's included, and a number past
#     the kernel's pid ceiling is counted as a non-number is.]
#   - cage's pid (CAGE_PID, `timeout`, the caller's own `$!`): waited on for
#     5 s; if it is still up it is counted `left: cage(...)` and KILLed
#     through qa_signal_named (its command line names <work>/cage-child.sh).
#   - the socket NESTED names under <runtime-dir> (a name) or as it is (a
#     path): waited 2 s, then counted `left: socket(...)`.
#   Clears CAGE_PID and CAGE_CHILD; NESTED stays (a caller's later lines
#   still name it). Run it in the caller's own shell: `wait` collects
#   CAGE_PID only there.
qa_cage_down() {
  local work=${1-} rt=${2-} i left="" rc sock
  QA_CAGE_VERDICT=""
  if [[ -n ${CAGE_CHILD:-} ]]; then
    # [2026-12-05, the lead's settle (Y11): a reported pid past the kernel's
    # ceiling (2^22) is "not signalled", as a non-number is; and whether a
    # process holds the pid is read off /proc, not `kill -0`, which fails for
    # another account's process (EPERM) and read it as gone. Such a pid now
    # reaches qa_signal_named, which refuses it (its command line names
    # nothing of the run), so it is counted left.]
    if [[ ! $CAGE_CHILD =~ ^[1-9][0-9]{0,6}$ || -z $work ]] || (( CAGE_CHILD > 4194304 )); then
      left="$left child($CAGE_CHILD: not signalled)"
    elif qa_pid_present "$CAGE_CHILD"; then
      rc=0; qa_signal_named TERM "$work/cage-child" "$CAGE_CHILD" || rc=$?
      case $rc in
        0) ;;
        1) left="$left child($CAGE_CHILD: does not name this run; not signalled)" ;;
        *) left="$left child($CAGE_CHILD: not signalled)" ;;
      esac
    fi
  fi
  if [[ -n ${CAGE_PID:-} ]]; then
    for ((i = 0; i < 50; i++)); do qa_pid_live "$CAGE_PID" || break; sleep 0.1; done
    if qa_pid_live "$CAGE_PID"; then
      left="$left cage($CAGE_PID)"
      [[ -n $work ]] && qa_signal_named KILL "$work/cage-child" "$CAGE_PID"
    fi
    wait "$CAGE_PID" 2>/dev/null
  fi
  CAGE_PID=""; CAGE_CHILD=""
  if [[ -n ${NESTED:-} ]]; then
    sock=$NESTED
    [[ $sock == /* ]] || sock="$rt/$sock"
    for ((i = 0; i < 20; i++)); do [[ -e $sock ]] || break; sleep 0.1; done
    [[ -e $sock ]] && left="$left socket($NESTED)"
  fi
  if [[ -z $left ]]; then QA_CAGE_VERDICT=gone; else QA_CAGE_VERDICT="left:$left"; fi
  return 0
}

# ------------------------------------------------------------ transcripts

# F-M3-1, half (b). One live run of m3-scenario.sh answered "17 passed, 14
# failed" and WHICH FOURTEEN IS UNKNOWN to this day: the run was backgrounded
# and its output piped through `tail -n 3` by the person running it, so the
# scenario's own evidence -- 31 PASS/FAIL lines naming every decision it had
# just observed -- existed only in a pipe that was then thrown away. The
# scenario was not at fault and no assertion was missing. The EVIDENCE was
# discarded downstream of it.
#
# The fix is that a scenario does not rely on anyone keeping its stdout. It
# writes a transcript, and it PRINTS where. Lifted out of
# rewind-scenario.sh, where it was one scenario's local habit, so that every
# scenario gets it by calling one function and none can forget it.
#
# THREE things here are load-bearing and all three were measured on
# 2026-10-06 (bash 5.3, GNU coreutils tee):
#
#   1. The file is created HERE, by us, before tee opens it, and chmod'd
#      0600. `tee` left to create the file itself uses its own umask: with
#      the usual 0022 the transcript lands at **0644, world-readable**
#      (measured: `exec > >(tee -a f); echo hello` leaves f at 644; the same
#      with `: >f; chmod 0600 f` first leaves it at 600). A scenario's stdout
#      can carry a playlist URL with provider credentials in it --
#      argv-scenario.sh deliberately drives one -- so rule 5 and rule 6 make
#      0600 in a 0700 directory the only acceptable landing place, and this
#      REFUSES rather than writing a transcript into a directory other users
#      can enter.
#
#   2. `-p`, and it is the flag on this line that actually matters. Without
#      it, `tee` exits when its OWN stdout breaks, and the transcript stops
#      at that line -- so `scenario | head -3` truncates the FILE as well as
#      the terminal, which is the exact failure this function exists to
#      prevent. Measured on this machine (GNU coreutils 9.11), a 20-line
#      producer at 0.05 s intervals under `| head -3`: plain `tee -a` left 3
#      of 22 lines in 3 of 3 runs and the scenario aborted at line 3; with
#      `-p` it left 22 of 22 lines with the summary intact, 3 of 3 runs. The
#      first version of this comment audited `-a` in forensic detail and
#      never looked at `-p`, while two sentences in the harness README --
#      "the evidence is on disk whatever happens to the terminal", and a list
#      of `| head` as a bad REPORT -- were false because of it. Found by the
#      first review of this function.
#
#      `-a` itself stays MARKED UNVERIFIED (rule 14): nothing here can go red
#      for it. The reasons usually given are both false, measured -- a
#      truncating `tee` loses nothing from the pipe (3/3 runs, five lines
#      each, all five present), and O_TRUNC does not change a mode, so the
#      0600 above survives either spelling. With the file pre-created and
#      refused if it already exists, `-a` and a plain `tee` are
#      indistinguishable from outside. It is kept because it is the form
#      rewind-scenario.sh shipped and because it makes the deliberate
#      truncation above the only one in the arrangement -- not because any
#      check defends it.
#
#   3. Where the call sits. It must come AFTER argument parsing AND after
#      every refusal that exits before anything starts -- the transcript's
#      name and the directory it lands in are derived from the environment,
#      and a usage error should die as a usage error rather than as a
#      one-line transcript -- and BEFORE the first line of evidence,
#      because everything printed before the `exec` reaches the terminal
#      only. In a scenario with a `check-tree` mode it sits on the LIVE path
#      alone: scripts/check.sh runs the check-tree halves, and a gate step
#      may neither print a path nobody asked for nor leave a file behind.
#
#      The second half of that is the one that was false while this comment
#      asserted it. rewind-scenario.sh opened the transcript above FOUR of
#      its own argument refusals and player-scenario.sh above one, so a
#      mistyped `--tree` or `--baseline` printed a path and left an
#      almost-empty file behind -- and `--tree` is the lever a display pass
#      is asked to drive. Both now validate above the call and print the line
#      that NAMES the tree below it, which is the other half of the rule.
#      Found by the first review of this function. scripts/qa-lib-test.sh
#      drives both scenarios' refusal paths and asserts no transcript lands,
#      so the rule is observed at the sink and not only written here.

# The transcript this shell is writing, or "" before qa_transcript_start.
# R18 in rewind-scenario.sh sweeps it for leaked URLs at the end of the run,
# so the NAME of this variable is a join between two files: keep it.
QA_TRANSCRIPT=""

# qa_transcript_dir: where transcripts go by default. The same expression
# every scenario and run.sh use for the harness scratch, plus one directory,
# so a scenario that passes no directory still lands in the right place.
# `run.sh clean` removes cache/, state/, runtime/ and shots/ and not this.
qa_transcript_dir() {
  local runtime=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
  printf '%s\n' "${OMARCHY_IPTV_HARNESS_DIR:-$runtime/omarchy-iptv-harness}/transcripts"
}

# qa_transcript_start <name> [dir]
#   Sends this shell's stdout AND stderr through `tee` into a private
#   transcript, prints the path, and sets QA_TRANSCRIPT to it.
#     0  redirected; QA_TRANSCRIPT names a 0600 file in a 0700 directory
#     2  redirected NOTHING, and said why on stderr
#   Status 2 is never "carry on quietly": a scenario whose evidence cannot
#   be written is the F-M3-1 run again, so every call site is
#   `qa_transcript_start <name> || exit 2`.
#
#   <name> becomes a FILENAME, never a path: it is refused if it could be
#   one. The file is "<name>-<stamp>-<pid>.out" in ONE flat directory, with
#   no per-scenario subdirectory, and that is deliberate -- rewind's R18
#   sweeps the transcript for the ERE `/rewind/` among others, so a
#   transcripts/rewind/ path would make the file's own name a leak hit and
#   turn a privacy check red on itself. scripts/qa-lib-test.sh asserts that
#   the path this produces does not match R18's sweep.
qa_transcript_start() {
  local name=${1-} dir=${2-}
  if [[ ! $name =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]]; then
    printf 'qa_transcript_start: %s is not a transcript name\n' "${name:-<empty>}" >&2
    return 2
  fi
  [[ -n $dir ]] || dir=$(qa_transcript_dir)
  if ! qa_safe_path "$dir"; then
    printf 'qa_transcript_start: %s is not a safe absolute path\n' "$dir" >&2
    return 2
  fi
  if ! mkdir -p "$dir" 2>/dev/null; then
    printf 'qa_transcript_start: cannot create %s\n' "$dir" >&2
    return 2
  fi
  chmod 0700 "$dir" 2>/dev/null
  # Rule 6, as a refusal rather than a hope, and the two cases differ. A
  # directory we own is TIGHTENED by the chmod above (a pre-existing 0755
  # becomes 0700 and the run goes on). A directory we do not own cannot be,
  # and that is what this refuses: /tmp handed in as the directory is 1777
  # root-owned on every machine this runs on, the chmod fails silently, and
  # without this check the transcript would land where anyone can read it.
  #
  # The MASK is observed, not just the refusal. /tmp was the only case driven
  # for a long time, and 1777 trips every candidate mask, so weakening 077 to
  # 007 (the group half deleted) or to 002 (only world-WRITABLE refused, so a
  # 0750 directory belonging to someone else is accepted) reddened nothing --
  # rule 14's shape inside a privacy check, found by the first review of this
  # function. scripts/qa-lib-test.sh now drives a 0750 and a 0705 directory
  # with `chmod` shadowed by a function that fails, which is what the real one
  # does on a directory we do not own, so group and other are refused
  # separately and the mode is genuinely read by `stat` and judged here.
  local dmode
  dmode=$(stat -c '%a' "$dir" 2>/dev/null)
  if [[ ! $dmode =~ ^[0-7]+$ ]] || (( 0$dmode & 077 )); then
    printf 'qa_transcript_start: %s is mode %s; a transcript needs 0700\n' "$dir" "${dmode:-unknown}" >&2
    return 2
  fi
  # QA_TRANSCRIPT_STAMP exists so the refusal below is TESTABLE. The stamp is
  # second-resolution, so two starts colliding is a timing event, and a check
  # that waits for a timing event is a check that passes 499 runs in 500 and
  # reddens on the 500th for no reason -- scripts/qa-lib-test.sh pins the stamp
  # and drives the collision instead. Nothing else sets it.
  local stamp=${QA_TRANSCRIPT_STAMP:-$(date +%Y%m%d-%H%M%S)}
  local path="$dir/$name-$stamp-$$.out"
  # Never write into a transcript we did not create. The stamp is
  # second-resolution and $$ is one shell, so two starts in the same second
  # from the same shell resolve to the SAME path -- and then one run's
  # evidence is appended into the other's, under a filename that claims to
  # name a single run. Refusing is the only honest answer: there is no second
  # name for a run that already has one.
  if [[ -e $path ]]; then
    printf 'qa_transcript_start: %s already exists; refusing to share a transcript\n' "$path" >&2
    return 2
  fi
  # Created in a subshell under umask 077 so the file is 0600 from its first
  # byte, with no window at 0644, and then chmod'd. The two are DELIBERATELY
  # REDUNDANT, and the mutation table says so: removing either one alone
  # reddens nothing, because the other still gives 0600; removing BOTH turns
  # scripts/qa-lib-test.sh red with the measured 644. The redundancy is kept
  # rather than trimmed because the property is a privacy one and the cost is
  # one line. What it is NOT is a fix for a pre-existing looser mode -- the
  # refusal above makes that path unreachable, and an earlier version of this
  # comment claimed otherwise.
  if ! ( umask 077; : >"$path" ) 2>/dev/null; then
    printf 'qa_transcript_start: cannot write %s\n' "$path" >&2
    return 2
  fi
  chmod 0600 "$path" 2>/dev/null
  QA_TRANSCRIPT=$path
  exec > >(tee -pa "$path") 2>&1
  # Printed AFTER the redirect, so the transcript's first line names itself
  # and the operator sees the same line on the terminal.
  printf '== transcript %s\n' "$path"
  return 0
}

# qa_key <run.sh path> <wtype args...>
#   F-HARNESS-5. `run.sh key` refuses with exit 3 when the screen is locked or
#   the guide does not hold the keyboard. Every call site was written
#   `"$RUN" key x >/dev/null 2>&1`, which discards the message AND drops the
#   status on the semicolon, so the refusal was SILENT: the scenario carried on
#   and a later assertion failed for a reason nobody could see, which is the
#   invisible failure F-M3-1 exists to close. Half (a) made the refusal exist;
#   this is what makes it heard.
#
#   The keystroke's own stdout is still dropped -- it is noise -- and only the
#   refusal is surfaced, as a FAIL line in the same shape every scenario's own
#   helper prints, so the transcript and the operator get the cause. The count
#   is kept as well as printed, because a FAIL line no summary reads is the
#   same defect one layer along: each caller asserts QA_KEY_REFUSALS is 0.
#
#   F-M3-24: ONE refusal class may be a SKIP instead, and only for a caller
#   that opts in with QA_KEY_SKIP_INACTIVE=1 (m3-scenario.sh). It is the
#   refusal run.sh tags with $QA_KEY_WINDOW_INACTIVE: the guide is open but
#   the COMPOSITOR has not given its window the keyboard (Qt's Window.active
#   false), which under a headless cage is the environment, not the code --
#   the production guide window is a layer surface and cage has no
#   layer-shell, so it never maps. Measured 2026-10-26 (QA-RESULTS
#   "F-M3-24"): there the guard used to pass on the catcher's activeFocus and
#   the key reached nothing, or the player's window. For that class this
#   prints a `KEY-REFUSED` line (not a check: the checks that depended on the
#   key say SKIP themselves, with QA_KEY_SKIP_REASON), counts QA_KEY_SKIPS,
#   and still returns the refusal's status, so a caller can never read it as
#   sent. Every other refusal -- the lock screen, a closed guide, a focus item
#   outside the guide, a harness that cannot answer -- stays a FAIL for every
#   caller, opted in or not, and a caller that has not opted in gets a FAIL
#   for this class too. The tag is this variable in both files, so the join
#   is a name both read, not two copies of a string.
#
#   And never on the session's own Hyprland (recheck of F-M3-24,
#   2026-10-26): that compositor HAS layer-shell, so an inactive guide window
#   there is not the environment -- it is the guide failing to take the
#   keyboard (a lost keyboardFocus, a player that steals it), which m3 grades
#   on the desk and which the guard used to report as a FAIL. Opted in or
#   not, it stays a FAIL there. Which compositor the keys go to is
#   qa_target_nested's answer for the caller's WAYLAND_DISPLAY (F-HARNESS-47,
#   2026-10-26), the same one run.sh's harness_env acts on. It used to be "is
#   HYPRLAND_INSTANCE_SIGNATURE set", a proxy for the target that a cage rig
#   inheriting the owner's signature got wrong: its keys went to the cage and
#   read as desk FAILs. The desk is unchanged (the signature's lock names
#   the very socket the keys go to), and so is a cage rig that unsets the
#   signature. One predicate, qa_key_skippable, so m3's `shot` wrapper asks
#   the same question by a call.
#   [2026-12-05, F-HARNESS-145: "which compositor the keys go to" is
#   qa_off_desk's answer now, and a refusal is skippable only when it shows
#   the target off the desk. The bare predicate read a dropped signature, an
#   absolute path or a link to the desk's socket under a scratch runtime
#   folder, and a stray WLR_ variable as nested, which turned a desk FAIL
#   into a SKIP.]
QA_KEY_REFUSALS=0
QA_KEY_SKIPS=0
QA_KEY_SKIP_REASON=""
QA_KEY_WINDOW_INACTIVE="window-inactive"
# qa_key_skippable <status> <refusal text>: 0 when this refusal is the one
# class a caller may report as SKIP (see above), 1 otherwise.
qa_key_skippable() {
  [[ ${QA_KEY_SKIP_INACTIVE:-0} == 1 && $1 == 3 && $2 == *"($QA_KEY_WINDOW_INACTIVE)"* ]] \
    && qa_off_desk "${WAYLAND_DISPLAY:-wayland-1}" "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
}
qa_key() {
  local run=$1; shift
  local err rc flat
  # `2>&1 >/dev/null` in this order captures stderr and discards stdout.
  err=$("$run" key "$@" 2>&1 >/dev/null); rc=$?
  (( rc == 0 )) && return 0
  flat=$(printf '%s' "$err" | tr '\n' ' ')
  if qa_key_skippable "$rc" "$flat"; then
    QA_KEY_SKIPS=$((QA_KEY_SKIPS + 1))
    [[ -n $QA_KEY_SKIP_REASON ]] || QA_KEY_SKIP_REASON=$(printf '%s' "$err" | grep -m1 'REFUSED' | sed 's/^\[run.sh\] key REFUSED: //')
    printf 'KEY-REFUSED run.sh key %s (exit %s, %s) -- %s\n' "$*" "$rc" "$QA_KEY_WINDOW_INACTIVE" "$flat"
    return "$rc"
  fi
  QA_KEY_REFUSALS=$((QA_KEY_REFUSALS + 1))
  printf 'FAIL run.sh key %s was REFUSED (exit %s) -- %s\n' \
    "$*" "$rc" "$flat"
  return "$rc"
}

# qa_transcript_sync [secs]
#   A bounded barrier: everything printed so far is ON DISK when this
#   returns 0. Needed because the transcript is written by a tee on the far
#   side of a pipe, and the shell does not wait for it.
#     0  the transcript has caught up
#     1  it had not after <secs>, and said so (never silently)
#     2  vacuous: no transcript was started, so there is nothing to sync
#
#   MEASURED, 2026-10-06, 30 runs per case: a line printed and then read
#   back by a bash BUILTIN was absent 30 of 30 times -- the pipe had not been
#   drained at all. Read back through a `grep` (the fork is itself the delay)
#   it was present 12 of 12 on an idle machine and absent **6 of 30 with the
#   cores oversubscribed twice over**. rewind-scenario.sh's R18 sweeps its
#   own transcript for leaked URLs at the end of the run, which is that exact
#   shape: under load it was sweeping a file that was short of its most
#   recent lines, so a URL printed just before the sweep could go unseen by
#   the check that exists to see it. A privacy sweep that reads a short file
#   is rule 14's shape -- a check that cannot go red for the thing it guards.
qa_transcript_sync() {
  local secs=${1:-5} marker i
  [[ -n ${QA_TRANSCRIPT-} ]] || return 2
  [[ -f $QA_TRANSCRIPT ]] || return 2
  # Non-empty, unique, and carrying nothing a leak sweep could match.
  marker="transcript-sync-$$-$RANDOM$RANDOM"
  printf '== %s\n' "$marker"
  for ((i = 0; i < secs * 20; i++)); do
    grep -qaF -- "$marker" "$QA_TRANSCRIPT" 2>/dev/null && return 0
    sleep 0.05
  done
  # Rule 3: a wait that gives up says so rather than looping on.
  printf 'qa_transcript_sync: gave up after %s s; %s may be short of its last lines\n' \
    "$secs" "$QA_TRANSCRIPT" >&2
  return 1
}

# qa_rss_settled <pid> [need] [tries] [floor_kb]
#   A bounded wait for a process's resident size to stop moving: 0 once
#   <need> samples in a row (default 5), taken 300 ms apart, all sit above
#   <floor_kb> (default 0) and within 512 KB of the first of them; 1 when
#   <tries> samples (default 34, about 10 s) were read without that, or the
#   pid is gone. It prints nothing: the caller says what a 1 means.
#
#   F-HARNESS-66. clip-scenario.sh's own settle() asked for TWO samples, one
#   300 ms pause, and a starting Qt probe pauses for longer than that in the
#   middle of its start: traced 2026-11-22 at 50 ms under the gate's cage,
#   a cold first probe sat at 120 to 126 MB from 0.7 s to 1.7 s and ended
#   at 271 MB, and a warm one pauses near 120 MB for 0.2 s. Two samples
#   inside that pause read as settled, and the growth measured from there
#   was the probe's own start. <need> is how long the size must hold, not
#   how many reads are taken: 5 is four pauses, 1.2 s. It cannot say that a
#   start is over -- only the watched process can -- so a caller that has a
#   marker of that waits for the marker first and settles after it.
qa_rss_settled() {
  local pid=$1 need=${2:-5} tries=${3:-34} floor=${4:-0} first="" run=0 v i
  for ((i = 0; i < tries; i++)); do
    (( i > 0 )) && sleep 0.3
    v=$(awk '/^VmRSS:/ { print $2 }' "/proc/$pid/status" 2>/dev/null)
    [[ $v =~ ^[0-9]+$ ]] || return 1
    if (( run > 0 && v > floor && v - first < 512 && first - v < 512 )); then
      run=$((run + 1))
    elif (( v > floor )); then
      first=$v; run=1
    else
      run=0
    fi
    (( run >= need )) && return 0
  done
  return 1
}

# qa_offer_listed <display> <type> [secs] [producer_pid]
#   A bounded wait for a clipboard offer to be served on a Wayland display:
#   0 once `wl-paste --list-types` on <display> lists <type> as a line of
#   its own; 1 when <secs> (default 10) have passed without that; 3 at once
#   when <producer_pid> is given and gone, because an offer nobody serves
#   will not appear; 2, before anything is asked, for an empty <display> (a
#   wl-paste with an empty WAYLAND_DISPLAY picks a display itself) or
#   <type>, a <secs> that is not a whole number, or a <producer_pid> that is
#   not one above 0 (`kill -0 0` asks after the caller's own process group,
#   which is never gone). A <secs> written with a leading zero is read as
#   decimal, 09 as nine seconds: bash's arithmetic reads it as octal and
#   ends the caller's script at an 8 or a 9. Each ask is bounded at 2 s and
#   they are 100 ms apart. It prints nothing: the caller says what an answer
#   other than 0 means.
#
#   F-HARNESS-124. clip-scenario.sh's P2 consumer read the producer's offer
#   straight after starting it whenever the probe before it was not
#   measured, before wl-copy had read its input and taken the selection, and
#   read 0 bytes of 25 MiB (the lead's full gate on 3157c56; reproduced on
#   d28039d with the probe's files dropped from the page cache). Listing the
#   types reads no data. Under cage it does map a surface for an instant
#   (clip-scenario.sh's focus nudge rests on that), so a caller asks only
#   where a change of keyboard focus is harmless.
#   [2026-12-05, F-HARNESS-148's shape, found by its rule-15 search: wl-paste
#   is asked about <display> with WAYLAND_SOCKET unset. libwayland takes a
#   set WAYLAND_SOCKET's descriptor before WAYLAND_DISPLAY, so it asked
#   whatever compositor the caller inherited, not the display it was handed.]
qa_offer_listed() {
  local display=${1-} type=${2-} secs=${3:-10} producer=${4-} end out
  [[ -n $display && -n $type && $secs =~ ^[0-9]+$ ]] || return 2
  [[ -z $producer || $producer =~ ^[1-9][0-9]*$ ]] || return 2
  secs=$((10#$secs))
  end=$(( ${EPOCHREALTIME/[.,]/} + secs * 1000000 ))
  while :; do
    out=$(env -u WAYLAND_SOCKET WAYLAND_DISPLAY="$display" timeout 2 wl-paste --list-types 2>/dev/null)
    [[ $'\n'$out$'\n' == *$'\n'"$type"$'\n'* ]] && return 0
    if [[ -n $producer ]] && ! kill -0 "$producer" 2>/dev/null; then return 3; fi
    (( ${EPOCHREALTIME/[.,]/} < end )) || return 1
    sleep 0.1
  done
}
