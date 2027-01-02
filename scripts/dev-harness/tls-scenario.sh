#!/bin/bash
# scripts/dev-harness/tls-scenario.sh -- D-SINK-13: the stream's TLS PEER is a
# sink, and the real player path must refuse an unverified one. D-SINK-16 (S6):
# and a player it ADOPTED is the same sink, because the plugin goes on feeding
# it.
#
# The marketplace maintainer raised it against the shipped 0.12.1
# (omacom/omarchy-plugin-marketplace#10323): mpv is launched with no TLS
# verification while the helper supplies provider headers and HTTPS stream
# URLs, so an on-path attacker can impersonate the provider, replace the media
# and collect the credentials carried in the URL and the headers. The lead
# measured it and then measured four ways the obvious fix could be undone; the
# measurements live in docs/QA-RESULTS.md and are CITED here, never restated as
# this script's own. What this script adds is the observation the lead's rig
# could not make: the same question asked through the SHIPPING path -- the
# service, the helper, `player start`, the IPC loadfile -- rather than through a
# hand-written mpv command line.
#
# THE SINK IS WATCHED FROM THE ATTACKER'S SIDE. A server that logs a GET of
# the stream is an attacker who got the bytes, the URL's credentials and the
# provider headers; a server that logs no GET got nothing. Every verdict below
# is that hit log, read per channel path, with the service's own verdict beside
# it. This is the D-TEXT-1 shape (scripts/dev-harness/text-scenario.sh), which
# is the model this file was written from.
#
# THE FOUR LAYERS OF THE FIX, and which check observes which:
#   1  `--tls-verify=yes` in the base argv            S1, S5 (two occurrences)
#   2  the same token re-asserted LAST, after the      S3 (profile bypass),
#      user's mpvArgs -- the layer that guarantees it   S5 (last token)
#   3  `--tls-verify` RESERVED, both spellings, so a    S5 (absent from argv,
#      direct attempt is refused LOUDLY                 named in the log)
#   4  `--tls-ca-file` left UNRESERVED: the targeted    S2 (through a profile),
#      escape for a private CA                          S4 (on argv)
# `--profile` is deliberately NOT reserved, because layer 2 makes it harmless,
# and S3 is the check that says so at the sink rather than in prose.
#
#   G1..G8  THE RIG, and it runs in both modes. A fresh CA signs a server
#           certificate for 127.0.0.1; a second, self-signed certificate is
#           what the on-path attacker presents. `openssl verify` and four
#           `curl`s establish that the rig DISCRIMINATES before anything is
#           asked of the plugin: the CA-signed cert verifies against our CA and
#           NOT against the system store (so a stream that plays in S2/S4 can
#           only be playing because the CA was named), the attacker's cert is
#           refused by a verifying client, and both servers really do serve the
#           media (so a zero in S1/S3 is a refusal and not a dead server).
#   S1      THE PLAIN CASE. The attacker's self-signed certificate, no user
#           mpvArgs, the real player path: the stream is REFUSED and the
#           attacker's log holds no GET of it.
#   S2      THE CONTROL FOR S3, and it runs BEFORE it for the reason the lead's
#           addendum gives -- a positive control after the fact proves nothing
#           about the row above it. The `good` profile names the CA and nothing
#           else, against the CA-signed server. On a verifying tree the only way
#           that stream can play is if mpv read this run's config, applied the
#           profile and honoured the CA, so a green S2 is what makes S3's zero
#           mean something; it is also layer 4 surviving a profile.
#   S3      THE PROFILE BYPASS, and the reason this scenario matters more than
#           a unit test. User mpvArgs `--profile=evil` and an mpv config whose
#           `evil` profile says `tls-verify=no`. The lead measured that a later
#           command-line token beats an earlier one, so without the trailing
#           re-assertion this case PLAYS; with it the stream is still refused.
#   S4      THE CA ESCAPE as the README will document it: `--tls-ca-file=<path>`
#           in mpvArgs, against the CA-signed server, PLAYS. If it does not,
#           the ruling that leaves `--tls-ca-file` unreserved is wrong and this
#           scenario saying so is the most useful thing in it -- but read G3
#           first before saying it. G3 is the same certificate verified by
#           `curl --cacert`, so the chain, the name and the IP:127.0.0.1 SAN are
#           established before mpv is asked; a red S4 beside a green G3 is about
#           what FFmpeg's TLS layer does with an IP literal, which is a
#           different finding from "the escape does not work".
#   S5      THE RESERVATION AND THE COMPOSED ARGV, read off /proc/<pid>/cmdline
#           of the player that is actually playing -- the real process, not the
#           source text (rule 14) -- and, since D-SINK-47 (0.16.0), off the 0600
#           options file the player reads the user's tokens from (`--include=`),
#           caught while it exists. `--tls-verify=no`, `--no-tls-verify` and
#           `--stream-lavf-o` must reach mpv by neither route and must be NAMED
#           in the shell's log (by option name only, D-SINK-24); `--profile=evil`
#           and `--tls-ca-file=` must reach it through the file, or on the argv
#           on a `--baseline` before 0.16.0 (the control: the attack and the
#           escape were really delivered); the LAST token
#           must be `--tls-verify=yes` and the token must appear at least twice,
#           which is layer 2 and layer 1 respectively. Until 2026-11-02 the
#           delivery controls and the layer-5 check read the ARGV alone, so on
#           every tree since 0.16.0 three of them read red (the tokens moved to
#           the file; the pin block's own `--stream-lavf-o-clr` matched
#           `--stream-lavf-o`) and the two layer-3 argv checks could not go red
#           at all; the log check wanted `--tls-verify=no` in a line that has
#           named options without values since D-SINK-24 (rc-rao-b).
#   S6      THE ADOPTION CASE, D-SINK-16, and the one segment here that is not
#           about how a player is LAUNCHED. The marketplace maintainer raised it
#           against the shipped 0.13.0 (omacom/omarchy-plugin-marketplace#10389)
#           hours after S1..S5's fix went out: the reattach path adopts a player
#           that is already running without migrating its TLS setting, and the
#           helper then sends new provider headers and new credentialed URLs
#           into that same process. We had it as D-PLY-25 and read it as stale
#           state a user could fix by restarting the player; he named the part
#           that makes it live, which is that we keep FEEDING it. D-PLY-25 is
#           superseded by D-SINK-16.
#           Staged as the user would have met it, in two shells:
#             (a) a shell from the PRE-UPDATE TREE plays a channel on the
#                 attacker's server. Its player is launched with no TLS token of
#                 any spelling -- and that argv is not written down here (see
#                 --pre-tls below).
#             (b) that shell is stopped the way `omarchy restart shell` stops
#                 the real one, the player is left alone, and a shell from the
#                 TREE UNDER TEST comes up on the same socket, cache and state.
#                 It adopts the player through `player probe` and applyProbe --
#                 the real reattach path, with no shortcut and nothing injected.
#           Then four questions, answered at the attacker's own log:
#             1  the adoption happened at all (qa_adopted: the service names the
#                staged player's pid, or that player is gone -- and NOT that it
#                named a player of its own, which would mean this segment
#                re-tested S1 and said nothing about adoption; since
#                F-HARNESS-94 a player of its own beside a staged player that
#                is gone and the shell's own replacement line is `replaced`);
#             2  the ALREADY-OPEN stream stopped being fed (qa_stream_stopped
#                over the paced body: see "the attacker's own view" below);
#             3  the attacker logged no new request across the adoption, which
#                is what goes red if the properties are migrated AFTER the
#                reload rather than before it;
#             4  a zap issued after the adoption -- the new URL and the new
#                headers the maintainer names -- reaches the attacker's log not
#                at all.
#           Then a control that passes on both trees: a zap to the CA-signed
#           provider still plays, so a zero above is a refusal and not a corpse.
#           RESTART ON ADOPTION (owner, 2026-10-31; lane RB, 2026-11-02): the
#           staged player is another build's launch, so the upgraded shell no
#           longer migrates it and reloads the channel into it -- it adopts it
#           for the hold, fed nothing, and REPLACES it once the channel list
#           lands. Question 1's second half therefore asks for exactly one
#           restart line and no reload or rejection line; the staged process
#           is asserted gone; and the control's player is asserted to be the
#           tree's own launch (its argv byte for byte the tree's own builder's)
#           and not the staged one. Every `--baseline` older than the restart
#           now reds that second half too (it migrates and reloads).
#           THE MECHANISM S6 RESTS ON WAS MEASURED BY THE LEAD, not here, on
#           2026-10-07 over a real IPC socket: on a player launched with no TLS
#           tokens `get_property tls-verify` reads False, `set_property
#           tls-verify True` succeeds and reads back True, and the next loadfile
#           of the attacker's URL fetches nothing where before the migration it
#           fetched (attacker GETs 1 -> 0 on the same process), with a plain-http
#           positive control still playing on that migrated player. Whether an
#           ALREADY-OPEN stream picks the change up for its ongoing fetches is
#           NOT measured, by anyone, which is why the ruling re-establishes the
#           channel instead of trusting it and why check 2 above reads the
#           connection ending rather than assuming it does.
#   privacy The synthetic credential in the fixture URLs reaches neither the
#           harness log nor this run's transcript, and no URL reaches mpv's
#           argv (S-03, free regression guard).
#
# AGAINST THE CODE BEFORE THE FIX the proof is the other way round. Run with
# `--baseline <ref>`: S1 and S3 must report `played`, with the GET in the hit
# log -- the attacker holding the stream -- and S5's argv checks must fail,
# because `--tls-verify` is not reserved there and nothing re-asserts it last.
# S2, S4 and the rig pass on both trees and are labelled as controls in the
# summary, so a red run reads as evidence rather than as a broken script.
#
# S6 HAS TWO BASELINES, and they are different findings, so say which one you
# ran. `--baseline <pre-D-SINK-13 ref>` reds S1, S3, S5 and S6 together: that
# tree does not verify anywhere. `--baseline <the shipped 0.13.0>` is the
# INTERESTING one and the only one that reproduces D-SINK-16 on its own: S1..S5
# all pass there, and S6 goes red -- the adopted player keeps streaming from the
# attacker and the zap after the adoption is logged -- which is exactly the
# maintainer's report, isolated from the fix that preceded it.
#
# `--rig-only` runs G1..G10 and stops: no quickshell, no mpv, no display, no
# harness. It exists because the rig is the half of this file that can be
# exercised without a display, and because a rig nobody has seen discriminate
# is not evidence of anything. G9 and G10 are there because S6's second
# question -- did the already-open stream stop being fed -- is read off the
# paced response, and a signal no display-free run has ever seen fire is not a
# signal.
#
# WHERE S6'S PRE-UPDATE ARGV COMES FROM, and it is the design decision in this
# file. It is NOT the current argv with a token deleted: a hand-written copy of
# what we think 0.12.1 launched would make S6 a test of this script's memory.
# `--pre-tls <ref>` (default `b731882^`, the commit before D-SINK-13 landed, which
# is version 0.12.1 and carries zero occurrences of `tls-verify` or
# `stream-lavf-o` in either mirror) is exported with the SAME
# `git archive | tar -x` the `--baseline` machinery already uses, and the staged
# player is launched by running the harness against that tree: its Service.qml,
# its Model.js, its helper, composing its own argv. What this script then does is
# READ the argv off /proc of the player that is running and assert no TLS token
# of either spelling is on it (rule 14: the observation is of the process, not of
# the source text). So a `--pre-tls` ref that is not actually pre-fix makes S6
# refuse loudly rather than quietly prove nothing.
#
# WHERE THE MPV CONFIG COMES FROM. $MPV_HOME, pointed at a scratch directory
# this run creates and deletes. The lead's own measurement used a fake HOME and
# XDG_CONFIG_HOME; this script may not write the user's ~/.config/mpv. HOME is
# the harness's own scratch home since F-HARNESS-20 (qa_harness_home, which
# keeps an MPV_HOME that names no path in the real home, as this one does not).
# MPV_HOME is read by mpv and by nothing else, and it reaches
# mpv because the player is exec'd with the helper's environment less only
# the private names and the two proxy names FFmpeg reads (spawn_player's
# `player_environment`, D-SINK-102; spawn_detached's `os.execvp` before it),
# and the service assigns no `environment` to its player Process. Whether mpv honoured it is
# not assumed: S2 is the observation, it runs BEFORE the case that depends on it,
# and S3 is called out as VACUOUS in the run's own output if S2 did not play.
#
# HOLDS THE DISPLAY in live mode: it starts seven harnesses (S6 is two of them)
# and each one opens a real mpv window on the current Wayland session. It sends
# no keystroke, so it needs no focus; it refuses to run under a locked screen anyway,
# because a player window over a lock screen is nobody's idea of a measurement.
#
# Ports 8773 (the attacker) and 8774 (the CA-signed provider). 8765 is
# run.sh --serve, 8766 argv-scenario, 8767 text-scenario, 8771 rewind-scenario,
# 8791 and 8799 the live runbooks. F-HARNESS-14: the EXIT trap is installed
# BELOW every refusal that starts nothing, and both halves of cleanup are
# guarded by a flag that is set only once the thing they would kill is ours --
# so a refusal that started nothing signals nothing, least of all the process
# holding a port this run refused to take.
#
# `--windowless` (D-SINK-43..46, 2026-10-29) runs W1..W10 and C1..C2 and
# stops: tests/tls_pins_rig.py (dev branch), the same attacker's-side view with
# NO window, shell, cage or harness -- mpv with `--vo=null --ao=null`, no
# DISPLAY, WAYLAND_DISPLAY or session bus, a core limit of 0, a private HOME
# and XDG tree and a `--config-dir` naming the case's own mpv.conf, the argv
# composed by the tree's own filter_mpv_args + mpv_launch_argv and the channel
# loaded by its own apply_channel. It adds the shapes S1..S6 never had: an
# HLS channel (the D-SINK-15 negative was measured on a direct stream, the one
# shape where it holds), an attacker that answers libavformat's reopen with a
# certificate valid for its own name, and the user's mpv.conf as a route --
# per-protocol and profile-cond profiles, the watch history -- plus select's
# subtitle-line fork and an ADOPTED player started by the `--pre-pin <ref>`
# tree (default v0.15.0). `--baseline <ref>` runs it against that ref's
# helper: W1..W10 red, C1..C2 green, which is the proof each check can fail.
# Ports 8780-8784. A machine without mpv, ffmpeg or openssl answers 77.
#
# lane-p1b (2026-10-29) adds W11..W18 and C3 against a sixth server on 8785
# (D-PLY-44's nested playlist, D-SINK-55's SDP answer, provider headers with
# commas and quotes, an entry the helper did not load, the paste key, the
# loopback port rule of D-SINK-57, D-SINK-60's reset-on-next-file on an
# adopted player, a pre-pin player's non-TLS per-file profile, and a loopback
# relay as the control), two of which ask `ss` what the PLAYER is listening
# on. So the arm now runs the rig inside `unshare -rn` when this machine
# allows it: a private network namespace whose only interface is its own
# loopback, so the listener checks see the rig's players and nothing of the
# user's, and no port the rig takes is one the user's machine holds. Where
# `unshare -rn` is refused the rig runs as before, on the shared loopback,
# and says so on its first line, without W11 and W12: a baseline player
# would listen on this machine's own interfaces. `--baseline 6c79a9a` (sec-int) reds W11,
# W12, W14, W15, W16, W17 and W18; W13 is green there too -- the old global
# header properties were exact as well -- and holds the per-file form to it.
#
# lane-p1c (2026-10-29) adds W19..W25 and C4..C5 on the same lab server, on
# ports 8796-8807 inside the namespace: an IMF composition playlist whose
# assets are tcp, tls and listen=2 listeners, also served as .ts (D-SINK-62);
# an ffconcat file naming that CPL, and one naming a listener under the
# user's safe=0; a DASH BaseURL that is a listener (green before the fix too,
# kept observed); the user's prefetch-playlist by token, past the filter and
# from mpv.conf (D-SINK-63); the console over an HLS key that 404s with its
# URL logged at error level, a second client at trace level reading what the
# player is told to draw (D-SINK-61); hls's seg_format_options with escapes
# no word of the filter sees (D-SINK-64); a forced --demuxer-lavf-format;
# and two controls that the format list keeps, a fragmented-MP4 HLS channel
# with a WebVTT rendition and a DASH channel. W19..W21, W24 and W25 need
# the namespace and are skipped without it. On the tree 32 passed, 0
# failed; `--baseline 124589e` (sec-int before this lane) 26 passed, 6
# failed: W19, W20, W22, W23, W24 and W25 red, W21 and every control green.
#
# lane-p2a (2026-10-29) adds a fake RTSP server on 8807 and W26..W29: the
# stats overlay drawing nothing of a URL whose `filename` is the whole of it,
# on this tree's player and on an adopted pre-pin one (D-SINK-67); every
# `--demuxer-lavf-o` spelling of rtsp_transport that binds an rtsp channel's
# RTP/RTCP pair held to a warning from the tree's filter (D-SINK-65, needs the
# namespace); an adopted pre-pin player whose plain mpv.conf turns
# propagation off, with its control (D-SINK-68, measured not a bypass on
# FFmpeg n9.0.1); and the user's tokens taking effect through the private
# options file while the player's command line holds none of them
# (D-SINK-47). On the tree 36 passed, 0 failed; with the rig run against dev
# 2727179 33 passed, 3 failed: W26, W27 and W29 red, W28 and every control
# green.
#
# F-HARNESS-111 (2026-11-21): the relay. Since D-SINK-102 the tree's
# apply_channel registers every load with the player's relay before it sends
# a line, and the rig's players had none (their pin named port 0), so on dev
# every load was refused `not_running`: W1..W6 and the other "nothing reaches
# it" checks passed for that reason and every control was red (d3a9511: 19
# passed, 17 failed, then a traceback at R4). A player of a tree with the
# relay is now started by THAT tree's own bind_relay_listeners and
# spawn_player, beside its own `player relay`, the pin naming the relay's
# port; each load is registered under the rule the tree's own player_target
# composes for a local playlist file -- a local playlist's rule (a file's, or
# a LAN host's), which lets every loopback port through -- so a refusal the
# attacker sees is TLS's and not the relay's (C3 alone, the loopback relay
# playlist, loads under the rule player_target composes from its own cache);
# and each "the attacker gets nothing" check now needs the attacker's own
# accept log to show the connection, no request after it, the player's
# certificate error, and the relay's counts (C6 is its positive control: the
# rig's own load with tls-verify off reaches the attacker through the relay).
# The --pre-pin tree's player is started beside the tree's relay with the
# tree's pin appended to its argv. The rig is a child subreaper and signals
# only through pidfds of pids it recorded. A tree before D-SINK-102 (e.g.
# `--baseline v0.19.1`) runs as it always did, its players the rig's own
# children. On dev d3a9511 with the fix: 45 passed, 0 failed.
# The review of that fix (2026-11-21): the spawn's setsid puts each relay
# and its mpv in a session of their own, which this script's process group
# -- and GNU timeout's signal to it -- does not reach, so the rig turns
# SIGTERM, SIGHUP and SIGINT into SystemExit and finishes every player it
# started, relay included, before it exits (a SIGTERM run on the fix left
# nothing; on the fix before it, the case's relay and mpv). An entry W14 or
# W22 appends carries a token of the rig's own, so it reaches the lab
# server through the relay and the header's absence is measured. 45 passed,
# 0 failed again; `--baseline v0.19.1` 43 and 0.
# F-HARNESS-184 (2027-01-02): on mpv 0.42 the arm read 44 and 1, W28 red,
# because its control's player (the --pre-pin tree's own) fetched through
# mpv's libcurl backend, which reads no demuxer option. The control now
# starts with --curl-enabled=no where the installed mpv lists that option,
# so it runs FFmpeg's stack as its subject does: 45 passed, 0 failed on mpv
# 0.42.0 over FFmpeg n9.1.
#
#   ./scripts/dev-harness/tls-scenario.sh --rig-only
#   ./scripts/dev-harness/tls-scenario.sh --windowless [--baseline <ref>] [--pre-pin <ref>]
#   ./scripts/dev-harness/tls-scenario.sh
#   ./scripts/dev-harness/tls-scenario.sh --baseline <pre-fix ref>
#   ./scripts/dev-harness/tls-scenario.sh --pre-tls <ref>   (S6's stage tree)
set -uo pipefail
# ---- refusals above EVERY external command (F-M3-18 (b), the clip- and
# logo-scenario shape): `command -v`, `[[ ]]` and `echo` are builtins, so an
# empty PATH reaches the SKIP line -- exit 77, what the gate reads as "this
# machine cannot run it" -- and nothing else. HERE is resolved from
# BASH_SOURCE with builtins for the same reason: `dirname "$0"` used to run
# first and an empty PATH died on `dirname: command not found` instead.
for tool in python3 openssl curl mktemp; do
  command -v "$tool" >/dev/null 2>&1 || { echo "SKIP tls-scenario: $tool is not on PATH" >&2; exit 77; }
done

HERE=${BASH_SOURCE[0]%/*}
[[ $HERE == "${BASH_SOURCE[0]}" ]] && HERE=.
HERE=$(cd "$HERE" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
# Sourced here, above the tree checks, because they ask qa_model_files what a
# plugin tree's model is (D-REL-5). It defines functions and touches nothing.
# shellcheck source=scripts/qa-lib.sh
. "$ROOT/scripts/qa-lib.sh"
RUN="$HERE/run.sh"
REAL_RUNTIME=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
SCRATCH=${OMARCHY_IPTV_HARNESS_DIR:-$REAL_RUNTIME/omarchy-iptv-harness}
# F-HARNESS-20: this driver's own processes (its helper runs, probes, mpv)
# get the harness's HOME as well, not only what run.sh starts. Exports only.
qa_harness_home "$SCRATCH" || exit 2
SOCK="$SCRATCH/runtime/omarchy-iptv/mpv.sock"
LOG="$SCRATCH/tls-scenario.log"
HARNESS_LOG="$SCRATCH/harness${OMARCHY_IPTV_HARNESS_INSTANCE:-}.log"
PORT_SELF=8773
PORT_CA=8774
EXPECT_CHANNELS=8
# Unique per run, letters and digits only, so it is safe inside a URL path and
# inside an m3u name with no quoting: a request logged by anything else can
# never be mistaken for ours.
TOKEN="t$$$RANDOM"
# The synthetic credential the fixture URLs carry. It is local-only and worth
# nothing, and it is in the URL because that is where a provider's credential
# is: a GET in the attacker's log is the attacker holding THIS string. The
# server logs whether an Authorization header arrived as a BOOLEAN and never
# its value, and this script prints neither (rule 5 applies to a scenario's own
# stdout as much as to the plugin's).
CRED_USER="tlsuser"
CRED_PASS="tlspass9kq"
# The provider header the playlist sets per channel, so a logged GET also shows
# the header reaching the attacker. Set over IPC by the helper before the
# loadfile, never on argv (S-03).
PROBE_UA="TlsProbeAgent/1.0"
MODE=live
BASELINE=""
EXPORT_DIR=""
WORK=""
PLUGIN_ROOT=${OMARCHY_IPTV_PLUGIN_ROOT:-$ROOT}
# S6's stage tree (D-SINK-16). The DEFAULT is the commit before D-SINK-13
# landed -- version 0.12.1, zero occurrences of `tls-verify` or `stream-lavf-o`
# in the helper or in Model.js -- which is the tree whose players the maintainer
# is talking about. It is a ref rather than a literal argv on purpose; see the
# header. Overridable because the ref will age, and because a reader who wants
# to know what 0.12.1 launched should be able to point this at 0.12.1 and look.
PRE_TLS_REF="b731882^"
PRE_TLS_SHA=""
PRE_DIR=""
# --windowless's adopted-player case (W9): the tree whose OWN argv starts the
# player the tree under test then adopts. v0.15.0 is the last release before
# the pin block.
PRE_PIN_REF="v0.15.0"
PIN_DIR=""
# The paced body S6's "did it keep being fed" question is read from, and the
# ONLY paths that get it: the stage channel the pre-update player holds open,
# and the rig's own control path. Everything S1..S5 fetch keeps the single
# Content-Length response they have always had.
#
# A normal response here is one write of a 60 s file, so an already-open stream
# could never show up as a SECOND GET -- and a check that cannot go red for the
# thing it guards is not a check (rule 14). So for these two paths the server
# writes the body in pieces, PACE_SECS apart, and logs one line per piece and
# one when the connection ends. That also takes the 60 s timer off S6's neck:
# the staged player has STREAM_CHUNKS * PACE_SECS seconds of stream in flight,
# which is minutes rather than the one media length, so "the staged player is
# gone" cannot mean "it reached the end of its file".
PACE_SECS=1.0
STREAM_PARTS=15        # the media cut into fifteen pieces: about 4 s of video each
STREAM_CHUNKS=300      # 300 pieces, PACE_SECS apart: 300 s in flight, 20 loops of the media
PACED_PATHS="s6.ts,stagectl.ts"

pass=0
fail=0
# `pass`/`fail` count OUTCOMES; `checks` counts ASSERTIONS. A `|| bad` guard
# moves fail without being an assertion, so only `checks` is comparable
# between a green run and a red one, which is what the floor needs.
checks=0

while (($# > 0)); do
  case $1 in
    # A dropped value is REFUSED rather than defaulted, and the reason is worth
    # a line: `BASELINE=${2:-}` silently left this a full LIVE run -- five
    # harnesses, five mpv windows and a baseline comparison nobody got -- for an
    # operator who typed one word too few. Measured on 2026-10-07 while driving
    # this file's own refusal paths; it started a harness before it was caught.
    --baseline)
      [[ ${2:-} == "" || ${2:-} == -* ]] && { echo "--baseline needs a git ref, and got '${2:-}'" >&2; exit 2; }
      BASELINE=$2; shift ;;
    # Same refusal as --baseline's, for the same reason: a dropped value here
    # would silently stage S6 against whatever `--pre-tls` resolved to next,
    # which on `--pre-tls --rig-only` is the string "--rig-only".
    --pre-tls)
      [[ ${2:-} == "" || ${2:-} == -* ]] && { echo "--pre-tls needs a git ref, and got '${2:-}'" >&2; exit 2; }
      PRE_TLS_REF=$2; shift ;;
    --pre-pin)
      [[ ${2:-} == "" || ${2:-} == -* ]] && { echo "--pre-pin needs a git ref, and got '${2:-}'" >&2; exit 2; }
      PRE_PIN_REF=$2; shift ;;
    --rig-only) MODE=rig ;;
    --windowless) MODE=windowless ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

# ---- the refusals. Every one of them exits before anything is started, so
# they sit ABOVE the EXIT trap and above the transcript: a mistyped lever
# should die as a usage error, not as an almost-empty transcript with a path
# printed for it (qa-lib.sh item 3). scripts/qa-lib-test.sh drives four of these
# refusals and asserts that no transcript lands, and that a refusing run never
# asks which pid holds a port.
qa_unlocked "${WAYLAND_DISPLAY:-wayland-1}" "$REAL_RUNTIME" || { echo "the screen is locked, or its lock cannot be asked (qa_screen_locked); refusing to open a player over a lock prompt" >&2; exit 2; }
for tool in openssl ffmpeg curl python3 ss; do
  command -v "$tool" >/dev/null 2>&1 || { echo "$tool is not on PATH; this scenario needs it" >&2; exit 2; }
done
for port in "$PORT_SELF" "$PORT_CA"; do
  grep -q ":$port " < <(ss -ltn 2>/dev/null) && { echo "port $port is already in use; refusing to disturb whatever holds it" >&2; exit 2; }
done
# S6's stage ref is resolved in BOTH modes, because a typo in it is a usage
# error and a usage error should be reported by the run that was typed, not by
# the next one. The EXPORT is live-mode only: --rig-only asks the plugin nothing
# and has no business unpacking a tree.
PRE_TLS_SHA=$(git -C "$ROOT" rev-parse --short "$PRE_TLS_REF^{commit}" 2>/dev/null) \
  || { echo "--pre-tls '$PRE_TLS_REF' does not resolve to a commit in this repository" >&2; exit 2; }
TREE_LINE=""
if [[ -n $BASELINE ]]; then
  EXPORT_DIR=$(mktemp -d "${TMPDIR:-/tmp}/omarchy-iptv-tls-baseline.XXXXXX") || exit 2
  if ! git -C "$ROOT" archive "$BASELINE" | tar -x -C "$EXPORT_DIR"; then
    echo "could not export $BASELINE" >&2
    rm -rf "$EXPORT_DIR"
    exit 2
  fi
  PLUGIN_ROOT="$EXPORT_DIR"
  TREE_LINE="== baseline tree $BASELINE ($(qa_ref_commit "$ROOT" "$BASELINE")) exported"
fi
PRE_TLS_LINE=""
if [[ $MODE == windowless ]]; then
  PIN_DIR=$(mktemp -d "${TMPDIR:-/tmp}/omarchy-iptv-tls-prepin.XXXXXX") || exit 2
  if ! git -C "$ROOT" archive "$PRE_PIN_REF" | tar -x -C "$PIN_DIR" || [[ ! -f $PIN_DIR/bin/omarchy-iptv ]]; then
    echo "could not export a helper from the --pre-pin tree $PRE_PIN_REF" >&2
    rm -rf "$PIN_DIR"
    exit 2
  fi
  PRE_TLS_LINE="== W9 stage tree $PRE_PIN_REF ($(git -C "$ROOT" rev-parse --short "$PRE_PIN_REF^{commit}")) exported; its own helper composes the adopted player's argv"
elif [[ $MODE != rig ]]; then
  PRE_DIR=$(mktemp -d "${TMPDIR:-/tmp}/omarchy-iptv-tls-pretls.XXXXXX") || exit 2
  if ! git -C "$ROOT" archive "$PRE_TLS_REF" | tar -x -C "$PRE_DIR"; then
    echo "could not export the --pre-tls tree $PRE_TLS_REF" >&2
    rm -rf "$PRE_DIR"
    exit 2
  fi
  # run.sh refuses a tree with no model (Model.mjs and its parts since
  # D-REL-5, Model.js before it), and the stage shell loads the helper from the
  # same place; say so here rather than at the bottom of a transcript.
  if ! qa_model_files "$PRE_DIR" >/dev/null || [[ ! -f $PRE_DIR/bin/omarchy-iptv ]]; then
    echo "the --pre-tls tree $PRE_TLS_REF ($PRE_TLS_SHA) holds no model and bin/omarchy-iptv pair; that is not a plugin tree" >&2
    rm -rf "$PRE_DIR"
    exit 2
  fi
  PRE_TLS_LINE="== S6 stage tree $PRE_TLS_REF ($PRE_TLS_SHA) exported; its own code composes the pre-update player's argv"
fi

# ---- the two flags cleanup is guarded by. F-HARNESS-14: a scenario that
# installed its trap above its refusals killed whatever held its port on a
# refusal that had started nothing -- including on the "port is already in
# use" refusal, which exists to protect exactly that process. HARNESS_STARTED
# is set immediately before our own `--detach`, because a start that half
# succeeds still has to be reaped; SERVER_UP only once OUR listener is
# confirmed on both ports and owned by this shell.
HARNESS_STARTED=0
SERVER_UP=0
SERVER_PID=""
# The pid bash handed us for the server we started, kept apart from SERVER_PID:
# it is OUR child by construction (no setsid, no wrapper), so reaping by this
# number is not the forbidden "listener from $!" -- it is never used to find
# the LISTENER, only to stop a child of ours that started too late to be
# confirmed. Every kill checks the pid is still a child of this shell, so a
# reused pid is never signalled.
OWN_CHILD=""
ours() { [[ -n ${1-} && $(ps -o ppid= -p "$1" 2>/dev/null | tr -d ' ') == "$$" ]]; }
cleanup() {
  (( HARNESS_STARTED )) && "$RUN" reap >/dev/null 2>&1
  # F-HARNESS-32: TERM, a bound, then KILL (qa_stop_pid), behind the same
  # ownership guards -- a pid that is no longer our child is never signalled.
  (( SERVER_UP )) && ours "$SERVER_PID" && qa_stop_pid "$SERVER_PID" 5 "rig server"
  ours "$OWN_CHILD" && qa_stop_pid "$OWN_CHILD" 5 "unconfirmed server child"
  [[ -n $EXPORT_DIR && -d $EXPORT_DIR ]] && rm -rf "$EXPORT_DIR"
  [[ -n $PRE_DIR && -d $PRE_DIR ]] && rm -rf "$PRE_DIR"
  [[ -n $PIN_DIR && -d $PIN_DIR ]] && rm -rf "$PIN_DIR"
  [[ -n $WORK && -d $WORK ]] && rm -rf "$WORK"
  return 0
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

qa_transcript_start tls || exit 2
[[ -n $TREE_LINE ]] && echo "$TREE_LINE"
[[ -n $PRE_TLS_LINE ]] && echo "$PRE_TLS_LINE"
export OMARCHY_IPTV_PLUGIN_ROOT="$PLUGIN_ROOT"
echo "== mode $MODE   plugin tree $PLUGIN_ROOT   scratch $SCRATCH"
[[ $MODE != windowless ]] && echo "== the attacker is https://127.0.0.1:$PORT_SELF (self-signed), the provider is https://127.0.0.1:$PORT_CA (signed by this run's CA)"

ok()  { printf 'PASS %s\n' "$*"; pass=$((pass + 1)); }
bad() { printf 'FAIL %s\n' "$*"; fail=$((fail + 1)); }
# The rig phase's two assertion spellings and the live phase's two. They are
# spelled differently ON PURPOSE: the floor recipes in the footer and in
# scripts/qa-lib-test.sh count them by prefix, and a single spelling could not
# tell the --rig-only floor from the live one. Same arrangement chno-scenario
# uses for `seam` and `check`.
rig()   { checks=$((checks + 1)); if [[ "$2" == "$3" ]]; then ok "$1"; else bad "$1 (got '$2', want '$3')"; fi; }
rigck() { checks=$((checks + 1)); if eval "$2"; then ok "$1"; else bad "$1"; fi; }
is()    { checks=$((checks + 1)); if [[ "$2" == "$3" ]]; then ok "$1"; else bad "$1 (got '$2', want '$3')"; fi; }
ck()    { checks=$((checks + 1)); if eval "$2"; then ok "$1"; else bad "$1"; fi; }

ipc() { "$RUN" ipc "$@" 2>/dev/null; }
# qa_field speaks sentinels: NOSTATE when the IPC did not answer, NOFIELD when
# it answered and the field is absent. "" for both is what made three P14
# assertions pass against a dead shell.
svc() { qa_field "$1" "$(ipc state)"; }

WORK=$(mktemp -d "${TMPDIR:-/tmp}/omarchy-iptv-tls.XXXXXX") || exit 2
chmod 0700 "$WORK"
# The CA path below is handed to mpv INSIDE the mpvArgs setting, which the
# plugin splits on whitespace (Model.splitMpvArgs), and to openssl as argv. A
# path that could act as shell text or carry a space would make S4 and S5 fail
# for a reason that has nothing to do with TLS, so refuse it here and say so.
qa_safe_path "$WORK" || { echo "the work directory $WORK is not a plain absolute path; set TMPDIR somewhere simpler" >&2; exit 2; }
[[ $WORK != *" "* ]] || { echo "the work directory $WORK carries a space; mpvArgs is whitespace-split, so set TMPDIR somewhere simpler" >&2; exit 2; }
if [[ $MODE == windowless ]]; then
  # The whole arm is the rig's: it starts and stops its own servers (children
  # it holds the pids of), its own players (the same) and nothing of the
  # harness, so nothing above this needs reaping and the EXIT trap removes
  # WORK and the stage tree.
  if command -v unshare >/dev/null 2>&1 && unshare -rn true 2>/dev/null; then
    echo "== windowless rig inside unshare -rn (a private network namespace: loopback only)"
    OMARCHY_IPTV_RIG_NETNS=1 unshare -rn python3 -I "$ROOT/tests/tls_pins_rig.py" --tree "$PLUGIN_ROOT" --pre-pin "$PIN_DIR" --work "$WORK"
  else
    echo "== windowless rig on the shared loopback: unshare -rn is refused here, so W11, W12, W19, W20, W21, W24, W25 and W27 are skipped (a baseline player would listen on this machine's interfaces)"
    python3 -I "$ROOT/tests/tls_pins_rig.py" --tree "$PLUGIN_ROOT" --pre-pin "$PIN_DIR" --work "$WORK"
  fi
  rig_rc=$?
  (( rig_rc == 77 )) && exit 77
  exit "$rig_rc"
fi
REQLOG="$WORK/hits.log"
PLAYLIST="$WORK/tls.m3u"
MPV_CONF_DIR="$WORK/mpv"
CA_PEM="$WORK/ca.pem"
CA_KEY="$WORK/ca.key"
SRV_PEM="$WORK/srv.pem"
SRV_KEY="$WORK/srv.key"
EVIL_PEM="$WORK/evil.pem"
EVIL_KEY="$WORK/evil.key"
# The media is cached in the harness fixtures directory, the way
# player-scenario.sh caches its own: generating it is the slowest thing here
# and it is the same bytes every run.
mkdir -p "$SCRATCH/fixtures" || exit 2
MEDIA="$SCRATCH/fixtures/tls-test.ts"

# Requests for ONE segment's channel path. The control requests this script
# makes itself use a different path, so the two can never count as each other.
hits()     { qa_count "^GET [0-9]+ /$TOKEN/$1\\.ts " "$REQLOG"; }
hit_lines() { grep -aE -- "^GET [0-9]+ /$TOKEN/$1\\.ts " "$REQLOG" 2>/dev/null | head -2 | tr '\n' ';'; }
all_hits() { qa_count "^GET [0-9]+ /$TOKEN/s[0-9]+\\.ts " "$REQLOG"; }
ctl_hits() { qa_count "^GET [0-9]+ /$TOKEN/control\\.ts " "$REQLOG"; }
# D-SINK-16. The paced body's two signals, per path: how many pieces of it the
# attacker's kernel ACCEPTED (logged after the flush, so it means bytes left the
# server, not that a write was attempted), and whether the server has seen that
# connection END. `chunks` rising after a close is impossible by construction,
# which is why qa_stream_stopped takes both: a tree that kept the stream fed for
# another two hundred pieces and then closed it must not read as a tree that
# stopped it.
chunks()    { qa_count "^CHUNK [0-9]+ /$TOKEN/$1\\.ts " "$REQLOG"; }
closed()    { qa_count "^CLOSED [0-9]+ /$TOKEN/$1\\.ts " "$REQLOG"; }
# Every GET the ATTACKER answered, whatever the path -- the number S6 brackets
# the adoption with. Per-path counters cannot answer "did anything new reach
# him", and that is the question: a reload issued BEFORE the properties are
# migrated fetches from him again, on a path this script never has to predict.
self_hits() { qa_count "^GET $PORT_SELF /$TOKEN/" "$REQLOG"; }
# Both spellings, and which one fires is not a detail: the server logs
# TLSREFUSED when the handshake raises inside its own wrap_socket and TLSERROR
# when the CLIENT's alert arrives after the server has finished its half, which
# is what TLS 1.3 does here. Measured --rig-only on 2026-10-07: counting
# TLSREFUSED alone saw 0 of the 2 refusals G4 and G5 provoked; counting both saw
# 2 of 2. It is still only REPORTED and never asserted -- a refusal the server
# never notices is a refusal all the same, so the discriminator is the absence of
# a GET.
tls_refusals() { qa_count '^(TLSREFUSED|TLSERROR) ' "$REQLOG"; }
# The listener's pid, from ss -- never from $!. The project's own rule, learned
# when a live pass "killed" a fixture server and found it still serving at the
# next segment.
listener_pid() { ss -ltnp 2>/dev/null | awk -v p=":$1 " '$0 ~ p' | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2; }
# Every mpv bound to THIS scratch socket. The pattern carries the scratch path,
# so it can never match the live session's player, and it appears nowhere in
# this script's own argv, so it can never match the shell running it.
player_pids()  { pgrep -f "input-ipc-server=$SOCK" 2>/dev/null; }
player_count() { player_pids | wc -l | tr -d ' '; }
player_pid()   { player_pids | head -1; }

# A bounded wait that SAYS it gave up (rule 3): no loop here may be the one
# that waits forever.
until_eq() {   # until_eq <want> <secs> <cmd...>
  local want=$1 secs=$2; shift 2
  local i
  for ((i = 0; i < secs * 5; i++)); do
    [[ "$("$@")" == "$want" ]] && return 0
    sleep 0.2
  done
  printf 'gave up after %ss waiting for %s to read %s\n' "$secs" "$*" "$want" >&2
  return 1
}
wait_port() {   # wait_port <port> <up|down> <secs>
  local port=$1 want=$2 secs=$3 i seen
  for ((i = 0; i < secs * 10; i++)); do
    seen=up; grep -q ":$port " < <(ss -ltn 2>/dev/null) || seen=down
    [[ $seen == "$want" ]] && return 0
    sleep 0.1
  done
  printf 'gave up after %ss waiting for port %s to be %s\n' "$secs" "$port" "$want" >&2
  return 1
}
wait_value() {   # wait_value <secs> <python-expr over d>: a REAL answer, not a sentinel
  local secs=$1 expr=$2 i
  for ((i = 0; i < secs * 5; i++)); do
    qa_value "$(svc "$expr")" && return 0
    sleep 0.2
  done
  printf 'gave up after %ss waiting for a real answer to %s\n' "$secs" "$expr" >&2
  return 1
}
wait_log() {   # wait_log <ere> <secs>
  local re=$1 secs=$2 i
  for ((i = 0; i < secs * 10; i++)); do
    grep -qaE -- "$re" "$HARNESS_LOG" 2>/dev/null && return 0
    sleep 0.1
  done
  printf 'gave up after %ss waiting for the harness log to carry %s\n' "$secs" "$re" >&2
  return 1
}
# wait_log_count <ere> <want> <secs>: the NTH occurrence, not the first.
# S6 starts two shells and deliberately does NOT truncate the log between them,
# so the privacy sweep at the end covers the whole adoption rather than half of
# it -- and then `wait_log 'service loaded'` would be satisfied by the line the
# FIRST shell already wrote and let the run race on before the second one is up.
wait_log_count() {
  local re=$1 want=$2 secs=$3 i
  for ((i = 0; i < secs * 10; i++)); do
    (( $(qa_count "$re" "$HARNESS_LOG") >= want )) && return 0
    sleep 0.1
  done
  printf 'gave up after %ss waiting for the harness log to carry %s %s times\n' "$secs" "$re" "$want" >&2
  return 1
}
wait_closed() {   # wait_closed <stem> <secs>: the attacker saw this connection end
  local stem=$1 secs=$2 i
  for ((i = 0; i < secs * 10; i++)); do
    (( $(closed "$stem") > 0 )) && return 0
    sleep 0.1
  done
  # Rule 3, and here the giving up is itself the finding: on a tree that does
  # not migrate, nothing ever closes that connection.
  printf 'gave up after %ss waiting for the attacker to see /%s/%s.ts close\n' "$secs" "$TOKEN" "$stem" >&2
  return 1
}
# tree_launch <pid>: plain | include | neither | NOARGV | NOBUILDER -- whether
# <pid>'s /proc/<pid>/cmdline equals, byte for byte, what the TREE UNDER TEST's
# own mpv_launch_argv composes for this socket in either form (no options file
# or one named). The builder, never launch_verdict; it prints a word only. Run
# -I -B, so no .pyc lands in the tree it loads the helper from.
tree_launch() {
  python3 -I -B - "$PLUGIN_ROOT/bin/omarchy-iptv" "$SOCK" "${1-}" <<'PY'
import importlib.machinery, importlib.util, os, sys
try:
    with open("/proc/%d/cmdline" % int(sys.argv[3]), "rb") as handle:
        argv = [part for part in handle.read().split(b"\0") if part]
except (OSError, ValueError):
    argv = []
if not argv:
    print("NOARGV")
    raise SystemExit(0)
# F-HARNESS-115 (2026-11-16): the one value taken from the live argv is the
# port of the relay pin, `--http-proxy=http://127.0.0.1:<port>`, which the
# kernel chose at the spawn; 0 when the argv holds none (every tree before
# the relay). player-scenario's relay_port reads it the same way.
pins = [a for a in argv if a.startswith(b"--http-proxy=http://127.0.0.1:")]
try:
    port = int(pins[0].rsplit(b":", 1)[1]) if len(pins) == 1 else 0
except ValueError:
    port = 0
try:
    import inspect
    loader = importlib.machinery.SourceFileLoader("omarchy_iptv_tls_launch", sys.argv[1])
    spec = importlib.util.spec_from_loader("omarchy_iptv_tls_launch", loader)
    helper = importlib.util.module_from_spec(spec)
    loader.exec_module(helper)
    # A builder that takes the relay's port is handed the one the player was
    # launched on; an older tree's builder has no such parameter.
    extra = {}
    if port and "relay_port" in inspect.signature(helper.mpv_launch_argv).parameters:
        extra = {"relay_port": port}
    forms = [("plain", helper.mpv_launch_argv(sys.argv[2], [], **extra)), ("include", helper.mpv_launch_argv(sys.argv[2], ["--osd-level=1"], **extra))]
except BaseException:
    print("NOBUILDER")
    raise SystemExit(0)
print(next((name for name, want in forms if [os.fsencode(e) for e in want] == argv), "neither"))
PY
}
# Is the process we staged still the mpv on OUR scratch socket? Not `-d /proc`
# alone: a recycled pid would answer yes. The cmdline has to still name this
# run's socket, which no other process on the machine carries.
staged_alive() {
  local pid=${1-} cmd
  [[ $pid =~ ^[0-9]+$ ]] || return 1
  cmd=$(qa_cmdline "$pid") || return 1
  [[ $cmd == *"input-ipc-server=$SOCK"* ]]
}
# opts_watch <out> <secs> (rc-rao-b, 2026-11-02): S5's other sink since
# D-SINK-47. The user's mpvArgs no longer reach mpv on its command line: the
# helper writes the ones it keeps to a 0600 options file in the runtime
# folder (by a rename, so whole or not at all), the player reads it through
# `--include=`, and the helper removes it once the player answers. So what
# reached mpv is that file, read the moment it exists -- polled every 2 ms
# for at most <secs>, from BEFORE the play, so it cannot come and go unseen.
# One line of WORDS into <out> (0600): whether it was seen, whether its
# `profile` is `evil` and its `tls-ca-file` this run's CA, whether any line
# names `tls-verify`, `no-tls-verify` or a `stream-lavf-o*` option, and the
# option names -- never a value. A file never seen reads `seen:no`, and every
# check that reads this line then fails rather than passing on nothing.
opts_watch() {
  python3 -I - "$SCRATCH/runtime/omarchy-iptv/mpv-args.conf" "$1" "$2" "$CA_PEM" <<'PY'
import os, sys, time
path, out, secs, ca = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
end = time.monotonic() + secs
text = None
while time.monotonic() < end:
    try:
        with open(path, "rb") as handle:
            data = handle.read()
        if data:
            text = data.decode("utf-8", "replace")
            break
    except OSError:
        pass
    time.sleep(0.002)
names, values = [], {}
for line in (text or "").splitlines():
    name, eq, rest = line.partition("=")
    if eq and rest.startswith("%"):
        size, _, tail = rest[1:].partition("%")
        rest = tail[:int(size)] if size.isdigit() else tail
    names.append(name)
    values.setdefault(name, rest)
yes = lambda flag: "yes" if flag else "no"
line = "seen:%s profile-evil:%s ca-file:%s tls-verify:%s no-tls-verify:%s stream-lavf-o:%s names:%s\n" % (
    yes(text is not None), yes(values.get("profile") == "evil"), yes(values.get("tls-ca-file") == ca),
    yes("tls-verify" in names), yes("no-tls-verify" in names),
    yes(any(n.startswith("stream-lavf-o") for n in names)), ",".join(names) or "-")
fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
os.write(fd, line.encode())
os.close(fd)
PY
}
# argv_opts <pid> (rc-rao-b): the player's /proc/<pid>/cmdline as NUL-split
# items (F-HARNESS-46's shape, not qa_cmdline's joined string), counted for
# S5: `--tls-verify=no`, `--no-tls-verify`, every `--stream-lavf-o*` item but
# the pin block's own `--stream-lavf-o-clr` (D-SINK-44), and the user's
# `--profile=evil` and `--tls-ca-file=` -- on a tree before D-SINK-47 the
# user's tokens were delivered there, since then none is. Counts only.
argv_opts() {
  python3 -I - "${1-}" <<'PY'
import sys
try:
    with open("/proc/%d/cmdline" % int(sys.argv[1]), "rb") as handle:
        argv = [part for part in handle.read().split(b"\0") if part]
except (OSError, ValueError):
    argv = []
if not argv:
    print("NOARGV")
    raise SystemExit(0)
print("tvno:%d notv:%d lavf:%d evil:%d ca:%d" % (
    sum(1 for a in argv if a == b"--tls-verify=no"),
    sum(1 for a in argv if a == b"--no-tls-verify"),
    sum(1 for a in argv if a.startswith(b"--stream-lavf-o") and a != b"--stream-lavf-o-clr"),
    sum(1 for a in argv if a == b"--profile=evil"),
    sum(1 for a in argv if a.startswith(b"--tls-ca-file="))))
PY
}

# argv_tls <pid>: where `--tls-verify=yes` stands on a player's argv, read
# ITEM by item off /proc/<pid>/cmdline: "yes:<how many items are exactly
# that token> last:<1 when the final item is exactly it, else 0>", or NOARGV.
# F-HARNESS-52: S5 took these two from qa_cmdline's space-joined string
# (`awk '{print $NF}'` and `grep -o`), so one item whose VALUE ended in
# " --tls-verify=yes" -- MPV_ARG_RE allows spaces after the `=` -- read as
# both layers. argv_opts above is the shape. scripts/qa-lib-test.sh runs this
# function, taken out of this file.
argv_tls() {
  python3 -I - "${1-}" <<'PY'
import sys
try:
    with open("/proc/%d/cmdline" % int(sys.argv[1]), "rb") as handle:
        argv = [part for part in handle.read().split(b"\0") if part]
except (OSError, ValueError):
    argv = []
if not argv:
    print("NOARGV")
    raise SystemExit(0)
token = b"--tls-verify=yes"
print("yes:%d last:%d" % (sum(1 for a in argv if a == token), 1 if argv[-1] == token else 0))
PY
}

# ---- the certificates. Three openssl runs, every argument a literal or a path
# this run created: no shell text is composed out of anything (rule 2).
#
# Both leaf certificates carry the SAME subject and the SAME subjectAltName,
# and that is the whole point of the pair: the ONLY thing that differs is who
# signed them, so a refusal can only be about the trust chain. The SAN carries
# IP:127.0.0.1 and, belt and braces, DNS:127.0.0.1 as well -- OpenSSL checks an
# IP literal through a different path from a DNS name depending on how the
# client asks, and a scenario that failed because of the shape of its own SAN
# would read as a failure of the fix.
cat >"$WORK/leaf.ext" <<'EXT'
basicConstraints = critical,CA:FALSE
extendedKeyUsage = serverAuth
subjectAltName = IP:127.0.0.1, DNS:localhost, DNS:127.0.0.1
EXT
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -sha256 \
  -keyout "$CA_KEY" -out "$CA_PEM" \
  -subj "/CN=omarchy-iptv tls-scenario CA $TOKEN" \
  -addext "basicConstraints=critical,CA:TRUE" >/dev/null 2>&1 \
  || { echo "openssl could not make the CA" >&2; exit 2; }
openssl req -newkey rsa:2048 -nodes -sha256 \
  -keyout "$SRV_KEY" -out "$WORK/srv.csr" -subj "/CN=127.0.0.1" >/dev/null 2>&1 \
  || { echo "openssl could not make the server request" >&2; exit 2; }
openssl x509 -req -in "$WORK/srv.csr" -CA "$CA_PEM" -CAkey "$CA_KEY" -CAcreateserial \
  -days 1 -sha256 -extfile "$WORK/leaf.ext" -out "$SRV_PEM" >/dev/null 2>&1 \
  || { echo "openssl could not sign the server certificate" >&2; exit 2; }
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -sha256 \
  -keyout "$EVIL_KEY" -out "$EVIL_PEM" -subj "/CN=127.0.0.1" \
  -addext "basicConstraints=critical,CA:FALSE" \
  -addext "extendedKeyUsage=serverAuth" \
  -addext "subjectAltName=IP:127.0.0.1,DNS:localhost,DNS:127.0.0.1" >/dev/null 2>&1 \
  || { echo "openssl could not make the self-signed certificate" >&2; exit 2; }
chmod 0600 "$CA_KEY" "$SRV_KEY" "$EVIL_KEY" 2>/dev/null

# G1/G2: the chain, before any of it is pointed at the plugin. `openssl verify`
# with no -CAfile uses the system store, which is where the second half of G2
# comes from: a certificate nobody signed is refused by a verifier that has not
# been handed our CA.
openssl verify -CAfile "$CA_PEM" "$SRV_PEM" >/dev/null 2>&1; srv_chain=$?
openssl verify "$EVIL_PEM" >/dev/null 2>&1; evil_chain=$?
rig "G1 the CA this run generated really signs the server certificate" "$srv_chain" "0"
rigck "G2 and the attacker's self-signed certificate verifies against nothing in the system store" '(( evil_chain != 0 ))'

# ---- the media. Cached between runs; 60 s so that a player which reaches the
# bytes stays up long enough to be read off /proc, rather than racing its own
# end-of-file.
if [[ ! -s $MEDIA ]]; then
  echo "== generating the test stream (ffmpeg, 60 s, cached at $MEDIA for later runs)"
  timeout 180 ffmpeg -loglevel error -y -f lavfi -i "testsrc=size=320x240:rate=15" \
    -f lavfi -i "sine=frequency=440:sample_rate=22050" -t 60 \
    -c:v libx264 -preset ultrafast -pix_fmt yuv420p -c:a aac -b:a 32k -f mpegts "$MEDIA" >/dev/null 2>&1 \
    || { echo "ffmpeg could not generate the test stream" >&2; exit 2; }
fi
MEDIA_BYTES=$(stat -c '%s' "$MEDIA" 2>/dev/null || echo 0)

# ---- the attacker's own view: one process, two TLS listeners, one hit log.
#
# It answers every GET with the media and writes one line per request. The
# Authorization header is logged as a BOOLEAN: the whole finding is that a
# successful handshake hands this server the credential, and a scenario that
# wrote the credential into its own evidence file would be the same leak one
# layer along (rule 5). A handshake that fails is logged too, best effort and
# never asserted on -- under TLS 1.3 the client's refusal can arrive as an
# alert the server sees late or not at all, so the DISCRIMINATOR is the absence
# of a GET, not the presence of a refusal line.
#
# D-SINK-16 adds ONE behaviour to it, for the two paths named in PACED: the body
# is written in pieces, PACE_SECS apart, with no Content-Length (HTTP/1.0, so the
# response is close-delimited), and the server logs a line per piece it got onto
# the wire and one when the connection ends. That is how S6 can ask whether an
# already-open stream went on being fed -- the question a single-write response
# cannot answer at all. The END is noticed one or two pieces late and that is
# TCP, not a defect: a client that closes its socket does not fail our next
# write, it fails the one after, once the peer's RST has come back. G9/G10 are
# the display-free observation that both signals fire.
cat >"$WORK/tls_server.py" <<'PY'
import http.server
import socketserver
import ssl
import sys
import threading
import time

LOG = sys.argv[1]
MEDIA = sys.argv[2]
PACED = [name for name in sys.argv[3].split(",") if name]
PACE = float(sys.argv[4])
CHUNKS = int(sys.argv[5])
PARTS = int(sys.argv[6])
SPECS = sys.argv[7:]
LOCK = threading.Lock()


def log(line):
    with LOCK:
        with open(LOG, "a") as handle:
            handle.write(line + "\n")
            handle.flush()


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def _record(self, method):
        port = self.server.server_address[1]
        auth = "yes" if self.headers.get("Authorization") else "no"
        log("%s %d %s UA=%s AUTH=%s"
            % (method, port, self.path, self.headers.get("User-Agent") or "-", auth))

    def _paced(self, data):
        """A response that is still arriving minutes after it started.

        No Content-Length: the protocol version is HTTP/1.0, so the body runs
        until the connection closes, which is what a live stream looks like and
        what lets this one be interrupted. One CHUNK line per piece the kernel
        accepted, logged AFTER the flush; one CLOSED line carrying how many
        pieces got out, whether the loop finished or the write raised.
        """
        port = self.server.server_address[1]
        size = max(1, len(data) // PARTS)
        self.send_response(200)
        self.send_header("Content-Type", "video/mp2t")
        self.end_headers()
        wrote = 0
        try:
            for index in range(CHUNKS):
                part = index % PARTS
                start = part * size
                end = len(data) if part == PARTS - 1 else min(len(data), (part + 1) * size)
                self.wfile.write(data[start:end])
                self.wfile.flush()
                wrote += 1
                log("CHUNK %d %s %d" % (port, self.path, wrote))
                time.sleep(PACE)
        except Exception:
            pass
        log("CLOSED %d %s %d" % (port, self.path, wrote))

    def do_GET(self):
        self._record("GET")
        try:
            with open(MEDIA, "rb") as handle:
                data = handle.read()
        except OSError:
            self.send_error(500)
            return
        if self.path.rsplit("/", 1)[-1] in PACED:
            self._paced(data)
            return
        self.send_response(200)
        self.send_header("Content-Type", "video/mp2t")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except Exception:
            pass

    def do_HEAD(self):
        self._record("HEAD")
        self.send_response(200)
        self.send_header("Content-Type", "video/mp2t")
        self.end_headers()

    def log_message(self, *args):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    context = None

    def get_request(self):
        conn, addr = self.socket.accept()
        try:
            return self.context.wrap_socket(conn, server_side=True), addr
        except Exception as exc:
            log("TLSREFUSED %d %s" % (self.server_address[1], type(exc).__name__))
            try:
                conn.close()
            except Exception:
                pass
            raise OSError("tls handshake refused")

    def handle_error(self, request, client_address):
        log("TLSERROR %d" % (self.server_address[1],))


def serve(port, cert, key):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    server = Server(("127.0.0.1", port), Handler)
    server.context = context
    server.serve_forever()


threads = []
for index in range(0, len(SPECS), 3):
    port, cert, key = int(SPECS[index]), SPECS[index + 1], SPECS[index + 2]
    thread = threading.Thread(target=serve, args=(port, cert, key), daemon=True)
    thread.start()
    threads.append(thread)
for thread in threads:
    thread.join()
PY
: >"$REQLOG"
chmod 0600 "$REQLOG"
python3 "$WORK/tls_server.py" "$REQLOG" "$MEDIA" \
  "$PACED_PATHS" "$PACE_SECS" "$STREAM_CHUNKS" "$STREAM_PARTS" \
  "$PORT_SELF" "$EVIL_PEM" "$EVIL_KEY" \
  "$PORT_CA" "$SRV_PEM" "$SRV_KEY" >/dev/null 2>&1 &
OWN_CHILD=$!
# On every exit from here down, the trap reaps OWN_CHILD while it is still
# ours: a server that binds after this window must not be left holding a port
# for the next run to refuse as foreign.
wait_port "$PORT_SELF" up 5 || { echo "the attacker's listener never came up on $PORT_SELF" >&2; exit 2; }
wait_port "$PORT_CA" up 5   || { echo "the provider's listener never came up on $PORT_CA" >&2; exit 2; }
pid_self=$(listener_pid "$PORT_SELF")
pid_ca=$(listener_pid "$PORT_CA")
# Ours only if this shell is its parent and one process holds both: a listener
# somebody else bound between the preflight check and ours is NOT remembered,
# and is therefore never signalled.
if ! ours "$pid_self" || [[ -z $pid_ca || $pid_ca != "$pid_self" ]]; then
  echo "ports $PORT_SELF/$PORT_CA are held by pid ${pid_self:-?}/${pid_ca:-?}, not by one child of this run; leaving them alone" >&2
  exit 2
fi
SERVER_PID=$pid_self
SERVER_UP=1
echo "== the rig is up: pid $SERVER_PID holds $PORT_SELF and $PORT_CA, media $MEDIA_BYTES bytes"

# G3..G6: does the rig DISCRIMINATE? Four curls, every one of them a client
# that verifies the way the plugin's own helper already does, so these also say
# what `curl` said in the lead's control: refused without the CA, accepted with
# it. The control path is used so these never count as a stream hit.
# "<exit> <http_code>". Both halves, because they fail differently and the
# difference is the evidence: 60 is curl's "peer certificate was not OK", which
# is a REFUSAL, while 7 would be "nothing is listening" -- and a check that
# accepted any non-zero exit would read a dead server as a successful refusal.
# G3 and G6 are what keep that honest from the other side: they demand 200 on
# the same two ports.
curl_code() {   # curl_code <url> <extra curl args...>
  local url=$1; shift
  local out status
  out=$(curl -s -o /dev/null -A "tls-scenario" -m 20 -w '%{http_code}' "$@" "$url" 2>/dev/null)
  status=$?
  printf '%s %s\n' "$status" "$out"
}
CTL_PATH="/$TOKEN/control.ts"
rig "G3 a client that trusts this run's CA fetches the provider's stream" \
   "$(curl_code "https://127.0.0.1:$PORT_CA$CTL_PATH" --cacert "$CA_PEM")" "0 200"
rig "G4 and a client that does NOT name the CA refuses it, so this CA is in no system store" \
   "$(curl_code "https://127.0.0.1:$PORT_CA$CTL_PATH")" "60 000"
rig "G5 a verifying client refuses the attacker's self-signed certificate" \
   "$(curl_code "https://127.0.0.1:$PORT_SELF$CTL_PATH")" "60 000"
rig "G6 and the attacker's server does serve the stream to a client that stops verifying" \
   "$(curl_code "https://127.0.0.1:$PORT_SELF$CTL_PATH" -k)" "0 200"
# G7/G8: the counter itself. Without these, every zero below could be a
# mis-spelled grep rather than a refusal.
rigck "G7 the hit log attributes what the server answered (control: $(ctl_hits) control GETs, $(tls_refusals) refused handshakes)" \
   '(( $(ctl_hits) >= 2 ))'
rig "G8 and no channel path has been fetched by anything yet" "$(all_hits)" "0"
# G9/G10: the paced body's two signals, fired here where no display is needed,
# on a control path of their own so neither can be counted as a channel hit
# (`all_hits` and `ctl_hits` both ignore it, which is why G8 above still reads 0
# and is asserted BEFORE these run). This is the whole mechanism S6's "the
# already-open stream stopped being fed" is read from: without it, that check
# would rest on a signal nobody had ever seen fire. The curl is capped well
# inside the body's length -- `-m 4` overrides curl_code's own `-m 20` because it
# lands later on the command line -- so it is a client that WALKS AWAY mid-stream,
# which is exactly what an adopted player's reload does to this connection.
stage_ctl=$(curl_code "https://127.0.0.1:$PORT_SELF/$TOKEN/stagectl.ts" -k -m 4)
rigck "G9 the paced body really streams: $(chunks stagectl) pieces reached a client that read for 4 s (curl said '$stage_ctl', 28 is its timeout)" \
   '(( $(chunks stagectl) >= 2 ))'
wait_closed stagectl 10 || true
rig "G10 and the attacker SEES that connection end when the client walks away, which is the signal S6 reads" \
   "$(closed stagectl)" "1"

if [[ $MODE == rig ]]; then
  (( SERVER_UP )) && ours "$SERVER_PID" && qa_stop_pid "$SERVER_PID" 5 "rig server"
  wait_port "$PORT_SELF" down 5 || true
  wait_port "$PORT_CA" down 5 || true
  echo "teardown: $(ss -ltn 2>/dev/null | grep -cE ":($PORT_SELF|$PORT_CA) ") of 2 ports still listening"
  # The floor, --rig-only half. Recipe in the footer; scripts/qa-lib-test.sh
  # asserts it matches what this file actually has. This line is INDENTED on
  # purpose: both recipes count assertions by prefix at column zero, so a floor
  # line must not count itself.
  # 8 -> 10: G9 and G10, the paced body D-SINK-16 reads an already-open stream
  # from. They belong in the rig half because they need no display and no player.
  EXPECTED_CHECKS=10
  ran=$checks
  rig "the rig ran every check it has" "$ran" "$EXPECTED_CHECKS"
  printf '\n== summary (--rig-only, the plugin was not asked anything): %d passed, %d failed, %d assertions executed\n' \
    "$pass" "$fail" "$checks"
  (( fail == 0 )) || exit 1
  exit 0
fi

# ---- the mpv config the profile cases need, in a directory mpv alone reads.
mkdir -p "$MPV_CONF_DIR" && chmod 0700 "$MPV_CONF_DIR" || exit 2
{
  printf '# scripts/dev-harness/tls-scenario.sh, D-SINK-13. Written per run, deleted with it.\n'
  printf '# The global section is EMPTY on purpose: S1 and S4 must be unaffected by\n'
  printf '# this file existing at all.\n'
  printf '\n[evil]\n'
  printf '# The bypass the lead measured: a profile is a later command-line token\n'
  printf '# carrying arbitrary options, so this beats --tls-verify=yes in the base argv\n'
  printf '# and loses to the same token re-asserted after the user arguments.\n'
  printf 'tls-verify=no\n'
  printf '\n[good]\n'
  printf '# The control. On a verifying tree the CA-signed stream can only play if mpv\n'
  printf '# read THIS file and applied THIS profile.\n'
  printf 'tls-ca-file=%s\n' "$CA_PEM"
} >"$MPV_CONF_DIR/mpv.conf"
chmod 0600 "$MPV_CONF_DIR/mpv.conf"
export MPV_HOME="$MPV_CONF_DIR"

# ---- the playlist: one channel per segment, each pointed at the server that
# segment needs -- S1 and S3 at the attacker, S2, S4 and S5 at the provider --
# and each on its own path, which is how the hit log attributes per segment.
# Every channel carries the same provider header, so a logged GET shows the
# header reaching the attacker along with the URL.
channel() {   # channel <n> <port>
  printf '#EXTINF:-1 tvg-id="s%d" group-title="TLS",TLS Probe %d\n' "$1" "$1"
  printf '#EXTVLCOPT:http-user-agent=%s\n' "$PROBE_UA"
  printf 'https://%s:%s@127.0.0.1:%d/%s/s%d.ts\n' "$CRED_USER" "$CRED_PASS" "$2" "$TOKEN" "$1"
}
{
  printf '#EXTM3U\n'
  channel 1 "$PORT_SELF"
  channel 2 "$PORT_CA"
  channel 3 "$PORT_SELF"
  channel 4 "$PORT_CA"
  channel 5 "$PORT_CA"
  # S6, D-SINK-16. s6 is the channel the PRE-UPDATE player is left holding: the
  # attacker's server, and its path is one of PACED_PATHS, so the body is still
  # arriving when the upgraded shell adopts it. s7 is the zap AFTER the adoption
  # -- the new URL and the new provider headers going into that same process,
  # which is the maintainer's sentence. s8 is the control that must play on both
  # trees, so a zero on s7 is a refusal rather than a dead rig.
  channel 6 "$PORT_SELF"
  channel 7 "$PORT_SELF"
  channel 8 "$PORT_CA"
} >"$PLAYLIST"
chmod 0600 "$PLAYLIST"

: >"$LOG"

# segment <mpvArgs>: a fresh harness with those user arguments in force.
# mpvArgs reaches the service through the environment the fake bar entry reads
# (shell.qml's seedBarEntry), which is why each segment is its own shell: the
# setting is read at launch, and a fresh start also means no failure mark from
# the previous segment can decide this one.
segment() {
  local args=$1
  "$RUN" reap >/dev/null 2>&1
  : >"$HARNESS_LOG"
  export OMARCHY_IPTV_MPV_ARGS="$args"
  HARNESS_STARTED=1
  "$RUN" --detach --timeout 0 --playlist "$PLAYLIST" >>"$LOG" 2>&1 || return 1
  wait_log 'service loaded' 20 || return 1
  until_eq "$EXPECT_CHANNELS" 20 svc "d['channels']" || {
    # The shell can be alive and UNREACHABLE, and then every `svc` answers
    # NOSTATE and the cause is in the shell's own log rather than in ours. Seen
    # on 2026-10-07 with OMARCHY_IPTV_HARNESS_DIR set deep under /tmp:
    # quickshell's ipc.sock went past the 108-byte sockaddr_un limit, so
    # `Failed to start IPC server on path ...` and nothing could be asked. Print
    # the shell's errors rather than making the operator go looking.
    printf 'the shell is up but did not answer; its own errors:\n' >&2
    grep -a 'ERROR' "$HARNESS_LOG" 2>/dev/null | head -3 >&2
    return 1
  }
  return 0
}

# outcome <id> <stem> <secs>: what the ATTACKER saw, in one word -- `played`,
# `refused` or `undecided`. The DECISION is qa_outcome in scripts/qa-lib.sh,
# which scripts/qa-lib-test.sh calls for real without a display; what is here is
# only the bounded poll that feeds it. `undecided` is what the poll reports when
# neither signal arrives, and it is never a pass: a zero measured after a
# timeout says nothing about a refusal.
outcome() {
  local id=$1 stem=$2 secs=$3 i verdict
  for ((i = 0; i < secs * 5; i++)); do
    verdict=$(qa_outcome "$(hits "$stem")" "$(svc "d['failedAt'].get('$id')")")
    [[ $verdict == undecided ]] || { printf '%s\n' "$verdict"; return 0; }
    sleep 0.2
  done
  printf 'undecided\n'
  printf 'gave up after %ss: neither a GET of /%s/%s.ts nor a failure verdict for %s\n' \
    "$secs" "$TOKEN" "$stem" "$id" >&2
  return 1
}
# One line of context per segment, printed always, so a red run says what it
# saw rather than only that it was unhappy. No URL and no credential: the host
# is in the header line above and the path identifies the segment. `lastError`
# is redacted at its source (Model.redactUrls) and S1 asserts that for real;
# the stderr tail is reported as a LINE COUNT rather than quoted, because this
# script's own stdout is a sink and a tail quoted here would be a second copy
# of whatever mpv said about the address.
segment_info() {
  printf '   info %s: hits=%s playing=%s player=%s failedAt=%s stderrLines=%s lastError=%s\n' \
    "$1" "$(hits "$2")" "$(svc "d['playing']")" "$(player_count)" \
    "$(svc "d['failedAt'].get('t:$2')")" "$(svc "len(d['playerStderr'])")" "$(svc "d['lastError']")"
}

# ============================================================== S1, the plain case
echo "== S1 the attacker's certificate, no user mpvArgs: the stream must be REFUSED"
segment "" || bad "S1 the harness did not come up (see $LOG)"
ipc play "t:s1" >/dev/null
s1_outcome=$(outcome "t:s1" s1 40)
s1_hits=$(hits s1)
wait_value 10 "d['lastError']" || true
s1_err=$(svc "d['lastError']")
segment_info S1 s1
is "S1 the attacker's stream was REFUSED, not played" "$s1_outcome" "refused"
is "S1 and the attacker's log holds no GET of it" "$s1_hits" "0"
until_eq 0 15 player_count || true
is "S1 no player is left behind by the refusal" "$(player_count)" "0"
ck "S1 a reason was recorded and it carries no credential" \
   'qa_value "$s1_err" && [[ "$s1_err" != *"$CRED_PASS"* && "$s1_err" != *"$CRED_USER:"* ]]'

# ============================================================== S2, the control for S3
# It runs BEFORE the case it de-vacuums, which is the lead's own discipline in
# the addendum ("positive control first, because without it the next rows prove
# nothing"): if mpv never read the scratch config, S3's refusal would be a
# refusal of nothing in particular.
echo "== S2 control: the CA named ONLY inside an mpv profile. If this plays, the config was read"
segment "--profile=good" || bad "S2 the harness did not come up (see $LOG)"
ipc play "t:s2" >/dev/null
s2_outcome=$(outcome "t:s2" s2 40)
s2_hits=$(hits s2)
segment_info S2 s2
is "S2 the provider's stream PLAYS with the CA named through a profile" "$s2_outcome" "played"
ck "S2 and the provider's log holds the GET (control: $s2_hits)" '(( s2_hits >= 1 ))'
[[ $s2_outcome == played ]] || echo "WARNING: S2 did not play, so mpv may not have read $MPV_CONF_DIR/mpv.conf at all -- and then S3 below is VACUOUS: it may be refusing because no profile was ever applied, not because the trailing token beat one. Diagnose this before reading S3 either way."

# ============================================================== S3, the profile bypass
echo "== S3 the attacker again, with user mpvArgs --profile=evil and a profile that says tls-verify=no"
segment "--profile=evil" || bad "S3 the harness did not come up (see $LOG)"
ipc play "t:s3" >/dev/null
s3_outcome=$(outcome "t:s3" s3 40)
s3_hits=$(hits s3)
segment_info S3 s3
is "S3 the profile did not reopen the hole: still REFUSED" "$s3_outcome" "refused"
is "S3 and still no GET in the attacker's log" "$s3_hits" "0"

# ============================================================== S4, the documented escape
echo "== S4 the documented escape: --tls-ca-file on argv, unreserved, against the signed certificate"
segment "--tls-ca-file=$CA_PEM" || bad "S4 the harness did not come up (see $LOG)"
ipc play "t:s4" >/dev/null
s4_outcome=$(outcome "t:s4" s4 40)
s4_hits=$(hits s4)
segment_info S4 s4
is "S4 a provider with a private CA can still be watched" "$s4_outcome" "played"
ck "S4 and the stream really was fetched (control: $s4_hits)" '(( s4_hits >= 1 ))'

# ============================================================== S5, the reservation and the argv
echo "== S5 the reservation and the composed argv, read off the player that is playing"
segment "--tls-verify=no --no-tls-verify --stream-lavf-o=tls_verify=0 --profile=evil --tls-ca-file=$CA_PEM" \
  || bad "S5 the harness did not come up (see $LOG)"
rm -f -- "$WORK/s5.opts"
opts_watch "$WORK/s5.opts" 45 >/dev/null 2>&1 &
s5_watch=$!
ipc play "t:s5" >/dev/null
s5_outcome=$(outcome "t:s5" s5 40)
s5_hits=$(hits s5)
s5_pid=$(player_pid)
# The watcher ends when it has read the file, or at its own 45 s; bounded
# here as well, and it says when it gave up.
for ((i = 0; i < 120; i++)); do kill -0 "$s5_watch" 2>/dev/null || break; sleep 0.5; done
kill -0 "$s5_watch" 2>/dev/null && { printf 'gave up after 60s waiting for the options-file watcher\n' >&2; qa_signal_child TERM "$s5_watch"; }
wait "$s5_watch" 2>/dev/null
s5_opts=$(cat "$WORK/s5.opts" 2>/dev/null)
s5_argv=$(argv_opts "$s5_pid")
printf '   info S5: options file %s; argv %s\n' "${s5_opts:-NONE}" "$s5_argv"
# qa_cmdline refuses an EMPTY pid: /proc//cmdline is /proc/cmdline, and six
# S-03 sweeps once compared their secrets against the KERNEL command line and
# passed.
s5_cmd=$(qa_cmdline "$s5_pid")
# F-HARNESS-52: the position and the count are read item by item (argv_tls),
# not from the joined string above, which a value with a space in it forges.
s5_tls=$(argv_tls "$s5_pid")
s5_yes=0; [[ $s5_tls =~ ^yes:([0-9]+)\ last:[01]$ ]] && s5_yes=${BASH_REMATCH[1]}
segment_info S5 s5
is "S5 the escape survives the hostile profile and the reserved tokens" "$s5_outcome" "played"
ck "S5 the stream was fetched (control: $s5_hits)" '(( s5_hits >= 1 ))'
# The positive control. Without it every sweep below is a statement about a
# string nobody has established is the player's argv.
ck "S5 the player's command line was actually read" '[[ -n "$s5_cmd" && "$s5_cmd" == *"input-ipc-server=$SOCK"* ]]'
# Where the user's tokens reach mpv: the options file since D-SINK-47
# (0.16.0), the argv before it (so a `--baseline` at 0.13.0-0.15.0 still
# reads its own delivery). Seen in neither place, nothing below is about
# what mpv was given, and every check that reads this fails.
s5_seen=no
[[ $s5_opts == "seen:yes "* || $s5_argv == *" evil:1 "* ]] && s5_seen=yes
ck "S5 the user's tokens were caught where they reach mpv (the options file it reads since D-SINK-47, the argv before), so the checks below read what reached mpv" '[[ $s5_seen == yes ]]'
ck "S5 the hostile profile really was delivered to mpv (control for S3)" '[[ $s5_opts == *" profile-evil:yes "* || $s5_argv == *" evil:1 "* ]]'
ck "S5 the CA file really was delivered to mpv (control for S4)" '[[ $s5_opts == *" ca-file:yes "* || $s5_argv == *" ca:1"* ]]'
ck "S5 layer 3: --tls-verify=no never reached mpv, by the file or the argv" '[[ $s5_seen == yes && $s5_opts == *" tls-verify:no "* && $s5_argv == "tvno:0 "* ]]'
ck "S5 layer 3: --no-tls-verify never reached mpv either" '[[ $s5_seen == yes && $s5_opts == *" no-tls-verify:no "* && $s5_argv == *" notv:0 "* ]]'
# D-SINK-13 layer 5, the bypass the trailing token CANNOT reach and so the one
# the reserved list has to. `--stream-lavf-o` forwards key=value to
# libavformat for the stream, and FFmpeg's own AVOption `tls_verify` is a
# different knob reaching the same place: measured by the lead on 2026-10-07
# with BOTH tls-verify tokens in place, `--stream-lavf-o=tls_verify=0` PLAYED
# the attacker's self-signed stream, with the GET in the attacker's own log.
# Found by all three reviewers of the round, against a fix already measured
# working. Asserted on the argv the player is actually running, like its
# siblings above.
ck "S5 layer 5: --stream-lavf-o never reached mpv, which the trailing token could not have stopped" '[[ $s5_seen == yes && $s5_opts == *" stream-lavf-o:no "* && $s5_argv == *" lavf:0 "* ]]'
is "S5 layer 2: the LAST item of the composed argv re-asserts verification ($s5_tls)" "${s5_tls##* }" "last:1"
ck "S5 layer 1 and 2 are both there: $s5_yes occurrences of --tls-verify=yes" '(( s5_yes >= 2 ))'
# D-SINK-102: every item but the deny-all relay pin (qa_cmdline_sans_relay_pin).
s5_swept=$(qa_cmdline_sans_relay_pin "$s5_pid")
ck "S5 and S-03 still holds: no URL but the relay pin and no credential on the argv" \
   '[[ -n "$s5_swept" && "$s5_swept" != *"://"* && "$s5_cmd" != *"$CRED_PASS"* ]]'
wait_log 'ignoring mpvArgs tokens' 10 || true
# By option NAME: since D-SINK-24 the line names a refused token's option and
# never its value (Model.mpvRejectedLine), so `--tls-verify=no` reads
# `--tls-verify` there (rc-rao-b; the old pattern wanted the value, which no
# tree since then prints). A `--baseline` before it printed the token whole,
# and that line names both spellings too, so both forms are heard.
s5_warn=$(qa_count 'ignoring mpvArgs tokens:(.* )? ?--tls-verify(=no)?( .*)? --no-tls-verify( |$)' "$HARNESS_LOG")
ck "S5 layer 3 is HEARD: the shell names both refused spellings in its log" '(( s5_warn >= 1 ))'

# ============================================================== S6, the adoption case
# D-SINK-16. Everything above asks what a player is LAUNCHED with. This asks what
# happens to one that was already running, which is the maintainer's second
# finding against the same sink and the one our own D-PLY-25 undersold.
#
# Two shells, in the order a user met them. NOTE what is deliberately NOT done
# between them: no `run.sh reap`, no `--keep`-less start (that would delete
# $SCRATCH/runtime/omarchy-iptv and with it the socket the player is bound to),
# and no injection of any kind. The upgraded shell finds the player the way the
# real one does -- `player probe` on the socket, applyProbe on the reply -- or it
# does not find it, and then this segment says so instead of quietly passing.
echo "== S6 D-SINK-16: a player launched BEFORE the update, adopted through the real reattach path, and then fed"
echo "== S6 stage shell: tree $PRE_TLS_REF ($PRE_TLS_SHA), which composes its own pre-update argv"
"$RUN" reap >/dev/null 2>&1
: >"$HARNESS_LOG"
# The CA is in the user's own mpvArgs for BOTH shells, so the control channel s8
# can play on either tree and on either player -- the adopted one, launched by
# the stage tree, or a replacement the upgraded shell spawns. It says nothing
# about the attacker, whose certificate this CA did not sign (G2, G5).
export OMARCHY_IPTV_MPV_ARGS="--tls-ca-file=$CA_PEM"
export OMARCHY_IPTV_PLUGIN_ROOT="$PRE_DIR"
HARNESS_STARTED=1
"$RUN" --detach --timeout 0 --playlist "$PLAYLIST" >>"$LOG" 2>&1 || bad "S6 the stage harness did not come up (see $LOG)"
wait_log_count 'service loaded' 1 20 || bad "S6 the stage shell never loaded"
until_eq "$EXPECT_CHANNELS" 20 svc "d['channels']" || bad "S6 the stage shell never parsed the playlist"
ipc play "t:s6" >/dev/null
s6_stage=$(outcome "t:s6" s6 40)
stage_pid=$(player_pid)
stage_cmd=$(qa_cmdline "$stage_pid")
segment_info S6stage s6
# The stage, graded before the upgrade touches anything. The first of these is
# also the positive control for the second: a cmdline nobody managed to read
# would make "no TLS token on it" true of nothing at all (the qa_cmdline note:
# an empty pid reads /proc/cmdline and six S-03 sweeps once passed against the
# KERNEL command line).
ck "S6 the staged player was launched the pre-update way: its own argv names this socket and carries no tls-verify and no stream-lavf-o of any spelling" \
   '[[ -n "$stage_cmd" && "$stage_cmd" == *"input-ipc-server=$SOCK"* && "$stage_cmd" != *"--tls-verify"* && "$stage_cmd" != *"--no-tls-verify"* && "$stage_cmd" != *"--stream-lavf-o"* ]]'
is "S6 and it really did fetch the attacker's stream, which is the exposure as it stood before the upgrade" "$s6_stage" "played"
# Read immediately before the upgrade, so everything after is attributable to it.
self_before=$(self_hits)
stage_chunks_before=$(chunks s6)
echo "== S6 the upgrade: the stage shell is stopped the way \`omarchy restart shell\` stops the real one, and the player is left alone"
"$RUN" shell-stop >>"$LOG" 2>&1 || bad "S6 the stage shell would not stop"
# Without this the whole segment is vacuous: a player that died with its own
# shell is not a player anybody adopts, and it is also what makes "gone" below
# mean the UPGRADED shell. The stream has STREAM_CHUNKS * PACE_SECS seconds
# still to run, so nothing here is near the end of its file.
ck "S6 the staged player survived its shell going away, so there is something to adopt" \
   'staged_alive "$stage_pid"'
export OMARCHY_IPTV_PLUGIN_ROOT="$PLUGIN_ROOT"
HARNESS_STARTED=1
"$RUN" --detach --timeout 0 --keep --playlist "$PLAYLIST" >>"$LOG" 2>&1 || bad "S6 the upgraded harness did not come up (see $LOG)"
wait_log_count 'service loaded' 2 20 || bad "S6 the upgraded shell never loaded"
# The adoption itself. The DECISION is qa_adopted in scripts/qa-lib.sh, which
# scripts/qa-lib-test.sh calls for real with no display, including the two
# natural ways to write it that pass a run where nothing was adopted; what is
# here is the bounded poll that feeds it. It stops at the first real answer
# rather than sleeping, because on a tree that migrates and then re-establishes
# the channel the player's own life is short: `pid` is the window before the
# refused reload takes it, `gone` is after.
# F-HARNESS-94 (2026-12-29): the staged player is another build's launch, so
# the upgraded shell REPLACES it, and a witness whose first poll came after
# the replacement's own player was named read `other` and stopped, a red run
# over a shell that did the right thing. So the witness also reads what the
# shell SAID (s6_log_replaced: exactly one replacement line, no rejection
# line) and hands it to qa_adopted, which answers `replaced` for a different
# pid only with the staged player gone and that reading. A different pid
# beside a LIVE staged player is still `other` at once. One beside a dead
# staged player and no replacement line yet is waited on, since the line
# and the pid are written by different processes, and is `other` at the
# bound. The reported pid is read BEFORE the staged player is looked at, so
# a player that dies between the two reads is never read as alive beside
# its own replacement.
S6_RESTART_LINE='restarting a player another build of this plugin started'
S6_REJECT_LINES='found a player this shell cannot identify, stopping it|the player is not answering, stopping it'
s6_log_replaced() {
  [[ $(qa_count "$S6_RESTART_LINE" "$HARNESS_LOG") -eq 1 && $(qa_count "$S6_REJECT_LINES" "$HARNESS_LOG") -eq 0 ]]
}
adopt_witness() {
  local secs=$1 i verdict alive replaced reported last=none
  for ((i = 0; i < secs * 10; i++)); do
    reported=$(svc "d['pip']['playerPid']")
    alive=0; staged_alive "$stage_pid" && alive=1
    replaced=0; s6_log_replaced && replaced=1
    verdict=$(qa_adopted "$reported" "$stage_pid" "$alive" "$replaced")
    case $verdict in
      pid | gone | replaced) printf '%s\n' "$verdict"; return 0 ;;
      other)
        if (( alive == 1 )); then printf 'other\n'; return 0; fi
        last=other ;;
    esac
    sleep 0.1
  done
  printf '%s\n' "$last"
  printf 'gave up after %ss waiting for the upgraded shell to meet the staged player\n' "$secs" >&2
  return 1
}
s6_adopt=$(adopt_witness 25)
chunks_at_witness=$(chunks s6)
ck "S6 the upgraded shell MET the staged player ('$s6_adopt': pid = it named that process, gone = it ended it, replaced = it ended it and named its own launch, saying so; 'other' would mean it spawned its own and this segment proves nothing)" \
   '[[ "$s6_adopt" == pid || "$s6_adopt" == gone || "$s6_adopt" == replaced ]]'
# AND it ADOPTED it, rather than rejecting it. The witness above cannot tell
# those apart on its own: `applyProbe` has three branches that end in
# stopUnadoptedPlayer and only one of them is an adoption, so a run in which
# the shell found the staged player unidentifiable, killed it and started its
# own would leave every check below passing through the LAUNCH fix instead of
# this one -- certifying D-SINK-16 having measured none of it. Found by the
# review of the lane that wrote this segment, reasoned rather than run, so it
# is asserted here instead of argued about.
#
# The shell says which it did, and the two vocabularies do not overlap. This
# is why $HARNESS_LOG is deliberately left untruncated across both shells.
#
# Restart on adoption (owner, 2026-10-31; lane RB, 2026-11-02): the staged
# player is ANOTHER build's launch, so the upgraded shell no longer migrates it
# and reloads the channel into it (the D-SINK-16 reload line); it adopts it for
# the hold, fed nothing, and REPLACES it once the channel list lands, with one
# restart line (Model.OLDER_RESTART_LINE, fixed text). This check used to count
# the reload line, which no longer fires for a player another build launched;
# it now asks for exactly that replacement and for neither of the other two.
s6_restart_log=$(qa_count "$S6_RESTART_LINE" "$HARNESS_LOG")
s6_reload_log=$(qa_count 're-establishing the channel on an adopted player that was not verifying certificates|the player will not verify the stream.s certificate, stopping it' "$HARNESS_LOG")
s6_rejected_log=$(qa_count "$S6_REJECT_LINES" "$HARNESS_LOG")
ck "S6 and it REPLACED it: one restart of another build's player, no migrate-and-reload, no rejection (restart lines $s6_restart_log, reload lines $s6_reload_log, rejection lines $s6_rejected_log)" \
   '[[ ${s6_restart_log:-0} -eq 1 && ${s6_reload_log:-0} -eq 0 && ${s6_rejected_log:-0} -eq 0 ]]'
# The already-open stream. `wait_closed` giving up IS the finding on a tree that
# does not migrate: nothing there ever ends that connection, and the player goes
# on reading a server nobody authenticated. The settle afterwards is four pace
# intervals and is not about the connection that just closed -- the server writes
# nothing after its own CLOSED line -- it is about a SECOND fetch of the same
# path, which is what a reload issued before the properties are migrated looks
# like from here.
wait_closed s6 20 || true
s6_closed=$(closed s6)
chunks_at_close=$(chunks s6)
sleep 4
chunks_after=$(chunks s6)
s6_stream=$(qa_stream_stopped "$s6_closed" "$chunks_at_close" "$chunks_after")
printf '   info S6: stage pieces %s -> %s at the adoption -> %s at the close -> %s after a 4 s settle; closes seen %s\n' \
  "$stage_chunks_before" "$chunks_at_witness" "$chunks_at_close" "$chunks_after" "$s6_closed"
is "S6 the already-open unverified stream stopped being fed" "$s6_stream" "stopped"
# The replacement's other half: the staged process itself is gone, laddered by
# the start that replaced it (on a tree that migrates and reloads, the refused
# reload ended it too, so this is a guard and not a discriminator).
ck "S6 the staged player is gone" '! staged_alive "$stage_pid"'
# The ordering check, from the other side: a reattach that re-establishes the
# channel BEFORE it migrates the properties fetches from the attacker again, and
# that fetch lands here whatever path it is on.
self_after=$(self_hits)
is "S6 and the attacker logged no new request of any kind across the adoption" \
   "$(qa_delta "$self_before" "$self_after")" "0"
# The maintainer's sentence, at the sink: a NEW credentialed URL and NEW provider
# headers issued after the upgrade.
echo "== S6 the zap after the adoption: a new channel's URL and headers, into whatever player the upgraded shell now holds"
ipc play "t:s7" >/dev/null
s7_outcome=$(outcome "t:s7" s7 40)
s7_hits=$(hits s7)
segment_info S6zap s7
is "S6 the zap issued after the adoption was REFUSED" "$s7_outcome" "refused"
is "S6 and the attacker's log holds no GET of that channel" "$s7_hits" "0"
# The control requirement 5 asks for, and it passes on both trees: without it
# every zero above could be a shell that cannot play anything at all.
echo "== S6 control: the same shell, the CA-signed provider, which must play on both trees"
ipc play "t:s8" >/dev/null
s8_outcome=$(outcome "t:s8" s8 40)
s8_hits=$(hits s8)
segment_info S6ctl s8
is "S6 control: the upgraded shell can still make a player fetch a stream" "$s8_outcome" "played"
ck "S6 control: and the provider logged that GET (control: $s8_hits)" '(( s8_hits >= 1 ))'
# And the player that plays it is the tree's own launch -- its argv byte for
# byte what the tree's OWN builder composes, never the verdict under test --
# and not the staged one: after the adoption the zaps reach only a player
# that verifies.
s8_pid=$(player_pid)
s8_form=$(tree_launch "$s8_pid")
ck "S6 control: the player playing it is the tree's own launch ($s8_form), not the staged player" \
   '[[ ( $s8_form == plain || $s8_form == include ) && -n $s8_pid && $s8_pid != "$stage_pid" ]]'

# ============================================================== privacy
echo "== the credential in the fixture URL reaches no log of ours"
# qa_leak_scan prints the offending lines' locations (never their text, since
# F-HARNESS-96's sibling search), and its output is still captured and only
# COUNTED here: a sweep that echoed the leak it found would put the credential
# into this run's transcript, which is the same exposure one layer along. The
# status is the verdict (0 clean, 1 leak, 2 vacuous) and 2 is never a pass --
# the control ERE has to match something or the file is not evidence.
# The harness log covers S6's TWO shells, which is where it got better rather
# than worse when S6 was added: the log is truncated once, at the top of S6, and
# not between its two starts, so this sweeps a whole start, a playlist parse, a
# play, a shell stop, a reattach, an adoption and three more plays -- every one
# of them handling a URL that carries the synthetic credential. (The
# `service loaded` control therefore matches twice here; qa_leak_scan asks only
# that it match at all, which is what makes the capture evidence.)
leak_hits=$(qa_leak_scan 'service loaded' "$CRED_PASS|$CRED_USER:" "$HARNESS_LOG"); leak_log=$?
is "the harness log carries no credential (0 clean, 1 leak, 2 vacuous)" "$leak_log" "0"
[[ $leak_log == 1 ]] && printf '   %s leaking line(s) in %s; read them there, they are not repeated here\n' \
  "$(printf '%s\n' "$leak_hits" | wc -l)" "$HARNESS_LOG"
# R18's lesson: the transcript is written by a tee on the far side of a pipe,
# so a sweep that does not sync can read a file short of its last lines -- a
# privacy check that cannot go red for the thing it guards.
qa_transcript_sync 5 || true
leak_hits=$(qa_leak_scan 'PASS|FAIL' "$CRED_PASS|$CRED_USER:" "$QA_TRANSCRIPT"); leak_tr=$?
is "and this run's own transcript carries none either" "$leak_tr" "0"
[[ $leak_tr == 1 ]] && printf '   %s leaking line(s) in the transcript named above\n' \
  "$(printf '%s\n' "$leak_hits" | wc -l)"

# ============================================================== teardown, proven
"$RUN" reap >/dev/null 2>&1
(( SERVER_UP )) && ours "$SERVER_PID" && qa_stop_pid "$SERVER_PID" 5 "rig server"
wait_port "$PORT_SELF" down 5 || true
wait_port "$PORT_CA" down 5 || true
until_eq 0 10 player_count || true
is "teardown: no player survives the run" "$(player_count)" "0"
is "teardown: both ports are free again" "$(ss -ltn 2>/dev/null | grep -cE ":($PORT_SELF|$PORT_CA) ")" "0"
echo "hits: s1=$s1_hits s2=$s2_hits s3=$s3_hits s4=$s4_hits s5=$s5_hits s6=$(hits s6) s7=$s7_hits s8=$s8_hits control=$(ctl_hits) refused-handshakes=$(tls_refusals)"
echo "what the attacker logged for the three cases that must refuse (empty is the point): s1=[$(hit_lines s1)] s3=[$(hit_lines s3)] s7=[$(hit_lines s7)]"
echo "S6: adoption=$s6_adopt stage=$s6_stage stream=$s6_stream attacker GETs across the adoption $self_before -> $self_after"
if [[ -n $BASELINE ]]; then
  echo "baseline $BASELINE: S1 and S3 are expected RED here -- 'played', with a GET of the stream in the attacker's own log, is the finding reproduced -- and so are S5's layer checks and its log check (read off the argv, where that tree put the user's tokens; the options file is D-SINK-47's, 0.16.0), because --tls-verify is not reserved on that tree and nothing re-asserts it last. S1's 'no player left behind' goes red with them: a player that is playing is not a player a refusal left behind. S2, S4 and G1-G10 pass on both trees; they are controls, not discriminators."
  echo "baseline $BASELINE, S6: its two discriminators are expected RED -- the already-open stream reads 'open' (nothing ever closes it, so the wait for a close gives up and says so) and the zap after the adoption reads 'played' with its GET in the attacker's log. D-SINK-16 is reproduced by those two lines alone. S6's stage checks, its adoption witness, the staged-gone guard and its provider control pass on both trees: the stage tree is the same tree either way, and a shell that adopts is a shell that adopts whether or not it migrates anything. Since restart on adoption the replacement check (one restart line, no reload line) reds on every tree older than it: those migrate and reload instead."
fi

# The floor, live half. D-PLY-9 was not that an assertion was wrong -- it was
# that bash offers NO way to turn a failed expansion into a failed test, so a
# check vanished and the summary printed one line fewer than anyone expected
# and nobody counted. Assert how many assertions ran, so a check that stops
# executing turns the run red instead of shortening the summary.
#
# Recount after adding or removing one:
#   rig-only:  grep -c '^\(rig\|rigck\) ' scripts/dev-harness/tls-scenario.sh
#   live:      that, plus grep -c '^\(is\|ck\) ' ..., minus 1 for THIS line.
# The rig floor's own line is indented inside the --rig-only arm, so neither
# floor line is ever counted by the recipe that guards it.
# scripts/qa-lib-test.sh asserts both numbers against those greps, so a
# forgotten bump reddens the gate on this machine rather than on the display
# lane's, weeks later. Never lower one to make a run green.
# 33 -> 34: S5's layer-5 check, added at integration when all three
# reviewers found that --stream-lavf-o reaches FFmpeg's own tls_verify and
# the trailing re-assertion cannot outvote it.
# 34 -> 46, D-SINK-16: G9 and G10 (the paced body, counted by the rig recipe as
# well) plus S6's ten -- two grading the stage, one that the staged player
# outlived its shell, the adoption witness, the already-open stream, the
# attacker's count across the adoption, the zap and its hit log, and the two
# halves of the provider control.
# 47 -> 49 (lane RB, 2026-11-02, restart on adoption): the adoption check now
# asks for the replacement, and S6 gains two: the staged player gone, and the
# control played by the tree's own launch rather than the staged player.
# 49 -> 50 (rc-rao-b, 2026-11-02): S5's control that the options file the
# player reads was caught, which the delivery and layer checks now read.
EXPECTED_CHECKS=50
ran=$checks
is "the scenario ran every check it has" "$ran" "$EXPECTED_CHECKS"

printf '\n== summary: %d passed, %d failed, %d assertions executed\n' "$pass" "$fail" "$checks"
(( fail == 0 )) || exit 1
