#!/bin/bash
# scripts/check.sh -- the whole quality gate for omarchy-iptv, in one command.
#   1. omarchy plugin validate   (manifest schema, entry points, no symlinks)
#   2. qmllint on every .qml     (qs.Commons / qs.Ui mapped through $QMLROOT),
#                                INCLUDING the dev-harness fake (CLAUDE.md 10);
#                                every `Model.X` in the QML it lints must be a
#                                name Model.mjs exports (check-model-members.py,
#                                which reads the QML, not qmllint's output);
#                                and Service.qml's inline view, so the bodies
#                                moved into its code-behinds are linted where
#                                they run (qmllint-count.py --service; F-GATE-29)
#   3. node tests                (tests/Model.test.js)
#   4. python tests              (python3 -m unittest discover -s tests)
#   4b. model split              (scripts/split-model.mjs --check: Model.mjs and
#                                the parts under model/ are what the script
#                                writes, and no initializer reads another part)
#   4c. service split guard      (scripts/split-service.py --check: Service.qml
#                                and the code-behinds it declares are a layout
#                                the inline view vouches for, every root.N is a
#                                member of the root, and its own cases run;
#                                D-REL-14)
#   5. QML spec                  (qmltestrunner on tests/Model.spec.qml)
#   6. harness predicates        (scripts/qa-lib-test.sh)
#   6b. chno-entry preflight     (scripts/dev-harness/chno-entry-scenario.sh check-tree)
#   6c. relay scenario           (scripts/dev-harness/relay-scenario.sh check-tree:
#                                the player's relay observed at the sinks, a
#                                real headless mpv inside `unshare -rn`;
#                                D-SINK-102)
#   6d. chno preflight           (scripts/dev-harness/chno-scenario.sh check-tree:
#                                the channel-number seams; F-HARNESS-122)
#   6e. record preflight         (scripts/dev-harness/record-scenario.sh check-tree:
#                                the recording rig's parts, rows, tools,
#                                namespace and root; M2-06)
#   7. ASCII check on code files (glyphs are allowed in .qml only) and the
#                                control-byte check. BOTH scan the working
#                                TREE, not the index: `git ls-files --cached
#                                --others --exclude-standard`, so a file that
#                                exists but has not been staged is covered
#                                (F-GATE-1), and the printed count says how
#                                many of the files it read were untracked
#   8. defect ledger             (scripts/check-defect-ledger.py: every defect
#                                id filed in any tracked .md has a row, with a
#                                severity and a state, in STATUS.md "## Defects")
#   8b. board staleness          (scripts/check-board-staleness.py: no row
#                                reads a bare `open` while a commit message of
#                                ours says that id was closed -- the agreement
#                                the ledger step does not check)
#   9. marketplace capabilities  (scripts/check-marketplace-capabilities.py: no
#                                tracked file the marketplace scan reads holds a
#                                string it would report as a capability)
#  10. release allowlist         (scripts/release.py check: what main ships is
#                                exactly what the runtime, the manifest and the
#                                README need, and no agent-instruction file)
#  11. text format guard         (scripts/check-text-format.py: every Text in
#                                every shipped .qml declares Text.PlainText,
#                                or Text.StyledText under a MARKUP-EXCEPTION
#                                comment -- a missing line is AutoText, which
#                                fetches an <img> out of a channel name)
#  12. helper regex guard        (scripts/check-helper-regex.py: every regex the
#                                helper compiles has a reviewed verdict on its
#                                cost -- R30g, D-EPG-8 -- and an `open` one is
#                                printed on every run)
#  13. trim shape guard          (scripts/check-trim-shapes.py: no
#                                trailing-whitespace pattern that is quadratic
#                                in a run, and no trimEnd/trimStart, which
#                                Qt 6.11.2's V4 does not have; D-PERF-3)
#  14. model regex guard         (scripts/check-model-regex.py: no regex in
#                                the model or the shipped QML with two
#                                unbounded repeats over overlapping classes
#                                and nothing mandatory between them, the
#                                shape maskUrl shipped and two reviews
#                                cleared; D-PERF-11, lane H2's grader)
#  15. README notice join        (scripts/check-readme-notices.py: every
#                                capitalised backticked notice the README
#                                quotes is a shipped literal, a named
#                                composer's output with the real constants,
#                                or an elided prefix of one; F-HARNESS-35)
#  16. SR ruling register        (scripts/check-sr-register.py: every SRn
#                                cited in a tracked file has a row in
#                                ARCHITECTURE-SOURCES's register and every
#                                row is cited at least once; F-M3-20)
#  17. double-encoding guard     (scripts/check-double-encoding.py: no text
#                                file in the tree holds UTF-8 that was read
#                                as Latin-1 or Windows-1252 and written
#                                again, the four characters UX.md held for
#                                every Nerd Font glyph; D-DOC-28)
#  18. mpv option guard          (scripts/check-mpv-options.py: every option
#                                the installed mpv lists, every TLS key the
#                                installed FFmpeg lists, and every key of
#                                every FFmpeg section a demuxer map reaches
#                                (F-GATE-37), is classified in
#                                tests/fixtures/mpv-options.json -- a new one
#                                is red, and so is no mpv at all unless
#                                MPV_OPTIONS_SKIP_OK=1; D-SINK-43..46)
#  19. theme name guard          (scripts/check-theme-names.py: no shipped .qml
#                                names, unqualified, a qs.Commons / qs.Ui name
#                                that a Qt or Quickshell module it imports also
#                                exports, read from the installed type files --
#                                Qt 6.12's QtQuick `Color` beat the theme's in
#                                any import order; D-HOST-9), and the dev
#                                harness's own root by name (F-HARNESS-89)
#  20. colour literal guard      (scripts/check-color-literals.py: no shipped
#                                .qml writes a hex colour, "white", "black",
#                                a named colour where the code says colour, or
#                                a Qt.rgba of numbers without a
#                                CONVENTION-EXCEPTION comment; F-GATE-17)
#  21. qt revision guard         (scripts/check-qt-revisions.py: no shipped
#                                .qml uses a Qt type or member newer than the
#                                version the host's load patch pins its
#                                `import QtQuick` to, read from the installed
#                                quickshell and type files; D-HOST-10)
#  22. metric literal guard      (scripts/check-metric-literals.py: no shipped
#                                .qml binds a pixel size, radius, gap, margin
#                                or border width to a number without a
#                                CONVENTION-EXCEPTION comment; F-GATE-24)
#  23. delimiter look-alike guard (scripts/check-delimiter-alikes.py: the
#                                host and label look-alike tables and the
#                                slash list in tests/fixtures/
#                                delimiter-alikes.json, which the unit tests
#                                hold both mirrors to, are what the system
#                                ICU's UTS #39 skeletons give, swept in a
#                                child under gdb; no gdb, no timeout or no
#                                ICU (exit 77) is red unless
#                                DELIMITER_ALIKES_SKIP_OK=1;
#                                D-SINK-142, D-SINK-140)
# Exit status is non-zero if any gate fails. qmllint *warnings* are reported
# but do not fail the gate (the first-party widgets trigger the same
# unqualified-access / missing-property warnings); qmllint *errors* do.
#
# The known qmllint warning baseline (CLAUDE.md, "Verify before you claim"):
# missing-property and unqualified access on host-injected objects and on
# Style / Color children (Color reached as `Commons.Color` since D-HOST-9,
# 2026-11-01, the host's own form), uncreatable-type for PanelWindow, and
# signal-handler-parameters on Process.onExited. Plus, since the harness
# floating-window round, two more [unqualified] in Guide.qml on the two
# `visible: root.opened` bindings, one inside each inline Component
# (layerHost, floatingHost) the window Loader chooses between: qmllint cannot
# see the file's ids from inside a nested Component, while at runtime they
# resolve (measured under headless cage and on the shell). The remedy it
# proposes, `pragma ComponentBehavior: Bound`, would change how every delegate
# in the file reaches its model roles, so it is declined. Guide.qml went
# 222 -> 224 warnings, same three categories; anything outside this baseline
# is a real finding.
#
# F-GATE-16 (2026-11-11): every figure above was a count of qmllint's TEXT
# lines, and since qmllint 6.12.0 that text is only a trailing run of what it
# finds, so the gate's counts read low (BarWidget.qml printed 6 warnings and
# 1 on Model members where the report holds 17 and 8). The counts are now
# read from qmllint's `--json` report by scripts/qmllint-count.py and are
# not comparable with the figures above. On this tree, qmllint 6.12.0:
# BarWidget.qml 17 + 8 on Model members, Guide.qml 370 + 274, Service.qml
# 45 + 365, tests/Model.spec.qml 79 + 980 (re-measured 2026-11-12 on the
# merge of rounds 3 and 4 of the security review, after round 4 lifted the
# form's lines into the model and made its four form writers one).
# F-GATE-29 (2026-11-23): since D-REL-14's C3 Service.qml as it ships
# reads 34 + 337 here, and its inline view, the one-file text with each
# code-behind's functions read in at their forwarders, 46 + 387: the 62
# entries the move took out of qmllint's sight, 12 block-scoped `var`s in
# Service-sources.js among them, listed at their own file and line.
# F-GATE-29 (2026-11-24): since D-REL-14's C4 Service.qml as it ships reads
# 9 + 134 here and its inline view still 46 + 387, so 290 entries are read
# only through the view.
# CHECK_VERBOSE=1 lists every entry
# as `warning: <file>:<line>:<column>: <message> [<id>]`.
#
# EVERY COUNT THIS FILE PRINTS IS ALSO ASSERTED. A runner that exits 0 having
# executed nothing is the failure this whole cleanup round is about: the gate
# used to print `ok   qml spec (0 passed)` and stay green, and an emptied
# tests/ directory made `Ran 0 tests ... OK`. Raise a floor when you add
# tests; never lower one to make a run green.
set -uo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
# The harness predicates, for qa_display_reachable (F-HARNESS-105). Sourcing
# the file defines functions and touches nothing else (its own header).
# shellcheck source=scripts/qa-lib.sh
. "$ROOT/scripts/qa-lib.sh"
# E4: QMLROOT was a fixed /tmp/qmlroot and the mkdir and both ln statuses were
# discarded. If that directory exists owned by someone else the symlink
# refresh fails silently and qmllint resolves qs.Commons / qs.Ui against
# whatever is planted there - the import root of the entire lint gate.
CHECK_TMP=$(mktemp -d "${TMPDIR:-/tmp}/omarchy-iptv-check-XXXXXX")
trap 'rm -rf "$CHECK_TMP"' EXIT
QMLROOT=${QMLROOT:-$CHECK_TMP/qmlroot}
QT_BIN=${QT_BIN:-/usr/lib/qt6/bin}
QML_IMPORTS=${QML_IMPORTS:-/usr/lib/qt6/qml}
SHELL_DIR=${OMARCHY_PATH:-/usr/share/omarchy}/shell
fail=0

# Recorded expected counts. These are floors, not decoration: each runner
# below is capable of exiting 0 having run nothing at all.
#
# All three of the suite floors had fallen behind what the suites actually run
# -- python 260, node 954, the qml spec 47, against the numbers below -- so
# between a fifth and a half of each suite could have stopped executing with
# the gate still green. Raised to what M2-03 leaves behind. Raise a floor when
# you add tests; never lower one to make a run green.
#
# M2-05 integration raises all three to exactly what the suites now run, so a
# suite that stops executing even one case is red here rather than quietly
# smaller. Adding a test means bumping the number in the same commit; that is
# the intended cost.
#
# M2-09 raises the two suites this lane adds to, and closes the drift that had
# crept into all three: node was floored at 1249 against 1258 actually run, and
# python at 357 against 361, so either suite could have lost nine cases and
# stayed green. Floors are again exactly what the suites run. This lane adds no
# python test; its 361 is the existing suite, floored honestly.
#
# GS8 adds the contrast rung: one qml spec case, five node checks (the rung,
# the ratios on the theme the live pass measured, the same ratios across every
# installed theme, the notice against the channel name beside it, and the two
# QML slots that have to ask for it). GS9 adds one more qml spec case and six
# node checks for the coverage the second line is decided by. GS11 adds six
# python tests for `cache epg-clear` and three node checks for the two callers
# that have to name it.
# The defect-ledger round adds fifteen python cases
# (tests/test_defect_ledger.py), one per branch of the new ledger check, each
# building a real git repository and mutating it. Two of them turned red
# against the checker as first written and found two real defects in it: an
# empty state cell was misdiagnosed as a short row, and a missing STATUS.md
# printed a stack trace instead of a sentence.
# D-ID-1 raises all three, and states the margin, because the margin is what
# went wrong. These floors were left at the counts of the milestone BEFORE the
# channel-id work: python 384 against 407 run, node 1345 against 1399, the qml
# spec 66 against 66. So the whole D-ID-1 suite could be deleted -- every case
# that proves a favorite survives a password rotation -- and this gate stayed
# green, because what remained still cleared a number written before any of it
# existed. A floor that trails the suite protects the settled tests and leaves
# the newest, least-settled ones unprotected, which is exactly backwards.
#
# MARGIN LEFT BELOW THE CURRENT COUNT: ZERO, on all three. Deliberate.
#   qml spec   66 -> 68    (floor 68)
#   node    1,399 -> 1,422 (floor 1422)
#   python    407 -> 423   (floor 423)
# A floor set n below the count is a licence to delete n cases in silence, and
# there is no n this project can afford: the last three times a suite went
# quiet here, nobody noticed for a milestone. Adding a test means bumping the
# number in the same commit; that is the intended cost and it is cheap. Never
# lower one to make a run green.
#
# The marketplace-capability round adds 46 python cases
# (tests/test_marketplace_capabilities.py), so the floor moves 423 -> 469,
# again with zero margin. Fifteen mutations were run against the checker and
# its transcribed patterns and every one of them turned this suite red; two
# went green on the first sweep and both were real gaps, since closed.
#
# A count is not the only guard on the D-ID-1 work, because a count cannot see
# a suite that shrinks and grows at once. tests/fixtures/channel-ids.json is
# run by node and by python, and BOTH assert its row counts before using it
# (`channel-ids fixture loaded`, `test_fixture_is_not_empty`), so deleting a
# vector is red on an assertion rather than on arithmetic here.
#
# Re-levelled 2026-09-25 on a clean 44b27df. The floors had drifted: node was
# 1427 against 1579 actual and python 531 against 635, so 152 node checks and
# 104 python tests could have been deleted in silence -- in a file whose own
# rule two paragraphs up is that the margin is deliberately zero. a11y was 32
# against 34. The drift is what happens when a floor is raised only when
# somebody remembers; the numbers below are the measured counts at that
# commit, with zero margin again, which is the whole point of them.
#
# Re-levelled again 2026-09-26 for 0.9.0, and THE DRIFT HAD ALREADY REOPENED
# at the cut one day later: 0.8.0 shipped from 65978e4 running 1620 node and
# 637 python against these same 1579/635, so 41 node checks and 2 python
# tests were deletable in silence at that cut. This release reopened it to
# 63 and 12 -- the whole of M3 -- before anyone looked.
#
# A draft of this comment claimed the re-level "belongs in the version-bump
# commit, and that is now where it is". NOTHING ENFORCES THAT and it was not
# even true of the commit it appeared in. It is deleted rather than left to
# be read as a rule: this has now drifted four times, and a fifth will not be
# prevented by a sentence. The honest statement is the one above -- the
# numbers below are the measured counts on this tree, with zero margin, and
# they are correct only until the next test is written.
# 78 -> 79 on 2026-10-22 (lane-bounds-s2): test_r32a_urlAuthority, the
# R32a/R32b functions under Qt's own engine; red on 2ffde4c.
# 79 -> 80 on 2026-10-22 (lane-bounds-s4): test_r32a2_urlWhitespaceAndPunctuation.
# 0.15.0 cut, 2026-10-22: re-levelled on lane-rel-0150 (7c1d37f plus the
# version bump and the notes); the spec runs 80 and the floor stays 80.
# P2/P3 sweep integration, 2026-10-24 (lane-p23-int): the merged tree runs
# 80; no lane added a spec case, so the floor stays 80.
# 2026-10-28, rc-host5 (D-PLY-37, D-PLY-36): 80 -> 81 --
# test_playerOutputEndingAndNoticeSlots, red on 9e380ae.
# 2026-10-31, rc-p2c (D-SINK-49): 81 -> 82 -- the escaped notification body
# laid out as its plain text, red on dev 2727179; the spec runs 82.
# 2026-11-01, lane-rao-a (restart on adoption): 82 -> 83 --
# test_olderRestartUnderQtsEngine, the probe's launch word and the restart's
# disposition under Qt's own engine, red on 202a7bc (no such model names);
# the spec runs 83.
# 2026-11-02, lane-sk73: 83 -> 84 --
# test_olderRestartReprobeUnderQtsEngine, a re-probe of the same older
# player keeping its episode under Qt's own engine, red on c510985 (no such
# model names) and under three named mutants; the spec runs 84.
# 2026-11-12, int-r34 (the merge of rounds 3 and 4 of the security review):
# 89 -> 97. The floor was one under dev's 90; round 3
# adds test_dSink95MarkAndDSink96TokenInV4 (D-SINK-95, D-SINK-96) and round
# 4 six V4 tests of the Sources form's bus values and the label's reading
# (test_addressAccessibleValueInV4, test_labelSinkTextInV4,
# test_round4cInV4 to test_round4fInV4), each red on its pass's base
# (QA-RESULTS "Round 3", "Round 4"); the spec runs 97.
# 2026-11-14, dsink103: 97 -> 99. The floor trailed dev's 98; D-SINK-103 adds
# test_statePrivateInV4, the save plan's "private" step, the reply that alone
# lets the write go and the empty-file echo in the engine that runs them;
# the spec runs 99.
# 2026-11-16, the merge of dsink102 into dev (lane-merge): 99 stays. The
# branch's 98 was the floor catching up with the base's 98, not a new
# function; the merged spec runs 99 (dev's test_statePrivateInV4 beside the
# branch's amended functions).
# 2026-11-16, lane-r2a (round 2 of the security review, D-SINK-110): 99 ->
# 100 -- test_shownTextInV4, a sample of the shared shown-text fixture
# through Model.shownText and the notification's reading in the engine that
# composes the card, red on 1118ffb's model; the spec runs 100.
# 2026-11-16, lane-r2a (round 2, D-SINK-105, -111): 100 -> 101 --
# test_replyEscapesAndWithheldIdInV4, Model.ipcJson's escape set and
# reconcileVerdict's withheld record in the engine that answers the IPC
# verbs, red on cc4a798's model; the spec runs 101.
# 2026-11-16, lane-r2b (round 2, D-SINK-109): 101 -> 102 --
# test_sourceShownHostInV4, the withheld-host predicate, its printer and the
# Sources list's fetching line in the engine that composes them, red on
# b00bb39's model; the spec runs 102.
# 2026-11-16, lane-r2b (round 2, D-SINK-100, D-SINK-108): 102 -> 103 --
# test_labelsUniqueAsTheyReadInV4, the label reading, uniqueLabel and
# parseState's placing of a derived label, with 50 sources timed, in the
# engine that loads state.json, red on 47906bb's model; the spec runs 103.
# 2026-11-16, lane-r5a (round 5 of the security review, D-SINK-115 to
# D-SINK-117): 103 -> 104 -- test_hostGrammarInV4, the authority reader, the
# host-name rule and the stored url's cap in the engine that runs the
# Sources form and the state reader, red on e04f339's model; the spec runs
# 104.
# 2026-11-16, lane-r5c (round 5, D-SINK-118): 104 -> 107 --
# test_engineSigmaInV4, test_engineSchemeSplitInV4 and
# test_engineCodePointsInV4, the three readings Qt's engine took otherwise
# than node and the helper (no final-sigma rule, `[\s\S]` at U+180E,
# Array.from by UTF-16 unit), each red on b44c7c6's model; the spec runs
# 107.
# 2026-11-16, lane-r5c (round 5, D-SINK-111, the owner's decision of that
# day): 107 -> 108 -- test_legacyIdsDeletedOnLoadInV4, the state reader the
# shell runs deleting a credential-holding legacy id on load, red on
# 3101349's model; the spec runs 108.
# 2026-11-17, lane-r5settle (the reviews of round 5's build, D-SINK-112):
# 108 -> 109 -- test_logoColumnScanInV4, the guide's column test over 10,000
# rows of six shapes none of whose logos counts, under half of validating
# their addresses in the engine the guide runs in; red on c32a936's model
# (250 to 500 ms against 180 to 480) and under the mutant that reads every
# row in full; the spec runs 109.
# 2026-11-17, lane-r5col (the recheck of round 5's settle, D-SINK-112): 109
# -> 110 -- test_logoColumnTailAfterHostInV4, the column test over 10,000
# rows of 2,000-unit paths behind an authority that names no host, and of a
# 2,000-unit scheme or authority, held to a bound relative to 10,000 short
# rows in the engine the guide runs in; red on 846dd43's model (1,088 to
# 1,206 ms against bounds of 177 and 329) and under three single-decision
# mutants; the spec runs 110.
# 2026-11-17, lane-r5fold (D-SINK-119, the owner's decision of that day):
# the floor stays 110 -- test_engineSigmaInV4 now holds a written final
# sigma refused with fold_host's sentence rather than kept, red on
# 9ced99c's model; no case is added, and the spec runs 110.
# 2026-11-17, lane-r5bound2 (the logo bound, finished, D-SINK-112): 110 ->
# 111 -- test_logoAuthorityBoundInV4, the service's map over 10,000 distinct
# logo authorities of six over-long shapes held to twice the short ones' cost
# and 25 ms in the engine the shell runs; red on 456fbd6's model (1.4 to
# 11.0 s against 431 ms, run without the literal shape, which ran that model
# out of its address space, F-HARNESS-117) and under six single-decision
# mutants of the bound; the spec runs 111.
# 2026-11-22, the 0.20.0 cut (the lead): 111 -> 112 -- re-levelled to what
# the spec runs on the tree being cut, as the release step asks; the spec
# runs 112.
# 2026-11-25, lane-l3b (D-REL-16): 112 -> 113, test_buildStampsInV4 -- the
# aggregator's `export var` and the stamps' reading in V4, red on the parent
# model (modelBuildStamps is not a function).
# 2026-11-27, lane-dh15fix (D-HOST-15): 113 -> 114,
# test_freshApiBarConfigInV4 -- a bar config set through createObject's
# property map, as the host sets a fresh API's, read by the walkers on V4's
# own V4Sequence and V4ReferenceObject wrappers; red on 27e2a84 (the entry
# read as absent, the defaults, the write refused) and on the model mutant
# that ignores the sequence again.
# 2026-12-13, lane C of keep18100 (D-SRC-78): 114 -> 115,
# test_stateRepairRoundTripInV4 -- five cases of the shared fixture
# state-repair.json (tests/fixtures/state-repair-text.js) read and written
# back in V4 to the text node's model writes, the kept refused addresses
# and guide addresses included; red on the mutation that makes
# Model.stateAsWritten return its input.
# 2026-12-20, the look-alike round (D-SINK-140, D-SINK-142): 115 -> 117,
# re-levelled to the count on the tree: the validator round's
# test_hostLetterClassInV4 (its h<U+30CE> row now refused) and this round's
# test_dsink140_label_fold, four label vectors in V4; each red on
# cbe1afa1's model (docs/QA-RESULTS.md, "The look-alike round: delimiter
# skeletons from ICU (2026-12-20)").
# 2026-12-20, the settle of the look-alike round's review (J259 to J266):
# the floor stays 117, the count on the tree; the settle adds no spec case
# (J260's optional rows were not added), and the suite ran 117 passed, 0
# failed on 9cd93c14 (docs/QA-RESULTS.md, "The review of the look-alike
# round, settled (2026-12-20)").
# 2026-12-22, the free-text round (D-SINK-137, D-SINK-139, D-SINK-143,
# D-SINK-147): 117 -> 118, test_freeTextFoldInV4 -- eleven rows of the shared
# fixture tests/fixtures/free-text-fold.json, two of its maps and four precheck
# answers in V4; red on 5822e0bf's model, 117 passed and 1 failed
# (docs/QA-RESULTS.md, "The free-text round: encoded and look-alike
# delimiters (2026-12-22)").
# 2026-12-22, the settle of the free-text round's review (J294 to J315):
# the floor stays 118, the count on the tree. J305 adds no spec case:
# test_freeTextFoldInV4 now loops over the whole fixture, every row, map
# and escape, from tests/fixtures/free-text-fold.js, which
# scripts/gen-free-text-cases.mjs writes (red under gdb on a model mutant
# the hand sample passed); 118 passed, 0 failed (docs/QA-RESULTS.md, "The
# review of the free-text round, settled (2026-12-22)").
# 2026-12-22, the D-SINK-151 round (the owner's decision of 2026-12-22 on
# the lead's recommendation; the lead's calls J323 to J339): 118 -> 119,
# test_tvgIdSupersetInV4 -- Model.tvgIdRefused over the free-text
# superset against tests/fixtures/withheld-ids.json's `refused` and
# `refusedIndexSum`, from tests/fixtures/withheld-ids.js, which
# scripts/gen-withheld-ids.mjs writes; red on 180e6f71's model, 116 passed
# and 3 failed with test_legacyIdsDeletedOnLoadInV4 and test_hostGrammarInV4
# (docs/QA-RESULTS.md, "D-SINK-151: a `t:` id read as the free-text fold
# writes it (2026-12-22)").
# 2026-12-22, the settle of the D-SINK-151 round's review (the lead's calls
# J340 to J358): 119 -> 123, the count on the tree. test_tvgIdMemoInV4
# (J341: 20,000 memo hits with 4,096 texts held within three times those
# with 16, plus 20 ms; red on 3170121f's Map, 421 ms against 48),
# test_freeTextFoldTimeInV4 (J342: the fold of 65,536 units under 500 ms;
# red on 3170121f, 2,449 and 5,215 ms), test_freeTextFoldShortTextsInV4
# (3,000 folds of 254 units under 2,500 ms a pass; red on the exec-only
# fold, 5,461 and 1,644 ms) and test_freeTextFoldWalksInV4 (the fold's two
# walks alike; red on ad63e1bd, which has no freeTextFoldWalk); 123
# passed, 0 failed
# (docs/QA-RESULTS.md, "The review of the D-SINK-151 round, settled
# (2026-12-22)").
# 2026-12-23, the D-SINK-149 round (the lead's calls J360 to J382): the
# floor stays 123, the count on the tree; the round adds no spec case and
# changes no model code beyond a comment (docs/QA-RESULTS.md, "D-SINK-149:
# the cutters ask the fold (2026-12-23)").
# 2026-12-23, the settle of the D-SINK-149 round's review (the lead's
# calls J383 to J399 and J401 to J412): the floor stays 123, the count on
# the tree; the settle adds no spec case and changes no model code
# (docs/QA-RESULTS.md, "The review of the D-SINK-149 round, settled
# (2026-12-23)").
# 123 -> 124 on 2026-12-24 (the D-SINK-156 round, the lead's calls J418 to
# J438), re-levelled to the count on the tree: test_deletingSinksTimeInV4
# (J431), the deleting sinks' and the label paste's time in Qt's engine,
# each shape's long size within 6 times its quarter size plus 25 ms and
# under 2,000 ms (red with the hidden filter back to a scan of every
# region, WT 615 to 626 ms against a bound of 601 to 613, and with the
# label paste walking a run per character, 16,323 ms), with
# test_freeTextFoldInV4 reading the label paste's cells (both red on
# 4b0110d1) (docs/QA-RESULTS.md, "The D-SINK-156 round: the deleting
# sinks read what the guide reads (2026-12-24)"). 124 passed, 0 failed.
# 124 stays on 2026-12-24 at the round's settle (the lead's calls J451 to
# J472): J455 changed test_deletingSinksTimeInV4 (a sixth shape, many
# URLs, red on the hidden filter's revert by at least 2,168 ms in 5 of 5)
# and added no function (docs/QA-RESULTS.md, "The review and its settle
# (2026-12-24)"). The settled tree's count is in the gate's run.
# 124 stays on 2026-12-24 (D-LOGO-28, the lead's call J717): the round's
# timing in Qt's engine is a measurement in the records, not a gate check,
# so it adds no function here.
QML_SPEC_MIN=${QML_SPEC_MIN:-124}
# 2074 -> 2075 on 2026-10-12: ab545f4's frozen-CHNO_NONE check arrived from
# dev without its floor.
# 2075 -> 2319 on 2026-10-12, D-SINK-19 round 10 (R20f): the chain's own
# checks had never been levelled -- 193 under the tree at round 9, more than
# every R19 pin together -- plus round 10's R20a key check and shared-fixture
# cases, and the R20b/c/d cases that run Service.qml's own functions
# (tests/service-harness.js).
# 2319 -> 2261 on 2026-10-13, D-SINK-19 round 11 (R21d / R21e), and it is a
# DELETION the ruling ordered, not a floor lowered to fit: the service-order
# driver that mirrored Service.qml and every check of the withdrawn R12, R17b,
# R18c/d, R19b/c and R20b/c machinery went (180 check names gone or renamed),
# and R21's model pins and the shipping-function harness cases came in (121,
# the data-loss matrix at length 2 among them; IPTV_MATRIX_LEN deepens it
# off the gate).
# 2261 -> 2348 on 2026-10-13, D-SINK-19 round 12 (R22): the load-failure pins
# through Service.qml's own handlers and the REAL startCacheLayout (80: every
# fault at a migrated and an unmigrated start, mid-session, both hosts), the
# R22a model functions (6), and R22e's absence pin (1); 2348 -> 2354 the same
# day, the six pins three surviving mutations asked for (every owned-entry
# writer in the no-write mode, the unmigrated session, a probe that ends in
# it; both hosts).
# 2354 -> 2372 on 2026-10-13, round 13 (R23): R23a's four (two no-write
# episodes in a session, with and without an own save between, both hosts),
# R23c's eight harness pins (the watchdog armed; a timed-out init over a
# file that is not one and one that does not parse; a timeout after the
# load) and two model pins, R23e's three and R23f's one. The node suite now
# also runs a second time with IPTV_HARNESS_OWN_ECHO=none (R23g), same count
# (and, since F-HARNESS-136, with IPTV_HARNESS_FRESH=creation beside it).
# 2372 -> 2459 on 2026-10-14, round 14 (R24): the merge fixture table (34
# cases of tests/fixtures/state-merge.json, its coverage check, the two
# identities over every case, sameState and the conflict line: 38), the
# reload fixture's six R24a cases (counted inside R9's one check, so 0 more),
# R24b's three model pins, R24f's four; and through the service harness, on
# both hosts, R24a's five per own-echo mode (failed, in flight, parked, the
# base reload, a conflict) and R24c's two per mode (20 + 8), R24c's double
# (2), R24d's mkdir hang (2), R24g's TERM-ignoring init and mkdir (4), R24e
# (2) and R24b's two faults (4).
# 2459 -> 2502 on 2026-10-14, round 15 (R25): through the service harness,
# on both hosts and both own-echo modes, R25a's four (FAV BAK DEL RSTB FAV,
# the UNFAV variant, the controls, the coalesced burst's mid-burst echo),
# R25d's two (the lens's a5 and a7), R25c's folder-link start and R25b's two
# caps (9 x 4 = 36); the double's dangling-link save, D-DOC-11 (2); and the
# model's R25c sentence, D-SRC-38's two and R25b's two direct pins (5). The
# reload fixture's three R25a cases are counted inside R9's one check.
# 2502 -> 2561 on 2026-10-16, R26 (lane-clean-a1): Model.stateSavePlan's and
# Model.stateBlockRecheck's tables and R26b's structural pin over every
# view's path to the one setText (3); and through the service harness on
# both hosts and both own-echo modes, R26a's ten (D-SRC-29 by rename and by
# re-point, D-SINK-21 and its file-link sibling, D-SRC-35 by a favourite and
# by a source verb, D3/W3's discrimination, the watchdog, the in-flight
# skip, a foreign write met by the read), R26b's two (D-SRC-46, the
# handler-write census), R26d's FRESH and R26c's file modes (14 x 4 = 56).
# The seven families R26a's premise moved were re-levelled in place, not
# added: R13 and R25a bursts, R21e D-SRC-18, R24a and R25b IN FLIGHT, R25d
# a7, and the R11 / R14 / R15 structural pins.
# 2561 -> 2565 on 2026-10-16, F4 (lane-clean-f1): "the read's bound is 2 s"
# through the service harness on both hosts and both own-echo modes (4).
# F-HARNESS-31's sixteen (R24a IN FLIGHT, R25d a7, R25b's in-flight saved
# search, R26b's census, each x 4) were re-levelled in place to the
# same-instant loss, not added.
# 2565 -> 2572 on 2026-10-17, the split's reviews P2/P3a (lane-split-f1): the
# damaged-helper reply mapped through the shared helper-damaged fixture (4),
# its routing as no_output's (1), every other reply reader unchanged by it
# (1), and Service.qml's own status branch through the harness (1).
# 2572 -> 2634 on 2026-10-20, R27 (lane-sweep-a1): R27a's waits, second
# read and read-timeout mode (window a twice, the wait's bound, window c
# three times, D-SRC-47's mechanism: 7 x 4), R27e's notice family (5 model,
# and the start/mid title and the entry-refusal journal line x 4), R27c (2
# x 4) and R27d (6 model, 3 x 4); the eviction pins were replaced, not added.
# 2634 -> 2692 on 2026-10-20, R28 (lane-sweep-a2), +58: R28a (2 model --
# the schedule, the stall notice -- and 9 x 4 through the harness: the
# silent read on its schedule, six ways the wait ends, the join, the
# restart; R27a's three window-c pins, 3 x 4, are gone), R28c's three
# resets (3 x 4), R28b (2 model, 2 x 4), R28e's two ways-back pins (2 x 4)
# and its probe line and one cap (2 model). The write-wait bound pin and
# R27e's five fixture pins were re-levelled in place.
# 2692 -> 2651 on 2026-10-20, R29a (lane-sweep-a3), -41, a DELETION the
# lead's ruling ordered: R28a's held save past the read's bound came out --
# its 2 model pins (the schedule, the stall notice) and its 9 x 4 harness
# pins, and R28c's read-state reset (1 x 4), the state it reset gone with
# it -- and one model pin came in (the withdrawal: no 74019, no notice, the
# cited names inert). R26a's two bound pins went back to 6f1d176's answer
# (saved without the read at 2 s), and the write-wait bound and R28c's two
# expiry pins were re-levelled in place to it.
# 2651 -> 2664 the same day, R29d and R29e's notice (lane-sweep-a3), +13:
# R29d through the service harness on both hosts and both own-echo modes
# (3 x 4: the unusable playlist beside A's own guide URL, the same entry
# with no source, and the seen playlist with a guide URL arriving before
# the marker lands) and the pair's notice (1 model); the shared fixture's
# three new adopt cases and R29e's "becomes the active source" sentence
# are counted inside checks that existed.
# 2664 -> 2678 on 2026-10-20 (the P3 sweep's finishing round, lane-sweep-f4):
# +4 F1 race and +4 F1 same-playlist sibling through the service harness
# (both hosts, both own-echo modes), +1 F1 model, +1 F4 (R29d's CLI origin),
# +4 F2 (window (c) decided by when the other program writes).
# 2678 -> 2679 on 2026-10-21 (lane-bounds-l, D-SRC-45 / D-LOGO-12): the
# shell's reading of the logos verb's no_cache refusal and of a summary at
# the ceiling (seen red on a mutation of Model.logoSummaryNames).
# 2679 -> 2699 on 2026-10-21 (lane-bounds-g, R30c / R30e): the shared
# logo-deadlines fixture's three numbers (2) and its thirteen summary lines
# through Model.logoSummaryNotice (13), and Service.qml's own logoFetchWatchdog
# interval and onTriggered, logoFetchProc's onRunningChanged and onExited, and
# onLogoLine's journal line, compiled against fakes (5). All 20 red against
# lane-bounds-int's Service.qml and model (17a2407).
# 2026-10-22, lane-bounds-g2 (R32f): 2699 -> 2702. D-LOGO-20's two harness
# pins (the start-up prune once, a prune at every switch naming the new
# active key; a restart's first switch) and the fixture's busy-with-names
# notice (D-LOGO-23). Both pins red on lane-bounds-int e8d2b35.
# 2026-10-22, lane-epg11 (D-EPG-11, R31a-h): 2702 -> 2711. The guide-data
# store: the old-vs-new differential over helper-written files (R31d), the
# line shape (R31b), the null-prototype index (R31a/R31f/R31g), epgEntry,
# the legacy path, index-counted coverage (R31c), Service.qml's applyEpgNow
# over both shapes (service-harness), the reader seams, and the slice an
# entry is parsed from (R31h). All 9 red on 2bb05c6 (2711 checks, 9
# failures there); each of 7 mutations of the shipping decisions reddens at
# least one of them (the lane's report).
# 2026-10-22, lane-epg11-f (the D-EPG-11 round's follow-ups): 2711 -> 2713.
# "D-EPG-11 E2-3" (the store is told from a plain map by the tag its parser
# sets, never by a key a provider can spell) and "D-EPG-11 E2-5" (count is
# distinct ids on both paths). Both red on lane-epg11's tip 40c0006 (2713
# checks, 4 failures there: these two and the two pins that now carry `kind`).
# 2026-10-22, lane-epg11-f (the round's recheck, blocker 1, rule 11): 2713 ->
# 2714. epgEntry's OWN tag gate: over an untagged map whose provider id `map`
# carries now/next, the ids `now` and `next` answer null. The E2-3 check
# stayed green with that gate reverted to the old presence guard, so nothing
# pinned it; this one is red on a 3d03526 export carrying that guard (2714
# checks, 1 failure: the programme records handed back).
# 2679 -> 2747 on 2026-10-21 (lane-bounds-s), +68: D-SG-3's probe in a
# child process over every browse and apply path and the service's (30) and
# in process (5), the shared channel-ids vector a prototype-named tvg-id adds
# (5), the shared source-urls cases for D-SINK-25 (14), the D-SINK-23 oracle
# check (1), D-PERF-3's equivalences (7), D-SINK-25's display (2), D-SINK-24's
# journal line (2) and D-PERF-4's LRU (2). 48 of them red on lane-bounds-int,
# with 3 existing checks the new shared vectors turn red there; the other 20
# pin what stayed the same (an accepted URL, a path the bug never reached);
# the lane's 22 mutations of the new code are each red (lane report).
# Merged 2026-10-21 (lane-bounds-s2): the larger of the two sides' figures
# taken at the merge of lane-bounds-s into lane-bounds-int gave 2747; the
# merged tree counts 2767 (both lanes' checks are additive).
# 2767 -> 2813 on 2026-10-22 (lane-bounds-s2, R32a-c, D-SINK-27/28,
# D-SINK-24, F-HARNESS-39): the source-urls fixture's eleven new readings
# and its `warn` flags (18 fixture checks), the R32a display and warning
# checks (7), the R32b journal checks (3), the F-HARNESS-39 pins (2), the
# redaction fixture's split-host check (1); 33 of the lane's checks red on
# the merge commit 2ffde4c, the rest green there by design (accepted
# readings, a vector the base already met); every shipping decision red on
# a mutation (lane report).
# 2026-10-22, lane-bounds-s3: the merge of lane-bounds-s2 (2813) into the
# bounds integration (2702); the larger side's floor taken at the merge, the
# merged tree's own count re-levelled below once the lane's work is in.
# 2813 / 2816 -> 2878 on 2026-10-22 (lane-bounds-s3, R32a', R32b', D-PERF-11,
# D-SINK-29/31): the merge of lane-bounds-s2 into the integration counts 2816;
# the lane adds the redaction fixture's restated vectors (38, the P1's two
# shapes, the withheld shapes and the stated cost), the source-urls fixture's
# predicate checks over every `warn` case and its four invalid typo cases
# (the sentence on the refusal), the R32a' pins (the P1, the withheld token,
# the one predicate, the error sentence, the two SINK-PATH pins through
# Service.handleControlResult and Service.raiseStreamFailure), the R32b'
# name checks and the D-PERF-11 maskUrl oracle. Red on the merge commit
# 0c59eab: see the lane report's counts; the rest on a mutation of the
# shipping decision.
# 2878 -> 2902 on 2026-10-22 (lane-bounds-s4, R32a''): the shared whitespace
# class over the whole Unicode range, the run ends and the trailing
# punctuation, the exact `js` outputs of the shared vectors (the restored
# `.`, the D-SINK-34 and D-SINK-35 costs), the second arm of the predicate
# in free text and in the form. Red on the merge commit 12228f1: see the
# lane report's counts.
# 2026-10-22, lane-bounds-i: the merge of lane-bounds-s4 (2902) into dev at
# b05c927 (2714, D-EPG-11). The larger side's floor taken at the merge; the
# merged tree counts 2914 (both sides' checks are additive; S4's map-reader
# check now names Model.epgMapEntry, the store reader keeping epgEntry).
# 2026-10-22, lane-bounds-s5 (round 6: R32a''', D-SINK-36, D-SRC-63,
# F-GATE-9): 2914 -> 2943 -- the two-class whole-range check, the run-end
# check over the 24 non-delimiters, the exact-`js` vector check, the
# D-SRC-63 boundary checks (sanitizeUrlInput, sanitizeFieldInput, the
# submit path, the CLI path, every other URL reader, the composition pin)
# and the 12 new source-urls fixture cases.
# 2026-10-22, lane-r7-code (round 7: D-SRC-64, D-SINK-38, D-SRC-65, R33a-d):
# 2943 -> 2984 -- the parked pair in the model (8: the reader, the writer,
# cloneState and parseState, the hold, the parked input, the pair/marker
# invariant, the merge, the keep rule), the four D-SRC-64 harness pins and
# the D-SINK-38 pin on both hosts and both echo modes (20), the R33a paste
# join and its structural pin (2), the R33b/R33c sentence pins (2), the
# state-keys fixture's nine parked cases and its `pending` group (10, one
# re-counted); 61 red on fe40b2c, every shipping decision red on a mutation
# (the lane report).
# 2026-10-22, lane-r8 (round 8, the round 7 integration): 2984 -> 2993 --
# the bar-set-during-hold rule (1 model + 4 harness: the parked guide URL
# rides with the entry's playlist), the held-again line names state.json (4
# harness; the F1 model check re-levelled in place), the D-SINK-38 pin
# re-levelled in place for the onHostSettingsChanged re-arm; 14 red on the
# round 7 merge 4cf8910 (the lane report).
# 0.15.0 cut, 2026-10-22: re-levelled on lane-rel-0150 (7c1d37f plus the
# version bump and the notes); the suite runs 2993 checks in both own-echo
# modes and the floor stays 2993.
# 2993 -> 3017 on 2026-10-24, P23 lane A (lane-p23-state): D-SRC-52 (+2),
# D-SRC-14 (+2), D-SRC-37 (a) (+1) and (c) (+6, the Process inventory and
# the PiP pair's one watchdog, D-PLY-26, among them), D-SRC-39 (+2), D-SRC-43 (+2), D-SRC-33 (+2), D-SRC-49 /
# D-SINK-22 (b)(c) (+4), D-REL-8 (+2), F-M3-18 (a) (+1); every one seen red
# on a9d20f9 or on the stub put back (the lane report).
# 3017 -> 3019 on 2026-10-24, P23 lane A2 (lane-p23-state, the recheck's
# blockers): D-SRC-33's notifyArgv join (+1, red on the lane's first tip:
# the argv was null) and the lastPersistFailure-removal pin (+1, red before
# the removal; D-SRC-67, P23 lane A's second finding). The D-SRC-33 harness
# check and the D-SRC-39 harness check gained assertions, not checks.
# 2026-10-24, lane-p23-model (D-SINK-30, D-SINK-23 parity, D-SINK-14, F-UX-7,
# D-LOGO-19, D-SRC-12): 2993 -> 3008 -- the display-host cut (+2), the state
# reader parity fixture (+2), the plain-http advice line (+2), the refused
# mpvArg names in the footer (+4), the decoded-once logo slots (+4), the
# casefold pin (+1); every one red on a9d20f9 or on a mutation (the lane
# report).
# 2026-10-24, lane-p23-model round 2 (D-SINK-30's logo-host readers, F-UX-7's
# footer order): 3008 -> 3010 -- the consent dialog's host through
# confirmLogosMessage (+1) and the footer's one line naming the refused
# option ahead of a kept-option warning (+1); both red on 2361574 and on the
# cut or the composer order mutated back.
# P2/P3 sweep integration, 2026-10-24 (lane-p23-int): the five lanes merged
# (harness, docs, state, model, helper) and the floor re-levelled to the
# merged tree's count, 3036 in both own-echo modes (3019 + the model lane's
# 17; the other three lanes added no node check).
# 2026-10-28, the lead (F-GATE-12): 3036 -> 3111 -- the merged tree's count.
# The floor had stayed at 3036 since 2026-10-25 while the D-SRC-69..74,
# D-PLY-30..35 and D-EPG-13 rounds added 75 checks, every one red first in its
# lane (the lane reports in QA-RESULTS), so any 75 could have been deleted with
# the gate green; the floor is again what the suite runs.
# 2026-10-28, rc-host5 (D-HOST-5, D-PLY-37, D-PLY-36, D-PLY-41): 3111 -> 3131
# -- 19 new checks in the lane and one in its recheck, every one red on
# 9e380ae or on a mutant (QA-RESULTS); the suite runs 3131.
# 2026-10-29, the security round (rc-mpvpin, rc-dest, rc-harn, rc-p1b, rc-p1c
# on sec-int): 3131 -> 3182 -- the destination, pin, classification and
# format checks, every one red on the tree before its lane or on a mutant
# (QA-RESULTS "The whole-codebase security review"); the suite runs 3182.
# 2026-10-31, the security round's second phase (lane-p2b, rc-p2a, rc-p2c on
# sec-int2): 3182 -> 3233 -- the private-argument, redaction, IPC and EPG id
# checks, each red on dev 2727179 or on a mutant (QA-RESULTS "The security
# review's second phase"); the suite runs 3233.
# 2026-11-01, D-A11Y-1's fix (75cc827, merged by the lead onto ad176d3):
# 3233 -> 3238 -- the five `fieldAccessibleValue` checks, red under the
# lead's own six mutants (QA-RESULTS "D-A11Y-1 merged"; the fix's row records
# six of its own session's); the suite runs 3238.
# 2026-11-01, lane-fix160 (D-SINK-69): 3238 -> 3240 -- notifyArgv's
# mergeConflict argv holds no source key, and the rule-15 sweep over every
# NOTIFY_IDS event; both red on rel-0160's model (968d097) and on composer
# mutants (QA-RESULTS "D-HOST-9 fixed, D-SINK-69 fixed"); the suite runs 3240.
# 2026-11-01, lane-rao-a (restart on adoption, D-SINK-70, D-PLY-51, D-PLY-52):
# 3240 -> 3272 -- the build marker over the shared argv vectors, the probe's
# launch word, the disposition, reach, fork and keep-pause rules, the start
# bound's carry, and the service-harness cases of the restart episode (the two
# regex wiring pins on the TLS reload replaced by harness calls); red on
# 202a7bc's Service.qml and model (22 harness cases, the rest by absence) and
# on 13 named mutants of Service.qml and the model; the suite runs 3272.
# 2026-11-01, rc-rao-a (the recheck of lane RA): 3272 -> 3279 -- seven
# service-harness cases: Q4's channel refusal with no observer attached, an
# episode left open by a probe that finds this build's player or none, a
# health `player restart` refusal told, the kept label spent by its start's
# ok, and the retry and intent repair starting while owed; five red on
# 072ec7d's Service.qml, all on named mutants; the suite runs 3279.
# 2026-11-02, lane-sk71 (D-SINK-71): 3279 -> 3284 -- the disposition's
# migrated-past-the-hold vectors and four service-harness cases (the late
# list, the ambiguous probe's retry, a re-probe while held, and what stays
# as it was around them); four red on 6b5ba6c, all five on ten named mutants
# of the model and Service.qml; the suite runs 3284.
# 2026-11-02, rc-sk71 (D-SINK-71's recheck): 3284 -> 3286 -- the owner's
# other rules on the late path (another source defers, the late restart goes
# out once and a refused channel stops); both red on 6b5ba6c, and red under
# lane-sk71's M3 and the recheck's X4; the suite runs 3286.
# 2026-11-02, lane-sk73: 3286 -> 3295 -- three model vectors
# (olderRestartOpen twice, olderRestartWith) and six service-harness cases
# (a deferred player re-probed, an unsafe one re-probed before its hold
# ends, a spent episode re-probed three ways, a migrated one keeping its
# expiry, a different player opening its own episode, path 6 with an
# episode open); the renamed re-probe case gained an element. Nine red on
# c510985, and each of the ten red under at least one of sixteen named
# mutants of the model and Service.qml; the suite runs 3295.
# 2026-11-02, rc-sk73: 3295 -> 3298 -- three service-harness cases: a
# migrated player's `migrated` carried into a fresh episode when a later
# probe names it under another pid (red on lane-sk73's d6a23dc, green on
# c510985: the lane's tip had dropped it), a deferred player re-probed unsafe
# stopped at once, and path 6 on the automatic restart itself (both red on
# c510985); the suite runs 3298.
# 2026-11-12, int-r34 (the merge of rounds 3 and 4 of the security review):
# 3428 -> 3695. The floor had trailed the suite; the rounds add the url-mark vectors, credential spans, fuzz and multi-insert checks
# (D-SINK-95, D-SINK-96) and the label, field-hold, session, paste-corpus
# and composer checks (D-SINK-97..99), each red on its pass's base or under
# a named mutant (QA-RESULTS "Round 3", "Round 4"); the suite runs 3695.
# 2026-11-13, dsink101: 3695 -> 3696 -- D-SINK-101's sentence for
# `unchecked_address` and its local routing (red on e17fc04's model); the
# suite runs 3696.
# 2026-11-14, dsink103: 3696 -> 3727. The floor trailed dev's 3716; D-SINK-103
# adds eleven checks -- the D-SINK-103 plan table, the reply and echo readers,
# the maintainer's case, the steady state and join, three non-confirming
# replies, the created-file echo, the watchdog and a block during the run --
# each red on 7c1784c's Service.qml and model (15 of 3727 there, the two argv
# sweeps that name the new builder among them) and under six single-decision
# mutants (QA-RESULTS "D-SINK-103"); the suite runs 3727.
# 2026-11-15, dsink102 (D-SINK-102, the player pinned to its relay): 3696
# -> 3721 -- the relay pin in the launch argv and its shared vectors, the
# refused --http-proxy and demuxer http_proxy, the bounds' relay terms, the
# probe's `relay` field, olderPlayerUnsafe, the destination rules' 5, and
# the service stopping a relay-less player at the hold's end; 41 of them
# red on 7c1784c's model and the rest under named mutants; the suite runs 3721.
# 2026-11-16, dsink102 (the review of 7c281d8): one check dropped, the
# httpProxy vectors' node half, which computed its input from each vector's
# own answer and could not go red (a fixture with a vector's answer flipped
# and another's value changed read 3721 / 0), and one added, `play`'s 8 s
# pinned to the bounds fixture's controlMs beside its two relay questions
# (red on the one-question sum); the suite runs 3721.
# 2026-11-16, the merge of dsink102 into dev (lane-merge): 3727 -> 3732.
# Both floors trailed the base, which ran 3716: dev's D-SINK-103 adds 11
# (3727) and the branch's D-SINK-102 nets 5 over that base (its 3721); the
# merged suite runs 3732, 0 failures.
# 2026-11-16, lane-r2a (round 2 of the security review, D-SINK-110): 3732 ->
# 3735 -- the shared shown-text fixture's vectors through Model.shownText
# and notifyReasonText, the typo-port name and body, and the fixture's sweep
# (140,022 inputs, three properties); all three red on 1118ffb's model and
# under six single-decision mutants of shownText (QA-RESULTS "Round 2 of
# the security review, lane-r2a"); the suite runs 3735.
# 2026-11-16, lane-r2a (round 2, D-SINK-104, -105, -111): 3735 -> 3738 --
# Model.ipcJson over every code unit against the shared reply-escapes
# fixture, Model.ID_WITHHELD and reconcileVerdict reading a withheld record
# as nothing to compare, and a reattach whose record carries no scope,
# through Service.qml's own reconcileNowPlaying. The first two red on
# cc4a798's model, each of the three red under a named single-decision
# mutant (QA-RESULTS "Round 2 of the security review, lane-r2a"); the suite
# runs 3738.
# 2026-11-16, lane-r2b (round 2, D-SINK-109): 3738 -> 3743 -- the shared
# source-host-withheld fixture through Model.sourceHostWithheld and both
# arms, sourceShownHost, the Sources list's fetching line (sourcesProbeLine),
# resolveEpgUrl's host, and Service.qml's sourceHost, statusHost, IPC
# status, timeout statuses and probe host through the service harness; all
# five red on b00bb39's model and under seven single-decision mutants
# (QA-RESULTS "Round 2 of the security review, lane-r2b"); the suite runs
# 3743.
# 2026-11-16, lane-r2b (round 2, D-SINK-100, D-SINK-108): 3743 -> 3749 --
# the shared label-readings fixture through the model (its vectors, its
# digest sweep of 75,894 labels, uniqueLabel, validateLabel, parseState)
# and addSource's custom-then-derived pair; three red on 47906bb's model,
# the rest the model's own answers, and each red under a named
# single-decision mutant (QA-RESULTS "Round 2 of the security review,
# lane-r2b"); the suite runs 3749.
# 2026-11-16, lane-r5a (round 5, D-SINK-115 to D-SINK-117): 3749 -> 3827 --
# 70 vectors in the shared source-urls fixture (each its own check), and 8
# checks of the shared host-grammar fixture (its tables against node's
# Unicode properties, the allowlist, its vectors, the sentences, the hint,
# the state reader); 66 red on e04f339's model, and 7 single-decision
# mutants red (QA-RESULTS "Round 5 of the security review, lane-r5a"); the
# suite runs 3827.
# 2026-11-16, lane-r5b (round 5, D-SINK-112): 3827 -> 3829 -- two checks
# of the one reading of a logo's address (every refused logo of the shared
# logo fixtures named by no consent line and given no file; the scheme as
# written and code-point order); 6 of 3829 red on 7329b96's model, and 6
# single-decision model mutants red (QA-RESULTS "Round 5 of the security
# review, lane-r5b"); the suite runs 3829.
# 2026-11-16, lane-r5b (round 5, D-SINK-119): 3829 -> 3831 -- the NFKC
# table against node's NFKC over every code point and the fixture, and the
# validator's refusals of a look-alike beside the IDN hosts it keeps; 14 red
# on dde6a72's model (6 of them moved vectors), 4 single-decision model
# mutants red; the suite runs 3831.
# 2026-11-16, lane-r5c (round 5, D-SINK-118): 3831 -> 3835 -- two checks
# of the shared host-grammar fixture's `engine` section (how a host is
# lowered, compared and named; a final sigma is not the own host) and two
# sigma vectors in the shared source-urls fixture; 6 of 3835 red on
# b44c7c6's model (with the source-labels and host-grammar vectors), and
# the single-decision model mutants red (QA-RESULTS "Round 5 of the
# security review, lane-r5c"); the suite runs 3835.
# 2026-11-16, lane-r5c (round 5, D-SINK-111, the owner's decision of that
# day): 3835 -> 3836 -- Model.parseState over the shared withheld-ids
# fixture, deleting each withheld id and keeping each other, red on
# 3101349's model; the suite runs 3836.
# 2026-11-17, lane-r5settle (the merge of dev e2ae4f4 into r5-build): 3836
# -> 3843. dev's D-PLY-67 and D-PLY-58 add 7 node checks without raising
# the floor (dev's stayed 3749); the merged suite runs 3843, 0 failures.
# 2026-11-17, lane-r5settle (the reviews of round 5's build, D-SINK-112):
# 3843 -> 3846 -- the column test answering as logoFile does over the shared
# logo fixtures with and without the service's map, its cost over 10,000
# rows of six shapes against validating them, and Service.qml's own binding
# of the map through the service harness; with the padded-port rows of the
# shared logo fixtures, 6 checks red on c32a936's model and each new check
# red under a named single-decision mutant (QA-RESULTS "The reviews of round
# 5's build, settled"); the suite runs 3846.
# 2026-11-17, lane-r5col (the recheck of round 5's settle, D-SINK-112):
# 3846 -> 3848 -- the column test answering as logoFile does, row by row and
# over lists, for the shared logo fixtures, the host-grammar atoms and a
# seeded set (green on 846dd43 too: it holds the reorder to the old
# answers), and its cost over 10,000 long rows against 10,000 short ones;
# with the service binding's check, which now holds the authority of a logo
# whose tail is refused, 2 of 3848 red on 846dd43's model and each new
# decision red under a named single-decision mutant (QA-RESULTS "The recheck
# of round 5's settle, settled"); the suite runs 3848.
# 2026-11-17, lane-r5fold (D-SINK-119, the owner's decision of that day):
# 3848 -> 3850 -- HOST_CASE_FOLD_RANGES held to the shared host-grammar
# fixture, refused in a host name and never made by node's NFKD fold, and
# the case_fold reason with fold_host's sentence on the playlist, EPG and
# Xtream server fields; with the fixture's new vectors and state rows and
# the whole-range check widened, 6 checks red on 9ced99c's model and each
# new decision red under a named single-decision mutant (QA-RESULTS "The
# owner's case-fold decision, built (2026-11-17)"); the suite runs 3850.
# 2026-11-17, lane-r5bound2 (the logo bound, finished, D-SINK-112): 3850 ->
# 3851 -- the service's map over 10,000 distinct logo authorities of six
# over-long shapes costs no more than over 10,000 short ones and 25 ms; with
# the shared logo fixtures' new rows, 4 checks red on 456fbd6's model and
# nine single-decision mutants red (QA-RESULTS "The logo bound, finished
# (2026-11-17)"); the suite runs 3851.
# 2026-11-18, lane-p73-settle (F-HARNESS-73's review): 3851 -> 3858. The
# floor trailed the suite since D-PLY-66 (061601f), whose 7 checks (the
# relay question after a failed open and the card it tells) did not raise it:
# 3851 on 8337100, 666e522 and 1fd76a2, 3858 on 061601f. F-HARNESS-73
# changes no model and no node test; the suite runs 3858.
# 2026-11-18, lane-plyb (D-PLY-40, the lead's call under the owner's
# standing authority of 2026-11-09): 3858 -> 3861 -- the stop's backstop
# armed with the shared fixture's `stop` and firing there, a newer start's
# ok reply ending the stop's settle, and a start issued before the stop
# leaving it standing; 3 of 3861 red on 71700f4 and six single-decision
# mutants red (QA-RESULTS "D-PLY-39, -40 and -43: the player's timing
# (2026-11-18)"); the suite runs 3861.
# 2026-11-18, lane-plyb (D-PLY-43): 3861 -> 3867 -- a play inside a settling
# stop retried on busy and no_socket, the retry starting and never zapping,
# D-LIVE-15 for a stop pressed while it is pending or its start runs, the
# queued intent drained to a start, and the retries' lock waits against the
# stop's bound; 5 of 3867 red on 775ab7b and six single-decision mutants red
# (QA-RESULTS "D-PLY-39, -40 and -43: the player's timing (2026-11-18)");
# the suite runs 3867.
# 2026-11-18, lane-plyb (D-PLY-39): 3867 -> 3869 -- playerVerbBoundMs held to
# the fixture's watchdogMs less marginMs, and the control slot's watchdog
# (play's bound and the margin, 15 s) firing there; with the rewritten
# control-share check, 5 of 3869 red on 7bcbfb4 (QA-RESULTS "D-PLY-39, -40
# and -43: the player's timing (2026-11-18)"); the suite runs 3869.
# 2026-11-18, lane-plyb-settle (the settle of three reviews of 9d604cf, the
# lead's call under the owner's standing authority of 2026-11-09): 3869 ->
# 3880 -- the stopped player's EOF while a play made after the stop is on its
# way (three), D-LIVE-15 across it, the older start's ok looked for at the
# backstop (two), the 5 s look for a superseded stop (three), the observer
# released when a newer start spawned, and the stale queued intent dropped;
# 8 of the 11 red on 9d604cf and nine single-decision Service.qml mutants red
# (QA-RESULTS "D-PLY-39, -40 and -43: the player's timing (2026-11-18)", "The
# settle"); the suite runs 3880.
# 2026-11-22, the 0.20.0 cut (the lead): 3880 -> 4069 -- re-levelled to what
# the suite runs on the tree being cut, as the release step asks; the floor
# had trailed the suite since the rounds after 2026-11-18 (D-PLY-69..79,
# D-REL-14's readers and splitter); the suite runs 4069.
# 2026-11-24, lane-relsplit4-move (D-REL-14 C4): 4069 -> 4070 -- togglePause
# called through Service.qml's forwarder (it moved into Service-rewind.js,
# and no node check had called it), red on two one-decision mutants of it
# in the code-behind and green on the parent (QA-RESULTS "D-REL-14: C4, the
# player, pip and sources move"); the suite runs 4070.
# 2026-11-24, lane-drel15 (D-REL-15): 4070 -> 4071 -- persistActiveLater,
# the root function adoptActive now defers its persistActive(key) through,
# keeps two calls in one turn as two calls, both keys in order; red on
# baea04a (no such function) and on a mutant that hands Qt.callLater
# root.persistActive (QA-RESULTS "D-REL-15: no code-behind closure outlives
# its call"); the suite runs 4071.
# 2026-11-24, lane-settle-drel15 (F-HARNESS-130): 4071 -> 4072 -- the
# harness's Qt.callLater made Qt's (a folded call at the last call's place
# with the last arguments; a call queued while a batch runs goes to the next
# batch), held by a check of the double, red on the old double (C 1, B; A,
# B1); the suite runs 4072, and 4072 without the own-write echo.
# 2026-11-24, lane-settle-drel15 (D-REL-15): 4072 -> 4073 -- adoptActive's
# own deferral and order, two migrating adoptions in one turn through its
# forwarder, red on five one-decision mutants of the fix, two of which
# (adoptActive persisting at once, and handing Qt.callLater
# root.persistActive) no other check saw (QA-RESULTS "D-REL-15 ... Round
# two"); the suite runs 4073, and 4073 without the own-write echo.
# 2026-11-25, lane-l3a (D-HOST-16): 4073 -> 4076 -- three boots of the
# shipping service over the harness's new manifestFile double (the host's
# fresh manifest at a rescan, an in-place edit through the watcher, a file
# gone at the hand-off), red on 8fa4998's Service.qml (3 failures) and on
# each of two one-decision mutants (2 failures each) (QA-RESULTS "D-HOST-16:
# the manifest re-read follows the host"); the suite runs 4076, and 4076
# without the own-write echo.
# 2026-11-25, lane-l3b (D-REL-16, L3's reading): 4076 -> 4140 -- 65 checks
# of the build stamps' reading (the shared cases of
# tests/fixtures/build-verdict.json, boots of the shipping service over its
# own file set and over one copy per code-behind and per model part of
# another build, the join with build_stamps.py --json, the `build` verb),
# red on the parent tree (64 of 65) and on 21 one-decision mutants, and the
# two D-HOST-2 text pins narrowed to the one no boot can see; the suite runs
# 4140, and 4140 without the own-write echo.
# 2026-11-25, lane-l3b (D-REL-16, L3's words; D-A11Y-14): 4140 -> 4160 --
# 20 checks of the words (the folder's eleven environments and its never
# printing a value, the footer's two rungs, the tooltip's lines, the bar's
# accessible name and its no-service reading, the guide's no-service prose,
# the service's folder), red on the parent tree (20 of 20) and on 15
# one-decision mutants; two older tooltip pins take the no-service line's
# second line; the suite runs 4160, and 4160 without the own-write echo.
# 2026-11-25, lane-l3fix (D-REL-16, the three rechecks of 1c64c77): 4160 ->
# 4171 -- one boot per code-behind whose stamp read throws (each red when its
# catch reads Service.qml's stamp), a view's report beside a model with none
# of L3's names (red first: both reports threw), four environments of
# QML_FORCE_DISK_CACHE, QML_CACHE_ENV held to what the composer reads, and
# the service's folder from a boot's environment (red first, 5 of the 6 new
# words checks); the suite runs 4171, and 4171 without the own-write echo.
# 2026-11-26, the nightly run (F-GATE-34): 4171 -> 4175 -- the guide's own
# cacheFolder and serviceMissingText bindings compiled from Guide.qml and
# run against a fake Quickshell.env (red on a guide that hands the composer
# {}, and on three more mutants); the suite runs 4175.
# 2026-11-27, lane-dh15fix (D-HOST-15): 4175 -> 4188 -- the walkers over a
# fresh API's bar config (a V4Sequence double that refuses all it was not
# measured to answer, the doubles' own check, every host section, the Array
# form beside it, absent, eleven shapes refused, the host's list in either
# form, the copy's prototype) and the service's state load in that form; 10
# of the 13 red on 27e2a84, all 13 green, each of 12 one-decision mutants
# red; the suite runs 4188.
# 2026-11-27, lane-dh15fix2 (D-HOST-15, the rechecks of 616061f): 4188 ->
# 4189 -- the copy is the host's own JSON reading and the id is matched on
# it: the doubles answer JSON.stringify of an entry and carry V4's form of
# an entry holding __proto__ (no own field, its fields on its prototype),
# which reads as absent in the window, an id only that prototype holds is
# not the plugin's, an unreadable item is passed over, keys named as
# Object.prototype's members read as the Array form does, a negative
# tagged length falls back to 4.0.x's sections and a length that is no
# number is never coerced; 2 of the 14 red on 616061f, 11 on 27e2a84,
# each of 18 one-decision mutants red; the suite runs 4189.
# 2026-11-27, the lead (D-PIP-8): 4189 -> 4190 -- an unset Hyprland
# signature hides PiP at `which`; red on the old guard (1 failure).
# 2026-11-28, the daily run (F-HARNESS-136): 4190 -> 4191 -- the service
# harness boots every service with its bar config in the fresh API's form
# through the state load, and one check observes that lever (default,
# "load", "creation", false, a refused word, the variable); red on four
# mutants of the lever.
# 2026-11-28, the daily run (D-A11Y-15): 4191 -> 4192 -- a service the bar
# is still waiting for is said to be starting; red on 4159ab8's model and
# on four mutants of the reading.
# 2026-11-28, lane-ply28fix (D-PLY-28): 4192 -> 4206 -- a play queued
# behind the start-up probe is a start owed: twelve checks through the
# service (lane-ply28r's orders 1, 2, 3 and 5, four siblings -- the sequence
# among them -- the owed start spent, D-PLY-80's pin, orders 6 and 7) and
# two of the model's fork and resync; on 7fd4dca 11 of the 14 are red (with
# the three pins this moves, 14 failures), and each is red on some of
# twelve one-decision mutants of the fix. [lane-ply28fix2: this listed "the
# sequence" twice, thirteen items for the twelve.]
# 2026-11-28, lane-ply28fix2 (D-PLY-28, the code recheck of 1411188):
# 4206 -> 4210 -- the owed start's overrule in applyProbe's unreadable
# branch (red on c1, 1 failure), the drain that spends it only on an id it
# drains (c2, 1), the EOF in a refused start's backoff as a rung (red with
# the Timer double that always read `running` false, 1; f04 4, f06 5, f12
# 3), and D-PLY-80's second pin, an older stop numbered past zaps (27 and
# 60 of 60 seeds; red on f04, f06 and f12). The new suite over 7fd4dca's
# code: 18 failures. The mutants are named in QA-RESULTS "D-PLY-28: fixed".
# 2026-11-28, the lead at the ply28 settle (the second code recheck of
# 26be748): 4210 -> 4214 -- the three one-decision mutants no check held
# (d1, d2, d3, each check red on its own) and the order e1, a refused
# start's retry zapping over a start issued during its backoff (red on
# 26be748 and on 7fd4dca; issuePlayerSession now stops the retry).
# 2026-11-28, lane-ply80s (D-PLY-80's model and shell, the judge's
# synthesis of lane-ply80-lock's census): 4214 -> 4247 -- 33 checks: the
# census read by the model (the fixture's probe vector, cut, verb words
# and caps, the builders' --socket and --seq, the decision table, the play
# fork's `held`), and the reattach's take-over, hold, later word and intent
# guard through Service.qml's own functions and the seeded world, with
# D-PLY-81's two pins. Over 9a1da41's code the new suite reads 31 failures
# (28 of the new checks and the three structural pins they move); the five
# green there (the builders, the stop before the probe, U7, J12 and the
# D-PLY-81 pins) are each red on a one-decision mutant (p6/p7, m3, m4, s7,
# p10). The model half alone (its commit): 4219. [2026-11-29, lane-ply80fix2,
# on the records recheck of b193431: counted check by check, the 31 are 27
# new checks, the rewritten order-2 promise and the three structural pins,
# and SIX new checks are green there, the D-PLY-81 pins being two checks.]
# 2026-11-29, lane-ply80fix2 (D-PLY-80, the code and records rechecks of
# b193431): 4247 -> 4251 -- the take-over's 5 s look with the other shell's
# later start still listed (U15's other order, the code recheck's RN1: red
# on b193431, where the look stopped the player over that start, 1 failure);
# the take-over over another build's player with the channel list landing,
# no start sent (red with the take-over removed, which sends `player start`
# of X over the stop, 16 failures); the look at the taken-over stop's own
# record (red on the later word read at `>=`, 3); the session record spent
# as stopped, observed with the decision unstubbed (red on settleOlderStop
# without its noteSessionOutcome, 1).
# 2026-11-29, lane-ply80fix3 (D-PLY-80, the second rechecks of e124a42, the
# lead's C1, C3 and C4): 4251 -> 4258 -- the later-word rule waiting for a
# later word the census still lists: a later start holding the lock at the
# backstop, with and without the taken-over stop listed beside it at the
# look, and a later stop holding it (each red on e124a42), the later stop
# found by the look itself (red on the stop half removed, 2), J5 with the
# lock holder listed (red on the look's yield asked past 0, 1), the
# own-verb guard (red on play() keeping the pending confirmation, 1); and
# the socketless census rows read as a probe's `pending` (red on e124a42's
# fixture and on a foreign word that counts seq 0, 1 each).
# 2026-11-29, lane-ply80fix4 (D-PLY-80, the third rechecks of 0e96046):
# 4258 -> 4260 -- C1's two choices: the word it acts on, a later stop
# waiting behind the later start that holds the lock (red on the word asked
# only at the record, 1), and the number its hold waits at, a poll that
# still lists the held start (red on e124a42 and on the hold opened at the
# taken-over stop's number, 1).
# 2026-11-29, lane-ply83 (D-PLY-83 and D-PLY-84, the lead's calls L1 and
# L2): 4260 -> 4270 -- a wait asks past the number it was opened past: the
# other shell's later stop after the start it waits on, at the first poll or
# the second; its later start; the tie at this shell's counter; the
# take-over's own wait; the take-over's wait asked at or past the taken-over
# stop; and every answer to a take-over's look or backstop that lists a word
# past the stop ending it: the record past with no player yet, no player
# under the record at or below the stop, the backstop's survivor stop, the
# 72-cell table and the seeded world where the other shell keeps issuing
# (each of the ten red on 9659d2f, 12 failures with the two amended checks;
# each of 17 one-decision mutants red).
# 2026-11-29, lane-ply83fix (the rechecks of eb0f5ee): 4270 -> 4276 -- a
# take-over's wait asks past every verb still to act (a lower stop the
# taken-over one waited behind, a lower start still to run, and the
# rechecks' wider world scan with its seven seeds: each red on eb0f5ee);
# L2's intent guard and its highest-word choice (each red on the mutant
# that had passed the whole suite); and D-PLY-85's residual pinned (red on
# its candidate).
# 2026-11-29, lane-ply83b (the lead's calls L5 to L9): 4276 -> 4281 -- L5's
# premise driven cell by cell with a census double that lists this shell's
# own verbs as long as they live, its (a) and (b) with RC-H (red on play()
# clearing stopInherited and on a backstop armed with a channel named) and
# its (c) (red on a stop of this shell's leaving the flag set); L6's five
# ends of a take-over's settle (red on 0f546b0); RC-C (red on a bound
# renewed by every later word); and D-PLY-82's class at a lower start
# pinned (red on L2 asked past 0). The D-PLY-85 pin became the check of
# L8, nine rows, in place.
# 2026-11-29, lane-ply83bfix (the rechecks of 955a8eb): 4281 -> 4284 -- a
# wait whose verb outlives its bound over an idle player ends there (red on
# 955a8eb's renewal every 59 s, and on the poll's issue or the highest
# listed verb, which stop a later start's player); the re-read's number
# dropped at every answer (red on 955a8eb); and D-PLY-87 pinned (red on its
# candidate). [2026-11-30, lane-ply83cfix: not at every answer -- dropped at
# the re-read's own answer and kept through any other while the re-read is
# owed; at a no-player answer inside the re-read's window that clear decided
# a stop (the records recheck of 7cc599b's X1).]
# 2026-11-30, lane-ply83cfix (the rechecks of 7cc599b, the lead's call M1):
# 4284 -> 4289 -- a second answer inside the re-read's window (the health
# tick's relay probe, the socket hunt's last try, an unreadable answer)
# keeps its number, so the other shell's next start at this shell's counter
# is waited out and its channel named: the window's eight rows, the
# observer-first four, a wait's re-read raced six ways, the records
# recheck's X1 (each red on 7cc599b), and the re-read spent (a busy slot, a
# resync's overrule, its own unreadable answer; red on 7cc599b by the
# number and on the guard mutants). [2026-11-30, lane-ply83efix, on the
# records recheck of e609619: "the re-read spent" is red on 7cc599b by the
# number and on g1; g2 reddens only the window check of these five.]
# 2026-11-30, lane-ply83efix (the rechecks of e609619, the lead's call O1):
# 4289 -> 4291 -- the unreadable-answer guard held in the two orders that
# no check had driven with an unreadable second answer: the observer first
# (six rows: a truncated line or an error reply, three worlds of the other
# shell's start @8) and a wait's re-read raced (four rows: the two answers,
# with and without the observer's attach), each row red on 7cc599b,
# 955a8eb, 0f546b0 and 9659d2f; the first red on the guard kept only while
# `probeRetried` is set (x1), the second on it kept only while a stopped
# start is looked for (x8, every row) and on x1 (its two rows with the
# attach), each mutant red over the whole node suite.
# [2026-12-01, lane-rereadfix: "the re-read spent" above is retitled -- a
# fire that meets the socket hunt's probe in the slot restarts the timer
# and the re-read goes out once the slot is free, and a resync inside the
# window carries the re-read along -- and its busy and resynced rows now
# name Z (D-PLY-89, D-PLY-90).]
# 2026-12-01, lane-rereadfix (D-PLY-87, -89, -90 and -91 built together,
# the lead's calls N3, O2 and P1 to P12): 4291 -> 4306 -- fifteen checks:
# D-PLY-91 (a) and (b), a stop inside the re-read's window, the observer's
# attach and EOF before a stop, an intent inside the window (S3), the three
# restart intents, D-SINK-71's memo, a start in the slot at the fire, a
# resync inside the window, the 16 LQ rows the lead accepted (each red on
# 6ea092b), the guard against a play that stops the timer (green on
# 6ea092b, red on `asking` without the timer), the timer stopped at an
# overrule, and three residuals pinned as they stand (D-PLY-92, -93, -94);
# six committed checks amended in place, red first.
# 2026-12-01, the lead, on the rechecks of e7c0ad4 (the lead's call P14):
# 4306 -> 4307 -- D-PLY-96 pinned as it stands (red on 6ea092b by its timer
# cell alone, red on m15).
# 2026-12-03, lane-a11y13 (D-A11Y-13, D-A11Y-16): 4307 -> 4313 -- six checks
# of Model.viewMark, viewMarkIndex and viewMarkY, the place an item view is
# put back at when its model comes back; each of five one-decision mutants
# reddens one to four of them.
# 2026-12-04, lane-lookfix (D-PLY-86, -88, -92, -93, -94, -96 and -97; the
# lead's calls V1 to V14): 4313 -> 4346 -- 33 checks of the design round's
# orders: 27 red on 12598a4 (D-PLY-103's pin among them, new with D-PLY-86's
# look, and the accepted ends H3, BK-E4other, C1 and BK-88stuck), the guard
# Q5 green there and red on m15, and five residuals pinned as they stand
# (D-PLY-98 to D-PLY-102), equal on 12598a4 and each red on a one-decision
# mutant; nine committed checks amended in place, red first.
# 2026-12-10, lane-dh20 (D-HOST-20, commit 1): 4346 -> 4352 -- the suite
# ran 4351 on 04647710, and one check is added: every event notifyArgv
# composes posts as app IPTV with no `--transient` and no host bypass name,
# green on 04647710 and red with the app set to omarchy-action, 6 failures,
# and with `--transient` appended, 10.
# 4352 -> 4371 on 2026-12-10 (D-HOST-20, lane-dh20, commit 2): three model
# checks (playerWindowCounted, the classification of every notice kind, the
# hold and its bound) and sixteen through Service.qml (H1-H14 with H12b, and
# the view read that answers nothing) -- sixteen red on 04647710's tree, the
# three that guard against holding too much green there, and each of
# eighteen one-decision mutants red (docs/QA-RESULTS.md, "D-HOST-20").
# 4371 -> 4378 on 2026-12-11 (D-HOST-20's rechecks, the fix lane): a window
# that closes after twenty looks (H15), the player's window between two
# others (H16, H17), D-HOST-22's ghost (H18), the teardown's flush over the
# kind's last id (H13b), a wait that reads negative, and the harness's
# console keeping every level -- each red on a mutant the old suite let
# through or on the change it pins (docs/QA-RESULTS.md, "D-HOST-20: the
# recheck's findings").
# 4378 -> 4379 on 2026-12-11 (D-HOST-20, the lead's settle): H13c, two
# kinds flushed at teardown in the order they came, red with the flush
# cut to its first card and with it reversed; H8 gains a maximized player
# window in place, red with a snapshot that reads any mode as bit 2
# (docs/QA-RESULTS.md, "D-HOST-20: the lead's settle").
# 4379 -> 4383 on 2026-12-11 (D-SINK-121, dsink121): a --demuxer-lavf-o
# token naming libcurl (FFmpeg n9.1's prefer_libcurl) is refused in every
# spelling, the shared argv vector's refusals beside it, and libcurl is on
# no protocol list the model writes. [Round 2, the recheck's F2: this said
# three of the four new checks were red on a00f2c58's model. Two were, the
# spelling check and the vector's rejects, with the changed words-equal-
# fixture check beside them; the list check was red on a mutant that adds
# libcurl to it; and the vector's argv check, the parity every vector gets,
# was never red.] (docs/QA-RESULTS.md, "D-SINK-121").
# 4383 -> 4390 on 2026-12-11 (D-SINK-121 and D-SINK-122, round 2): a token
# is judged by its ASCII-folded text, FFmpeg's own fold -- asciiFold over
# every UTF-16 code unit, the case spellings refused and kept, a key that
# folds to rtsp_transport warned -- with a shared argv vector (its argv and
# rejects checks) and two handoff vectors; on 271bfd26's model five red, the
# vector's argv check and the silent handoff vector green on both sides
# (docs/QA-RESULTS.md, "D-SINK-121 and D-SINK-122").
# 4390 -> 4391 on 2026-12-11 (the settle of round 2, U3): one more shared
# handoff vector, FFmpeg's own spelling of a quiet rtsp_transport followed
# in the same list by a case-spelled one, warned; red on a model whose
# search goes on over the raw text after a quiet match (docs/QA-RESULTS.md,
# "D-SINK-121 and D-SINK-122: the rechecks of round 2, settled").
# 4391 -> 4395 on 2026-12-11 (F-GATE-37, fgate37): a token is refused
# exactly for the keys every ffmpegSections section classifies pinned,
# forbidden or removed and kept for the allowed and warned; method,
# enable_drefs and use_absolute_path refused in every spelling and case
# (D-SINK-124, D-SINK-125); and a shared argv vector (its argv and rejects
# checks). On f497078d's model three red (both checks and the rejects), the
# vector's argv check green on both sides by construction
# (docs/QA-RESULTS.md, "F-GATE-37").
# 4395 -> 4399 on 2026-12-11 (D-HOST-23, the lead's call J3): a token naming
# the rtp demuxer's rtp_flags refused in every spelling and case, with
# rtsp_flags and that demuxer's other keys judged as they were; the word
# rtp_flags catching no classified key but that one, and the rtp demuxer's
# section classified; and a shared argv vector (its argv and rejects checks).
# On a model without the word, three of the four red and two older checks
# with them, the vector's argv check green on both sides by construction
# (docs/QA-RESULTS.md, "D-HOST-23: rtp channels on mpv 0.42").
# 4399 -> 4400 on 2026-12-12 (D-SINK-129, the daily run): the shared
# fixture's literalDot hosts through Model.hostNameRefused and the form's
# sentence; red on dev's model with two older fixture checks.
# 4400 -> 4456 on 2026-12-12 (D-SRC-78, lane A1 of the keep18100 round): the
# shared fixture state-repair.json through Model.parseState and the writer
# (T1 21, T2 20 and its coverage check), the writer's identity (T4), sameState
# (T6), the merge (T7, 4), the save site through Service.qml on both hosts
# (T5a, 6) and R20a's written vocabulary (2). Red on c6d7d5ba's model and
# service and on the mutations each names (docs/QA-RESULTS.md, "D-SRC-78:
# saved sources a validator refuses are kept (lane A1, 2026-12-12)").
# 4456 -> 4471 on 2026-12-12 (D-SRC-78 and D-SRC-82, lane A2 of the
# keep18100 round): the stored pointer, the cap, the keys, the edit and the
# removal of a record kept for repair in the model (T9, T11 2, T12, S8's
# readers, the "kept" notice, the fixture's coverage of its new rows), and
# through Service.qml on both hosts the pointer and its mirrors (T5b 2), the
# probe commit's key (T9) and the migration (T19). Red on 8e05fb55's model
# and service and on the mutations each names (docs/QA-RESULTS.md, "D-SRC-78:
# keys, the stored pointer and the migration (lane A2, 2026-12-12)").
# 4471 -> 4498 (D-SRC-78, lane B, 2026-12-12): 27 checks of the row, the
# form, the probe's match, the kept guide address and the words (T13 to
# T17, 13), and through Service.qml on both hosts the service's verbs on a
# source kept for repair (T18, 14 = 7 x 2). Red on 29a25d32's model and
# service and on the mutations each names (docs/QA-RESULTS.md, "D-SRC-78:
# the repair row, the form and the service (lane B, 2026-12-12)").
# 4498 -> 4524 on 2026-12-13 (the keep18100 settle, the lead's calls J53 to
# J63): lane S1's 13 -- the migration's kept key (D-SRC-84, in the model and
# through Service.qml), the merge's pointer and same-address drop
# (D-STATE-13, D-STATE-14), the migration's guide slot and its words
# (D-SRC-85, D-SRC-86, through Service.qml too) and the adopt fixture's
# coverage -- and lane S2's 13: the shared fixture's case 14 (T1, T2) and
# its four update rows with their coverage check, the held field's stars
# for a control character, the three key allocation sites, the service's
# two `userRefused` lines (F-GATE-39), and the generated V4 text's join to
# its generator (F-GATE-40). Each red on the old code or on the mutation it
# names (docs/QA-RESULTS.md, "The keep18100 review's defects, settled
# (lane S1, 2026-12-13)" and "The keep18100 review's test gaps and comments,
# settled (lane S2, 2026-12-13)").
# 4524 -> 4525 on 2026-12-13 (lane S3 of the keep18100 settle): the
# same-address drop's conflict names the guide only when it was not carried
# (D-STATE-14). Red on a5f8f696's model, 1 failure (docs/QA-RESULTS.md,
# "The keep18100 verifiers' findings, settled (lane S3, 2026-12-13)").
# 4525 -> 4643 on 2026-12-20 (the look-alike round, D-SINK-140 and
# D-SINK-142), re-levelled to the count on the tree: the rounds since the
# keep18100 settle, never re-levelled, and this round's checks (the label
# vectors, SLASH_ALIKE held to the fixture, the alike sentence). On
# cbe1afa1's model 11 fail: 9 of this round's and 2 of D-REL-16's, which
# read git and fail on an archive (docs/QA-RESULTS.md, "The look-alike
# round: delimiter skeletons from ICU (2026-12-20)").
# 4643 -> 4647 on 2026-12-20 (the settle of the look-alike round's review,
# J259 to J261), re-levelled to the count on the tree: "D-SINK-142 (J259)",
# the typed and the stored, lowered forms read alike; "D-SINK-140 (J260)",
# the plain fold asked beside the look-alike fold; and J261's equality of
# the model's two tables to the fixture. J259's and J260's red on
# bd6d8aee's model, J261's under in-memory mutations of the tables
# (docs/QA-RESULTS.md, "The review of the look-alike round, settled
# (2026-12-20)"). The fourth is the fixture check of J259's new
# source-urls.json row (traced by the settle's verifier, J268). 4647
# checks, 0 failures, on the records lane's tree.
# 4647 -> 4659 on 2026-12-22 (the free-text round, D-SINK-137, D-SINK-139,
# D-SINK-143, D-SINK-147 and F-GATE-43), re-levelled to the count on the
# tree: the free-text block's eleven checks over the shared fixture
# tests/fixtures/free-text-fold.json (10 of them red on 5822e0bf's model)
# and F-GATE-43's run of scripts/gen-label-readings.mjs --check (absent on
# 5822e0bf) (docs/QA-RESULTS.md, "The free-text round: encoded and
# look-alike delimiters (2026-12-22)"). 4659 checks, 0 failures.
# 4659 -> 4661 on 2026-12-22 (the settle of the free-text round's review,
# J294 to J315), re-levelled to the count on the tree: J301's check of the
# three letterless 1M shapes through Model.redactUrls (red on the model
# without freeTextMayAdd's letter clause, 249 ms against 100) and J305's
# run of scripts/gen-free-text-cases.mjs --check (absent before; red on a
# missing file and on one cell changed without regenerating)
# (docs/QA-RESULTS.md, "The review of the free-text round, settled
# (2026-12-22)"). 4661 checks, 0 failures.
# 4661 -> 4664 on 2026-12-22 (the D-SINK-151 round, the lead's calls J323
# to J339), re-levelled to the count on the tree: J329's check of
# Model.tvgIdRefused over the free-text superset and the fixture's sha,
# J331's check of its memo (each text asked twice), and J330's run of
# scripts/gen-withheld-ids.mjs --check; the first two red on 180e6f71's
# model, the third absent there (docs/QA-RESULTS.md, "D-SINK-151: a `t:`
# id read as the free-text fold writes it (2026-12-22)"). 4664 checks, 0
# failures.
# 4664 -> 4666 on 2026-12-22 (the settle of the D-SINK-151 round's review,
# the lead's calls J340 to J358), re-levelled to the count on the tree:
# J340 and J341's check of the memo's null prototype and of the names an
# object inherits, integer-like keys and lone surrogates against the
# memo-off answer (red on 3170121f, which has no tvgIdMemoRenew), and
# J342's check that the fold's two walks agree (red on three walk mutants)
# (docs/QA-RESULTS.md, "The review of the D-SINK-151 round, settled
# (2026-12-22)"). 4666 checks, 0 failures.
# 4666 -> 4667 on 2026-12-22 (the settle of that settle's verify, the
# lead's call J359), re-levelled to the count on the tree: J359's check of
# the fold's walk predicate on each side of its bound (red with the bound
# at 256 and below 4,096) (docs/QA-RESULTS.md, "The settle's verify,
# settled (J359)"). 4667 checks, 0 failures.
# 4667 -> 4668 on 2026-12-23 (the D-SINK-149 round, the lead's calls J360
# to J382), re-levelled to the count on the tree: J380's check that what
# each parse-time cutter stores (tests/fixtures/free-text-fold.json's
# `cutters`) reads at Model.redactUrls as the helper prints it, but for a
# printed URL's scheme on the four rows it names, and that Model.sinkText
# shows no run of the credential the helper's printed form does not (red
# over a3f79424's stored texts on 48 rows). 4668 checks, 0 failures.
# 2026-12-23, the settle of the D-SINK-149 round's review (the lead's
# calls J383 to J399 and J401 to J412): the floor stays 4668, the count on
# the tree. J380's check now reads 260 rows, J397's 195 cut rows and
# J389's R52 among them, a count inside that one check, not a new check
# (docs/QA-RESULTS.md, "The review of the D-SINK-149 round, settled
# (2026-12-23)").
# 4668 -> 4678 on 2026-12-24 (the D-SINK-156 round, the lead's calls J418
# to J438), re-levelled to the count on the tree: ten D-SINK-156 checks,
# the `deleting` corpora built as the fixture pins them, Model.shownText
# over the entity corpus with J436's output pin, over the census, the
# stand-in corpus, join6 and standin6 (four), over the host sweep and the
# trailing corpus (J433, J434), over the 3,304 ordinary texts, and the
# label paste over the entity corpus and the line-separator layouts and
# over the ordinary texts (red on 4b0110d1, the host and trailing check
# on the union alone; the corpus build and the ordinary texts green there
# by design) (docs/QA-RESULTS.md, "The
# D-SINK-156 round: the deleting sinks read what the guide reads
# (2026-12-24)"). 4678 checks, 0 failures.
# 4678 -> 4679 on 2026-12-24 at the round's settle (the lead's calls J451
# to J472), re-levelled to the count on the tree: J459's check that every
# label row's paste, as Model.sanitizePasteInput stores it and
# Model.labelSinkText shows it, prints no fake credential (red on the
# label rule ungated, rows 203, 211 and 219, and with J453 off, rows 236
# to 238) (docs/QA-RESULTS.md, "The review and its settle (2026-12-24)").
# 4679 checks, 0 failures.
# 4679 -> 4727 on 2026-12-24 (D-LOGO-28, the lead's calls J700 to J724),
# re-levelled to the count on the tree: the 48 checks between
# `// BEGIN D-LOGO-28` and `// END D-LOGO-28` -- the model's reading of
# the helper's survey reply (12), the real verb's stdout handed to it (3,
# J712), the service's slot in the harness (20) and the guide's own text
# compiled (13). All 48 red on df8864be with the new harness; 67 of 70
# one-decision mutants red and three equivalent, each named
# (docs/QA-RESULTS.md, "D-LOGO-28: the consent count off the main thread
# (2026-12-24)"). 4727 checks, 0 failures.
# 4727 -> 4753 on 2026-12-24 at the settle of that round's review (the
# lead's calls J725 to J734 and the settle lane's J735 and J736),
# re-levelled to the count on the tree: the block is 74 checks, 26 more --
# the ground an ask stands on, in the model and through the service and
# the guide (10, J725 and J735), the owed exit of a helper the bound gave
# up on (5, J726), the bound at a folder change (2, J734), the confirm
# with no source (1, J728), the refused write, the guide's sentence for
# it, the give-up's folder and the reply's bytes in every width (4, J729),
# the helper's stderr line read redacted with the a11y host's reply held
# to the real verb's stdout (2, J732), and the dialog's close in a turn of
# its own with no binding asked to update inside its own update (2, J736;
# the guide stand-in refuses such an update as Qt does, F-HARNESS-176).
# 29 of the 74 red on cd975c42's code; 37 of 39 one-decision mutants red,
# and the two that survive named (docs/QA-RESULTS.md, "The review of
# D-LOGO-28, settled (2026-12-24)").
# 4753 checks, 0 failures.
# 4753 -> 4754 on 2026-12-25 (the verify of D-LOGO-28's settle, the lead's
# call J739): one row, a source switch 20 s into a running survey arms the
# whole bound again. Red under the verify's mutant, a restart made only
# when no bound runs (the consent block: 75 checks, 1 failure, this row);
# 75 and 0 on the tree (docs/QA-RESULTS.md, "The verify of D-LOGO-28's
# settle (2026-12-25)").
# 4754 -> 4755 on 2026-12-25 (the settle of the pre-cut review, the lead's
# call J840): one row, each of the codec's two refusals, idna and
# idna_bidi, says its own sentence over every fixture row of its reason.
# Red, with the host-grammar vector row, on the model mutated to send
# every refusal to either reason (docs/QA-RESULTS.md, "The pre-cut review
# of the unreleased range (2026-12-25)").
# 4754 -> 4765 on 2026-12-25 (the helper-slot round, the lead's calls J885
# to J894): eleven rows in tests/service-slot-rows.js -- D-STATE-18,
# D-SRC-103 and their controls, J889's sweep and its self-test, and
# F-HARNESS-183's engine facts. Five are red on 3de17811's service with
# the new harness (11 checks, 5 failures), 0 on the fix (docs/QA-RESULTS.md,
# "The helper-slot round (D-HOST-26 measured, D-STATE-18, D-SRC-103;
# 2026-12-25)").
# 4768 since the settle of its review (2026-12-25, the lead's call J907):
# three rows in tests/service-slot-rows.js, each red on the one mutant the
# review found surviving (a held add then a switch, a no-start probe told
# as timed out, a kept cancel leaving the probe watchdog armed). Counted
# as 4765 (the review's whole-suite run on b9710dfc) plus the driver's
# 14 rows against 11; the whole suite was not run (the heavy lock was
# held past 40 minutes).
# 4769 on the tree that holds both (the second integration of 2026-12-25):
# the pre-cut settle's one row and the helper-slot round's fourteen.
# 4769 -> 4772 on 2026-12-26 (D-LOGO-32, the nightly; the lead's call J941):
# the fetch line's one reader, onLogoLine's parse count, and the fetch's
# own argv run on the shipping helper; all three red on c51d2a12's model
# and service (docs/QA-RESULTS.md, "D-LOGO-32 (2026-12-26)").
# 4772 -> 4774 on 2026-12-26 (F-GATE-54, the nightly; the lead's call J943):
# the model's exported argv builders and Service.qml's Process ids, each
# read from the code and held to a class; red on a model copy with a new
# builder and a service copy with a new slot (docs/QA-RESULTS.md,
# "F-GATE-54 (2026-12-26)").
# 4774 -> 4775 on 2026-12-27 (F-HARNESS-178, the nightly; the lead's call
# J1001): one row in tests/service-slot-rows.js, the eight handler shapes
# J889's sweep let through and eight beside them; red on 3764201c's sweep,
# 11 of its 16 shapes read otherwise (docs/QA-RESULTS.md, "F-HARNESS-178:
# the slot-handler sweep's holes closed (2026-12-27)").
# 4775 -> 4777 on 2026-12-28 (D-HOST-18, the nightly; the lead's call
# J1100): the reading of a shell facade that can hand no service, and the
# bar's words on one; red on 10ded60d's model and on five mutants
# (docs/QA-RESULTS.md, "D-HOST-18: the bar on a facade that hands no
# service (the daily run, 2026-12-28)").
NODE_CHECKS_MIN=${NODE_CHECKS_MIN:-4777}
# 1047 -> 1084 and a11y 34 -> 35 on 2026-10-12, D-REL-5: the split model's
# script and ceiling tests (tests/test_split_model.py, test_release.py), the
# .mjs byte scans, the ledger's resolver over every part, and the fidelity
# guard over every model file. The python floor sat one under the 1048 on the
# tree before them; it is level again. 1084 -> 1123 the same day, D-REL-5
# round 2: the Model-member judge (11), every static import form and the
# unreadable-model message (11), the generated header and the dropped-line
# record (7), the shipped Model.js refusal (6), and F-HARNESS-19's shell pin (4).
# 1123 -> 1143 on 2026-10-12, D-SINK-19 round 10 (R20f): the chain's 12
# (the merge never levelled them), round 10's six R20a helper tests and the
# ledger's two R20e cases.
# 1126 -> 1136 on 2026-10-13, F-HARNESS-20: tests/test_harness_home.py, run.sh's
# harness_env and seeding asked where the SHIPPED helper, Python and mpv land,
# against a decoy home the shield must not touch (10).
# 1153 -> 1152 on 2026-10-13, D-SINK-19 round 11 (R21d): test_state's six
# round-9/10 key tests (pendingEpg, entryInputs, epgSetAt, their stdout and
# slot pins) replaced by five for the migration marker and the withdrawn
# set time; and 1152 -> 1153 the same day, the ledger's withdrawn-symbol
# waiver (tests/test_defect_ledger.py, 1).
# 1153 -> 1170 the same day, round 12 (R22): test_state's twelve R22a helper
# cases (what `state init` found, that it never rewrites what it could not
# parse, every verb refusing an unread state), tests/test_shipped_copy.py's
# three (R22c, no shipped string sends the user to a retired setting) and the
# ledger's two (R22d, an unused waiver is red; the twenty are gone).
# 1170 -> 1180 the same day, round 13 (R23b, R23d): test_state's ten
# StateNeverBlocksTest cases, the real helper as a subprocess with a timeout
# over a FIFO, a socket and a directory at the state path, a file where the
# state directory should be, and a symlink to a 0000 file.
# 1180 -> 1194 on 2026-10-14, round 14 (R24b, R24d, F-HARNESS-25):
# test_state's eight StateSymlinkTest cases and the not-a-dir verb case
# (9), StateInitDeadlineTest's three (the init's own SIGALRM), and
# tests/test_harness_home.py's two PrivateBusIsolatesHome cases (private-
# bus.sh and the filewatch spike run for real against a decoy home).
# 1194 -> 1202 the same day, round 15 (R25c, D-SRC-34, F-HARNESS-27):
# test_state's five StateFolderLinkTest cases and FolderLinkSiblingsTest's
# one (the real helper over a link at the state folder and at every other
# folder ensure_private_dir makes), the in-process init's alarm (1), and
# test_logos's logo-folder link (1).
# 1202 -> 1229 on 2026-10-15, D-LOGO-13: tests/test_logo_chunks.py (27), the
# canonical PNG over ordinary images -- what it keeps and drops, what it
# refuses, `write_logo` and both branches of `logos --fetch`, and Qt drawing
# the canonical file and the original identically.
# 1229 -> 1240 on 2026-10-16, D-LOGO-14 and D-EPG-6 (levelled for 0.14.2):
# GifCanvasTest (7), a GIF's canvas as its frames' edges over GIFs built in
# the test, and EntityDeclarationTest (4), an XMLTV feed that declares an
# entity refused and one that does not parsed as before.
# 1240 -> 1272 on 2026-10-17, D-REL-7 landed on dev: tests/test_split_helper.py
# (27), the split script's every decision and the stub's one-namespace
# property over synthetic one-file helpers and this tree; and test_release's
# five for the parts (the resolver both ways, an unreadable list, the parts as
# shipped sources, the whole helper and nothing else under bin/ shipping).
# 1272 -> 1284 on 2026-10-17, the split's reviews P2/P3a/P3b (lane-split-f1):
# the damaged-part matrix over the real helper (16 damages as subtests of one
# test, and its intact control: 2), nothing runs before every part is checked
# (2), the symlinked stub and plugin directory (2), the check's last-line rule
# (1), and --seal (5). The bytecode directory's exemption became a stray in
# place, not added.
# 1284 -> 1293 on 2026-10-17, the split follow-up's P1/P2a-c/P3s
# (lane-split-f2): an add and an ff update cloned under core.autocrlf=true
# (1), a CRLF part matching its entry in the gate (1), a name starting with
# "." ignored by the gate and the stub (1) and by the real helper's verbs
# (1), parts of two releases refused both ways (2: the control, the mixes),
# every step of an update emulated and every byte prefix of the stub (2),
# and --version through a symlink to the stub (1). The last-line rule became
# the entry rule in place, and --seal's stale-line case became its removal
# of that line, not added; the matrix's subtests went 16 -> 18, gaining a
# FIFO, a part of another release, an entry one byte short and __pycache__,
# and losing the wrong last line and the swap file (now the ignored case).
# 1293 -> 1321 on 2026-10-20, D-M3U-1 (lane-m3u-a1): tests/test_m3u_bounds.py,
# 28 cases -- the per-channel caps over a few KB per field (16), the fixtures
# untouched by every cap and parsed alike line by line and whole (3), the
# memory limit observed in a subprocess, refusing ordinary inputs when set
# low and leaving RLIMIT_DATA at 512 MiB when run as the program, and a
# local source no longer reserving the input cap (7), and
# the TLS context built ahead of the limit, verifying (2). 25 of them seen
# red against 0.14.2 (85206f2); the other three pin what did not change.
# 1321 -> 1342 on 2026-10-21, D-SRC-13 / D-M3U-3 / D-M3U-4 (lane-bounds-p):
# tests/test_reply_bounds.py, 21 cases -- the playlist status line's warnings
# bounded by count through the verb with the cap lowered (2), the memory
# limit lifted before every status write and every printed line, observed
# in a real helper process at each open and each write (5) and in process
# by call order (1), every counted sentence for one and for many (3), and
# the rule-15 replies: tracks (4), the first-load reason (3), main()'s
# answer to a bug (3). 16 seen red on f55a32f, the other 5 on a mutation of
# the shipping decision. test_m3u_bounds's "leaves RLIMIT_DATA at 512 MiB"
# case became "holds it while parsing and lifts it after", in place.
# 1321 -> 1338 on 2026-10-21 (lane-bounds-l): tests/test_logo_ceiling.py (7),
# D-LOGO-12's ceiling on what a source's logo folder holds, over a real
# local TLS server with the cap lowered, and D-SRC-45's no_cache answer;
# test_failed_marks's MissingIdTest (1), the rule-15 sibling; and
# tests/test_epg_retention.py (9), D-EPG-7's compact retention held
# byte-identical to f55a32f's output, its measured cost, and the bounded
# time memo. All seen red on f55a32f except the three differential cases,
# which compare against f55a32f itself and were seen red on four mutations.
# LogoFetchCapTest was rewritten for the ceiling in place, not added.
# 1342 / 1338 -> 1359 on 2026-10-21, the two lanes together (lane-bounds-int).
# 1359 -> 1390 on 2026-10-21 (lane-bounds-g, R30a-c / R30e, D-SRC-59,
# D-SRC-60): tests/test_fetch_bounds.py (16) -- the five redirect methods of
# both openers closing a 3xx body unread (2), the whole download held to one
# deadline over a local scripted server with the deadline lowered (7), the
# status line's text redacted then cut (3), stale temporaries swept by the
# first write into a folder (4); tests/test_logo_run.py (15) -- one logo's
# and the run's deadline and a redirect body over TLS (3), the memory limit
# observed in a real helper process (1), the folder lock (3), the ceiling's
# sweep of unnamed files and of a stale temporary (3), the folder's age and
# its mark (3), the shared fixture (2). 29 red on lane-bounds-int (17a2407),
# the other 2 on a mutation of the shipping decision.
# 1359 -> 1391 on 2026-10-21 (lane-bounds-h, the bounds sweep's round 2):
# tests/test_epg_parse_bounds.py (24) -- D-EPG-10's guide-channel cap with
# MAX_CHANNELS and EPG_MAX_GUIDE_ID lowered, through the parse and the verb
# (6); every EPG counted sentence for one and for many (2); D-EPG-8's
# qualifier strip held equal to the old pattern as an oracle, the display
# name folded and cut before keying, _IPV6_LITERAL held equal to its old
# form (6); D-EPG-9's backward pass read-counted and differential against
# lane-bounds-int (4); the duplicate key's stop half (3); the ASCII-only
# time memo (1). tests/test_helper_regex_guard.py (7), the R30g regex
# review guard over copies of the parts and over lane-bounds-int's helper.
# test_reply_bounds (1): "[1 character not shown]". And two more in
# test_epg_parse_bounds (LinearSiblingsTest): split_groups, build_alias's
# bare lists and addrNameConflicts, one pass each, held to lane-bounds-int.
# 15 seen red on lane-bounds-int, the rest on a mutation of the shipping
# decision.
# 1390 / 1391 -> 1422 on 2026-10-21 (lane-bounds-h2): the merge of
# lane-bounds-h onto the integration branch that holds lane-bounds-g, the
# two lanes' suites together, counted by the gate on the merge commit.
# 1422 -> 1434 on 2026-10-21 (lane-bounds-h2, R32d, D-EPG-12):
# tests/test_epg_parse_bounds.py (9) -- _EPG_NAME_NOISE's rewritten
# alternative held equal to the old pattern as an oracle (2, red on two
# mutations of the new one), the one fold both sides of the name key take
# (4, red on the base), the two guide caps at their boundary (3, red on
# the off-by-one mutations); tests/test_helper_regex_guard.py (3) -- the
# guard over a copy of the parts carrying the old pattern, the grader on
# named shapes, flags it cannot read refused (all red on the base's guard).
# 2026-10-22, lane-bounds-g2 (R32f): 1390 -> 1399. tests/test_logo_run.py
# (5): a busy run announces the present names read-only (D-LOGO-23), a
# failed URL tried once a run (D-LOGO-22, pinned as it stands), a logo's
# budget never more than what is left of the run (recheck M8), the folder
# marked before the first fetch, a held folder left by prune and said once
# (D-LOGO-21); tests/test_fetch_bounds.py (3): trailers past the deadline
# refused off the main thread (recheck M1), another uid's temporary left
# (M4), every env lever on a bound lower-only (F-HARNESS-36);
# tests/test_clipboard.py (1): the clipboard variable lower-only. 5 of the 9
# red on lane-bounds-int e8d2b35 (and the busy-run test changed in place),
# the other 4 on a mutation of the shipping line (scratchpad g2-red).
# the two sides' larger floor, the bounds integration, 2026-10-22
# 1434 -> 1443 on 2026-10-22: the H2 and G2 merges together (lane-bounds-int 84cf2d1).
# 2026-10-22, lane-epg11 (D-EPG-11): 1443 -> 1447. tests/test_epg.py
# EpgNowLineShapeTest (4): one channel fragment per line (R31b), the empty
# map's shape, an untitled programme never written (R31c), a legacy
# single-line file rewritten by the recompute. All 4 red on 2bb05c6.
# 2026-10-22, lane-epg11-f (F-GATE-8): 1447 -> 1448. tests/test_split_model.py
# test_a_name_mentioned_only_in_a_comment_or_a_literal_is_not_an_import: the
# relinker reads a part's CODE for cross-part references, not its comments or
# literals. Red on lane-epg11's tip 40c0006 (one.mjs imported `g, C` out of a
# comment and a string there).
# 1359 -> 1375 on 2026-10-21 (lane-bounds-s): tests/test_proto_v4.py (11),
# D-SG-3's probe and D-PERF-3's equivalences in Qt's own V4 offscreen under
# prlimit, all 11 red on lane-bounds-int; tests/test_trim_guard.py (5), the
# guard below, its whole-tree case red on lane-bounds-int (26 sites).
# Merged 2026-10-21 (lane-bounds-s2): the larger of the two sides' figures
# taken at the merge of lane-bounds-s into lane-bounds-int gave 1390; the
# merged tree counts 1406.
# 1406 -> 1409 on 2026-10-22 (lane-bounds-s2): tests/test_redaction_cost.py
# (2) -- D-PERF-6's anchored scheme-run match against the old search on
# every window of 900 ordinary strings, and R32a's free-text host rule --
# and tests/test_player.py (1), R32b's `<token>` placeholder for a bearer,
# basic-auth and scheme-less proxy value. All 3 red on 2ffde4c, with 5
# existing tests the shared fixtures turn red there.
# 2026-10-22, lane-bounds-s3: the merge of lane-bounds-s2 (1409) into the
# bounds integration (1443); the larger side's floor taken at the merge.
# 1443 / 1462 -> 1466 on 2026-10-22 (lane-bounds-s3): the merge counts 1462;
# test_redaction_cost (+1: the one predicate, host_withheld, and its token),
# test_player (+3: the P1's URL through the stub mpv's error line into the
# `player start` reply's reason, D-SINK-31's `Stream` fallback through
# player_target, R32b''s non-option-shaped names as <token>). The R32a'
# host test and test_e of the regex guard are changed in place.
# 1466 -> 1476 on 2026-10-22 (lane-bounds-s4, R32a''): test_helper (+3: the
# exact `py` outputs, the one whitespace class against the fixture over the
# whole range, the second arm), test_model_regex_guard (+7, the D-PERF-11
# guard's own tests).
# 2026-10-22, lane-bounds-i: the merge of lane-bounds-s4 (1476) into dev at
# b05c927 (1448); the merged tree counts 1481 (additive).
# 2026-10-22, lane-bounds-s5 (round 6): 1481 -> 1485 -- test_source's
# D-SRC-63 reader test (+1), test_model_regex_guard's three F-GATE-9 tests
# (+3); test_helper's class test and exact-`py` test rewritten in place.
# 2026-10-22, lane-r7-code (round 7: D-SRC-64, D-SINK-38, D-SRC-65, R33a-d):
# 1485 -> 1487 -- test_state's D-SRC-64 test (+1: a hand-run `state` verb
# keeps the parked pair and prints its hosts only), test_model_regex_guard's
# R33d test (+1: `globalThis.RegExp(` and `window.RegExp(`); both red on
# fe40b2c (the lane report).
# 2026-10-22, lane-r7-docs (round 7: D-SINK-37, D-DOC-22, D-DOC-23,
# D-DOC-24): 1485 -> 1492 -- tests/test_doc_host_mode.py (+7), the joins
# between the documents' mode sentences and the host scripts' lines, the
# backup names and the scripts' templates, UX-SOURCES 2.3's caps and the
# model. Red on fe40b2c's documents (7/7) and on a host copy with one
# command changed (2/7, 4/7); see the lane report.
# 2026-10-22, lane-r8 (the round 7 merge): the two lanes' floors added,
# 1487 + 7 = 1494 -- both lanes' tests are on the merged tree.
# 2026-10-22, lane-r8 (round 8): 1494 -> 1496 -- test_doc_host_mode's
# PinReachedCase (+1: every EXPECT pin is reached by a backticked citation)
# and the UX-SOURCES 5.4 cap test (+1); both red on 4cf8910's documents.
# 0.15.0 cut, 2026-10-22: re-levelled on lane-rel-0150 (7c1d37f plus the
# version bump and the notes); the suite runs 1496 and the floor stays 1496.
# 2026-10-24, the P2/P3 harness round (lane-p23-harness): 1496 -> 1506 --
# tests/test_plugin_id.py (+3: every literal copy of the plugin id against
# manifest.json, F-HARNESS-4), tests/test_crlf_fixtures.py (+4: the two
# carriage-return fixtures under .gitattributes, F-HARNESS-34) and
# tests/test_split_model.py (+3: the manifest's name lists as a checked
# record, F-GATE-10); each seen red on a9d20f9 (the lane report).
# 2026-10-24, lane-p23-docs: 1496 -> 1521 -- tests/test_check_sr_register.py
# (+13, F-M3-20; red on a9d20f9: three register rows cited nowhere outside
# the register -- their ids are NOT written here, this file is in the
# corpus that checker scans) and tests/test_check_readme_notices.py (+12,
# F-HARNESS-35; red on a9d20f9: README.md:767 and :776). Both run the
# shipping checker, never a copy. The first version of this raise was a
# SECOND `${PY_TESTS_MIN:-1518}` line left below the old `:-1496` one; a
# `${X:-n}` default binds only while X is unset, so the first line won and
# the gate's floor stayed 1496 with both new test files deletable (P23
# recheck, 2026-10-24). One assignment per floor, edited in place.
# 2026-10-24, P23 lane A: 1496 -> 1502 -- tests/test_state.py's StateModeTest
# (+6), the helper's `state mode` verb (D-SRC-49, D-SINK-22 (b)(c)); 5 errors
# and 1 failure with the module on a9d20f9's tree (no such verb).
# 2026-10-24, lane-p23-model: 1496 -> 1498 -- test_helper's state reader
# parity test (+1, the shared state-reader-urls fixture) and its casefold
# pin (+1, red with the fixture absent or an entry removed).
# 2026-10-24, lane-p23-model round 2: 1498 -> 1499 -- test_logos pins the
# logo-host cut at `;`, `=` and `&` through logo_host, logo_survey and the
# refusal line (+1; red on 2361574 and with the cut mutated out of logo_host);
# the shared logo-survey fixture's new case runs under the existing test.
# 2026-10-24, lane-p23-helper (the P2/P3 round's helper lane): 1496 -> 1517
# -- tests/test_fetch_bounds.py LookupBoundTest (+5, D-SRC-62, four red on
# a9d20f9 and one on a mutation), tests/test_logo_run.py (+2 for the
# D-LOGO-17 count cap, +7 for the D-LOGO-22 memo, all red on a9d20f9),
# tests/test_cache.py (+1, the memo goes with a removed source, red),
# tests/test_rewind.py (+2, F-RWD-8, red on a9d20f9 and on a return-on-seek
# mutation), tests/test_census_dates.py (+4, F-EPG-24, red on a9d20f9 at
# four blocks). The suite runs 1517 and the floor is 1517.
# 2026-10-24, lane-p23-helper round 2 (the recheck's blockers): 1517 -> 1521
# -- tests/test_census_dates.py (+1, the matcher discharges every OPEN entry
# a block carries; red on the `next()` version under all eight seeds),
# tests/test_rewind.py (+2, a stray playback-restart before the seek event
# is not the landing; both red on the count-any-restart mutation),
# tests/test_fetch_bounds.py (+1, the resolver's worker blocks SIGALRM and
# the main thread keeps it; red when the block is dropped and when the
# lookup runs on the main thread). The suite runs 1521 and the floor is 1521.
# P2/P3 sweep integration, 2026-10-24 (lane-p23-int): re-levelled to the
# merged tree's count, 1565 = 1496 + 10 (harness) + 25 (docs) + 6 (state)
# + 3 (model) + 25 (helper); the suite runs 1565 and the floor is 1565.
# 2026-10-25, lane-fh44 (F-HARNESS-44): 1565 -> 1580 -- tests/test_harness_shader_seed.py
# (+15): run.sh's --seed-cache parser and reset_scratch_cache, open-scenario.sh's
# shader_seed_take and shader_cache_holds, the names joining the two, and a guard
# against assigning a bash special name (GROUPS bit the first run). 13 failures
# and 1 error on 448db72's export; one test red on each of two mutations (the
# seed copied before the wipe; holds ignoring a file's size). The suite runs 1580
# and the floor is 1580.
# 2026-10-28, lane-doc28 (D-DOC-28): 1580 -> 1668 --
# tests/test_check_double_encoding.py (+23), the guard over throwaway
# repositories and through `python3 -I` as the gate runs it; each of 18
# mutations of the guard turns at least one red (the lane report). The other
# 65 were already running on da0000d (1645 in its gate) under a floor left at
# 1580 since 2026-10-25, so any 65 of them could have been deleted green;
# the floor is again what the suite runs.
# 2026-10-28, rc-doc28 (the recheck): 1668 -> 1671 -- three cases for the
# guard, each the only one red on a mutant the 23 let through: two damaged
# glyphs in one run (a scan that stopped at a run's first hit), a middle dot
# written twice (only the A-tilde lead flagged), and U+10FFFD (no F4 lead).
# 2026-10-28, the lead (merge of rc-ply35 and rc-doc28): 1671 -> 1679 --
# tests/test_player_bounds.py's eight (D-PLY-35: the helper's bounds equal the
# shared fixture's, and the recheck's worst-path walks), red first in the lane
# and its recheck; the suite runs 1679 and the floor is 1679.
# 2026-10-28, rc-host5 (D-PLY-36): 1679 -> 1685 -- test_player_endings.py's
# four and test_player.py's D-PLY-36 verb test in the lane, the window-runs-out
# reply in its recheck; red on 9e380ae or on a mutant; the suite runs 1685.
# 2026-10-29, the security round (same merges): 1685 -> 1789 --
# test_destinations.py, test_mpv_options.py, test_stub_mpv_pins.py and the
# pin, read-back, gate and stub cases beside them, red first in their lanes
# or on a mutant; the suite runs 1789.
# 2026-10-31, the second phase (same merges): 1789 -> 1841 -- test_epg_id_controls,
# test_epg_dtd_subset, test_epg_episode_digits, test_logo_escapes,
# test_logo_scans and the args-from-env, options-file and title cases, red
# first in their lanes or on a mutant; the suite runs 1841.
# 2026-10-31, after the system update (rc-repair, rc-exc on sec-int5): 1841 ->
# 1886 -- test_model_members (the guard that reads the QML itself),
# test_a11y_premise (the dated exception) and test_release (no cut while it
# stands), each red first or on a mutant; the suite runs 1886, one of them
# the excused premise test, reported as a skip.
# 2026-11-01, D-A11Y-1 merged: the exception removed, so the premise test
# passes rather than skips; still 1886.
# 2026-11-01, lane-host9 (D-HOST-9): 1886 -> 1894 -- test_host_load_patch,
# the three joins that keep the theme's Color in the plugin's QML on Qt 6.12
# (the host root's pragma, the installed quickshell's rewrite, the rewrite
# reaching every shipped file) and the premise that Qt's Color wins without
# them; red on a pragma-less host copy (1), on Arch's unpatched quickshell
# 0.3.2-1 (4), on a Guide.qml importing QtQuick 6.12 (1) and, for the
# premise, on a copy qualified as Commons.Color (1); the suite runs 1894.
# 2026-11-01, rc-host9: 1894 -> 1896 -- the fourth join (the host's own
# entryPointUrl and Util.fileUrl hand every entry point over as a local
# file:// URL, the only kind the patch rewrites) and its judge's control; red
# on three host mutants (fileUrl returning the path, entryPointUrl returning
# the path, and returning Qt.resolvedUrl of it), 1 each.
# 2026-11-01, lane-fix160 (D-HOST-9 fixed): 1896 -> 1914 -- test_theme_names
# (17: the guard on the tree and on its mutants, a Qt and a Quickshell module
# copied with one colliding export added among them) and test_host_load_patch
# 10 -> 11 (the premise that Qt's Color wins in the shipped files is replaced
# by the fix's statement, without the rewrite every theme name is the
# theme's, red on rel-0160; and a synthetic premise that the guard's rule
# still holds on the installed Qt); the suite runs 1914.
# 2026-11-01, rc-fix160: 1914 -> 1918 -- test_theme_names 17 -> 20 (a qmldir
# type with no version on the Qt side and on the host kit's, and a spread
# `...Color`, each green under lane-fix160's guard) and test_host_load_patch
# 11 -> 12 (the stub reader sees a qmldir singleton and a version-less type;
# it returned {"Util"} of four); the suite runs 1918.
# 2026-11-01, lane-rao-a (restart on adoption, D-SINK-70): 1918 -> 1938 --
# test_player_launch (8: the verdict on real processes, the build), the gate
# and replacement classes of test_player (10: FeedGateTest, ReplaceTest), the
# marker over the shared vectors (1) and the replace path's bound walk (1);
# red on 202a7bc (but FeedGateTest's counter-case) and on 15 named mutants of
# launch_verdict, feed_gate, adopt_or_spawn, the probe and the carry; the
# suite runs 1938.
# 2026-11-01, rc-rao-a (the recheck of lane RA): 1938 -> 1942 --
# WrapperSpawnTest (3: a user's `mpv` wrapper that runs the player as its
# child, appends to it, or backgrounds it; red on 072ec7d, player_foreign)
# and the replacement of a socket answered by a process with no token of ours
# (1: red on the mutant that adopts it); the suite runs 1942.
# 2026-11-02, lane-sk72: 1942 -> 1951 -- WrapperSpawnTest 3 -> 6 (D-PLY-61:
# an exec wrapper and a child wrapper that append keep one player across two
# zaps and a second start, and a wrapper that appends a second socket option
# is still replaced; the appending-wrapper case now plays its zap) and
# ProbeTlsTest +6 (D-SINK-72: a marked player reads migrated, the second
# probe of a migrated player, the load's clear, a refused load keeps the
# mark, and the two fail-safe directions); red on c510985 or on a named
# mutant of launch_verdict or the mark; the suite runs 1951.
# 2026-11-02, rc-sk72: 1951 -> 1952 -- ProbeTlsTest +1 (D-SINK-72: a
# `player start` that adopts a marked player clears it too; red on the
# mutant that clears it only for `play`). The five launch vectors it added
# are one test; the suite runs 1952.
# 2026-11-12, int-r34 (the merge of rounds 3 and 4 of the security review):
# 2130 -> 2382. The floor had trailed the suite; round 3 adds tests/test_url_marks.py and the mark, credential, cut, growth, stop
# bound and budget tests across the redaction-cost, fold, cut, attribute
# grammar and group-split modules, each red on its pass's base or under a
# named mutant (QA-RESULTS "Round 3"); the suite runs 2382, 1 skipped.
# 2026-11-13, dsink101: 2382 -> 2397 -- tests/test_stream_lookup.py
# (D-SINK-101: a cached channel's host name looked up at play time and every
# address judged as a literal, with a stated resolver only; red 12 of 15 on
# e17fc04 and under 12 single-decision mutants, QA-RESULTS "D-SINK-101");
# the suite runs 2397, 1 skipped.
# 2026-11-13, dsink101's review round: 2397 -> 2400 -- the playlist's own
# host asked too (one test flipped, four added in tests/test_stream_lookup.py:
# a local answer refuses, a public one plays, a proxied source's failed
# lookup passes, the class its fetch connected to; red on 5f46d7c, 11
# failures with subtests, and under 8 single-decision mutants); the suite
# runs 2400, 1 skipped.
# 2026-11-13, the check of 8804d96: 2400 -> 2401 -- check_proxied records a
# typed first hop answering a global address as global
# (test_a_typed_first_hop_answering_a_public_address_is_no_local_source, red
# on 8804d96); the suite runs 2401, 1 skipped.
# 2026-11-14, dsink103: 2401 -> 2427. The floor trailed dev's 2414; D-SINK-103
# adds tests/test_state.py's StatePrivateTest, thirteen tests of the helper's
# `state private` over the kernel's own answers (a 0644 target behind a link
# into a 0755 folder, a 0644 file, a 0600 one left alone, nothing there, a
# link to nothing and one into a missing folder, a directory, a FIFO, a real
# root-owned target, a failed chmod, a chmod that changes nothing, a broken
# folder link, the verb as the service runs it under a 0277 umask), red on
# 7c1784c 13 of 13 and under four single-decision mutants (QA-RESULTS
# "D-SINK-103"); the suite runs 2427, 1 skipped.
# 2026-11-14, the dsink103 settle lane: 2427 -> 2433 -- six StatePrivateTest
# tests of the undo of a refused create (five under a 0277 umask and a chmod
# that changes nothing: the created file removed, a link's created target
# removed and the link kept, a replacement left, a link to the created file
# not followed, a found file's refusal naming no creation; and one whose
# open of the path after the create fails, `unreachable`, the file
# removed), red on 106092c's helper 5 of 6 and under five single-decision
# mutants (QA-RESULTS "D-SINK-103", the settle lane); the suite runs 2433,
# 1 skipped.
# 2026-11-15, the lead after the branch's recheck: 2433 -> 2434 -- one
# StatePrivateTest test, an in-place write into the created file before the
# refusal left with its bytes, red on d726878's helper (QA-RESULTS
# "D-SINK-103", "The undo, rechecked"); the suite runs 2434, 1 skipped.
# 2026-11-14, dsink102 (D-SINK-102, the relay the player will be pinned to
# as its HTTP proxy): 2401 -> 2474. The floor had trailed the suite, which
# ran 2416 on the lane's base (7c1784c plus the lifted stream_answer_refusal
# and its 2 tests in tests/test_stream_lookup.py); tests/test_relay.py adds
# 58 -- head parsing, authentication, the judgment of every answer, check
# and use, keep-alive, rewriting, the tunnel, the user's own proxy, the
# peer-uid filter, the control socket, a typed URL's first hop, a dead first
# address, and the verb's lifecycle -- red 58 of 58 on 7c1784c and under 22
# single-decision mutants of the relay; the suite runs 2474, 1 skipped.
# 2026-11-15, dsink102 (the launch path, the load and the adoption bound to
# the relay): 2474 -> 2506 -- tests/test_relay_player.py's 29 (the build
# gate's relay, the spawn, the load's token and read-back, pinned and
# refused schemes, the first load the relay refused, the probe and the
# orphan check), the relay pin's shared vectors, the stagger bound and the
# relay pin's read-back forms; 28 of the 29 red on 7c1784c and every one
# under a named single-decision mutant; the suite runs 2506.
# 2026-11-16, dsink102 (the review of 7c281d8): 2506 -> 2509 -- a
# backgrounded player is its relay's child through the shipping start (red
# under the spawn's subreaper call removed, 4 of 4), a relay that never
# answers stops that player too (red on 7c281d8), and the walk of `play`
# (red on the one-question sum and under a third question); the suite runs
# 2509.
# 2026-11-16, dsink102 (the relay's own findings of the branch's conformance
# review, lane-relay-internals): 2509 -> 2527 -- tests/test_relay.py's 16
# (the settle wait, a typed URL's first hop bound to its own host and port,
# directly and through the user's proxy, a later head's bound, a tunnel's
# close of both sides, the control socket's uid check, the connection and
# control caps, the lookups' stack size and their cap, the same-inode guard
# on the socket, a SIGTERM's kill of a group child that ignores it, the
# refusal of a --child that is not the relay's own, and the off-lead SIGTERM
# through the child's pidfd in a pid namespace, a reused pid included) and
# tests/test_relay_player.py's 2 (relay_request's pid comparison, the
# control socket's mode under umask 022); 8 red on 26400dd's code and every
# one red under a named single-decision mutant; the suite runs 2527.
# 2026-11-16, dsink102 (the launch and load findings of the branch's
# conformance review, lane-launch-load): 2527 -> 2534 --
# tests/test_relay_player.py's 7: what the relay inherits at its exec and
# the player holds (0-4, the player neither listener), the relay's core
# limit at its exec, a start whose load the relay registered out of shape
# (its spawn stopped), a relay socket path past sun_path refused before the
# older player is touched, the registration's shape over `play`, and the
# spawn's relay wait's per-question bound (two). 4 red on a863b59's code
# (plus the orphan check's relay socket and the two walks, amended), the
# rest each red under a named single-decision mutant; the suite runs 2534.
# 2026-11-16, dsink102 (the branch's recheck, lane-settle): 2534 -> 2540 --
# tests/test_relay_player.py's 4: something other than a socket at the
# relay's socket path and a folder at the options file's path (D-PLY-68)
# each refused before the older player is touched, a fresh spawn the TLS
# read-back refuses stopped, and one a newer channel plays on kept;
# tests/test_relay.py's 1, the cap on the lookup of the user's proxy's name;
# tests/test_clipboard.py's 1, its reap's identity check (F-HARNESS-114).
# 4 red on de058b3's code, the rest each red under a named single-decision
# mutant; one amended (tests/test_player.py, D-PLY-57's kept case); the
# suite runs 2540.
# 2026-11-16, the merge of dsink102 into dev (lane-merge): 2540 -> 2585.
# On the base's 2414, dev's tree adds 45 test functions (D-SINK-103's 20,
# and 25 more in the five commits after its merge, which left the floor at
# 2434) and the branch 126 (its 2540); the merged suite runs 2585, 1
# skipped.
# 2026-11-16, lane-r2a (round 2 of the security review, D-SINK-110): 2585
# -> 2597 -- tests/test_shown_text.py's 12: the shared shown-text fixture's
# vectors, the fast path, idempotence, its sweep (the run's size and three
# properties) and the stderr writers (log(), the traceback kept in lines and
# read whole, shown_lines). 8 red on 1118ffb's helper, the rest each red
# under a named single-decision mutant (QA-RESULTS "Round 2 of the security
# review, lane-r2a"); the suite runs 2597, 1 skipped.
# 2026-11-16, lane-r2a (round 2, D-SINK-104, -105, -111): 2597 -> 2621 --
# tests/test_reply_shown.py's 24: the escapes over every code point through
# emit and write_status, every REPLY_READINGS path at emit and in a status
# file, the scope and id readings, the shared withheld-ids fixture, every
# state verb, the playlist and guide status files, play and status against
# FakeMpv, and the write side (the target, tracks, the first load). All 24
# red on cc4a798's helper, and every one of 38 single-decision mutants red
# (QA-RESULTS "Round 2 of the security review, lane-r2a"); the suite runs
# 2621, 1 skipped.
# 2026-11-16, lane-r2b (round 2, D-SINK-109): 2621 -> 2634 --
# tests/test_shown_source_host.py's 13: the shared source-host-withheld
# fixture, both arms and the printer, every fetch sentence and status that
# names the host in both verbs against a local literal, a refused
# connection to a dotless typo with nothing looked up, channels.json's
# host kept, and D-SINK-83's rule on the real host. 12 red on b00bb39's
# helper, each of 14 single-decision mutants red (QA-RESULTS "Round 2 of
# the security review, lane-r2b"); the suite runs 2634, 1 skipped.
# 2026-11-16, lane-r2b (round 2, D-SINK-100, D-SINK-108): 2634 -> 2646 --
# tests/test_label_readings.py's 12: the shared label-readings fixture
# through the helper's port (vectors, the digest sweep, unique_label,
# check_custom_label, normalize_state), the state verbs and sentences over
# a scratch state folder, and the load's cost. 10 red on 47906bb's helper,
# 13 single-decision mutants red, the critique's two each on the sweep
# (QA-RESULTS "Round 2 of the security review, lane-r2b"); the suite runs
# 2646, 1 skipped.
# 2026-11-16, lane-r2c (round 2, D-SINK-106, D-SINK-107): 2646 -> 2663 --
# tests/test_usage_errors.py's 17: every kind of usage error the helper's
# verbs can raise, on the command line and in the private list, naming its
# options and no value, the whole of stderr the same whatever the value,
# the refused private list answered as a verb, every parser in the tree the
# helper's, the names and the kind read directly, and the two journal lines
# that named a channel id. All 17 red on 3e78cc3's helper, 14
# single-decision mutants red (QA-RESULTS "Round 2 of the security review,
# lane-r2c"); the suite runs 2663, 1 skipped.
# 2026-11-16, lane-r2settle (round 2's two reviews, D-SINK-111 and
# F-HARNESS-116): 2663 -> 2668 -- tests/test_reply_shown.py's 4 (the probe
# reply prints its record's id as held and reads the rest, in the boundary
# and through `player probe`; the `failed` reply withholds a legacy mark,
# with no channel list and with one) and tests/test_helper_loader.py's 1
# (the loader writes no bytecode beside the stub). 8 of the 29 in the two
# files red on 7b99ad6, and 6 single-decision mutants red (QA-RESULTS
# "Round 2's reviews, settled"); the suite runs 2668, 1 skipped.
# 2026-11-16, lane-r5a (round 5 of the security review, D-SINK-113,
# D-SINK-114): 2668 -> 2679 -- tests/test_destinations.py's
# ProviderChosenRefusalTest (9: every refusal of a destination the provider
# chose names no host and no verb, the proxied target, the cached literal at
# play, the hint's password refusal, the journal line), tests/
# test_provider_hosts.py's 1 (a refusal after the lookup) and tests/
# test_mpv.py's 1 (no user name the path holds is printed). All 11 red on
# 3101349 with 7 rewritten tests, 8 single-decision mutants red (QA-RESULTS
# "Round 5 of the security review, lane-r5a"); the suite runs 2679, 1
# skipped.
# 2026-11-16, lane-r5a (round 5, D-SINK-115 to D-SINK-117): 2679 -> 2704 --
# tests/test_host_grammar.py (20: the tables against unicodedata, stringprep
# and urlsplit, the vectors, the state reader, the differential over 19,999
# addresses in both mirrors and Qt's engine, the fetch path, the streams),
# and one new test each in test_source, test_destinations, test_shown_text
# and test_stream_host_names, and two in test_reply_bounds for one replaced.
# 52 tests red on e04f339 (with three rewritten: test_network_sentences'
# two and test_logo_escapes' one), 16 single-decision helper mutants red (QA-RESULTS
# "Round 5 of the security review, lane-r5a"); the suite runs 2704, 1
# skipped.
# 2026-11-16, lane-r5b (round 5, D-SINK-112): 2704 -> 2711 -- tests/
# test_host_grammar.py's LogoDifferentialTest (6: both readings and both
# surveys equal over 8,386 logos, every counted logo asked of the
# connection at its host and port, every refused one refused before it,
# and Qt's engine) and tests/test_logos.py's 1 (the three unreadable
# addresses refused as logo_host, and the run's refusals the survey's).
# 19 tests red on 7329b96 with the differential erroring, 9 single-decision
# helper mutants red (QA-RESULTS "Round 5 of the security review,
# lane-r5b"); the suite runs 2711, 1 skipped.
# 2026-11-16, lane-r5b (round 5, D-SINK-119): 2711 -> 2718 -- tests/
# test_host_grammar.py's 6 (the NFKC table against unicodedata, the A-label
# invariant over the corpus, IdnFetchTest's 3 -- the connection and the Host
# header handed the A-label, a host the codec refuses refused before any
# lookup, the policy's home -- and Qt's engine against the table) and
# tests/test_host_names.py's 1 (a look-alike never looked up). 27 tests red
# on dde6a72, 8 single-decision helper mutants red (QA-RESULTS "Round 5 of
# the security review, lane-r5b"); the suite runs 2718, 1 skipped.
# 2026-11-16, lane-r5c (round 5, D-SINK-118): 2718 -> 2724 -- tests/
# test_host_grammar.py's EngineReadingTest (4: the shared fixture's
# `engine` section through the helper, a final sigma is never the own
# host, a channel typed as its playlist was is its own host at the parse
# and at play, a status names a literal with its brackets),
# EngineLoweringTest (Qt's lowering table against the fixture's node half,
# and the `engine` section in Qt's engine) and the differential's status
# host against Model.hostOf. 10 tests red on b44c7c6 (with test_source's
# two fixture tests and the vectors), and the single-decision helper
# mutants red (QA-RESULTS "Round 5 of the security review, lane-r5c"); the
# suite runs 2724, 1 skipped.
# 2026-11-16, lane-r5c (round 5, D-SINK-111, the owner's decision of that
# day): 2724 -> 2727 -- tests/test_reply_shown.py's
# LegacyIdsDeletedOnLoadTest (3: normalize_state over the shared
# withheld-ids fixture, the last-played and session records, and the ids it
# deletes being the ids a reply withholds), with round 2's state-verb test
# rewritten for the deletion; red on 3101349 (QA-RESULTS "Round 5 of the
# security review, lane-r5c"); the suite runs 2727, 1 skipped.
# 2026-11-17, lane-r5settle (the merge of dev e2ae4f4 into r5-build): 2727
# -> 2736. dev's F-HARNESS-113 and D-PLY-67 add 9 python tests without
# raising the floor (dev's stayed 2668); the merged suite counts 2736.
# 2026-11-17, lane-r5settle (the reviews of round 5's build, D-SINK-112,
# D-SINK-119): 2736 -> 2737 -- tests/test_destinations.py's
# RedirectHostTest (a redirect to a host not written in ASCII refused at the
# connection before any lookup, its A-label followed, both openers); with
# the padded-port rows of the shared logo fixtures and the host-grammar
# atoms, 7 tests red on c32a936 and 4 single-decision helper mutants red
# (QA-RESULTS "The reviews of round 5's build, settled"); the suite runs
# 2737, 1 skipped.
# 2026-11-17, lane-r5fold (D-SINK-119, the owner's decision of that day):
# 2737 -> 2741 -- tests/test_host_grammar.py's recomputation of
# HOST_CASE_FOLD_RANGES from encodings.idna.nameprep over every code point,
# the NFKD fold's tripwire and CaseFoldEngineTest (the table, the refusals,
# the sentence and Model.parseState's drops in Qt's engine), and
# tests/test_relay.py's refusal of such a name before any lookup; with
# test_stream_host_names' reading count re-levelled, 14 tests red on
# 9ced99c and 5 single-decision mutants red (QA-RESULTS "The owner's
# case-fold decision, built (2026-11-17)"); the suite runs 2741, 1 skipped.
# 2026-11-17, lane-r5bound2 (the logo bound, finished, D-SINK-112): the
# floor stays 2741 -- the bound adds fixture rows and corpus logos to
# existing tests, 4 of them red on 456fbd6, and no test; the suite runs
# 2741, 1 skipped.
# 2026-11-18, lane-p73 (F-HARNESS-73): 2741 -> 2765. The floor trailed the
# suite on dev fdba6be, which counts 2752 (D-PLY-66 and F-HARNESS-87 added
# tests without raising it); tests/test_parse_margin.py adds 13 (the logo
# scheme shortcut held to urlsplit's reading, the parse's authority and group
# memos held to no memo, their keys, bounds and taking), 13 red on fdba6be and
# each of 16 single-decision helper mutants red (QA-RESULTS "F-HARNESS-73: the
# parse margin (2026-11-18)"); the suite counts 2765.
# 2026-11-18, lane-p73-settle (the reviews of 93bd2cf): 2765 -> 2769 -- the
# memos' key cap (PARSE_MEMO_KEY_CHARS), once for each memo, the group
# counts held to literals, and RuleOrderTest (name, zone, label); with the
# case-colliding netloc pairs and the group memo's size, 3 tests red on
# 93bd2cf, 16 errors on fdba6be (RuleOrderTest green there, which it pins),
# and 10 single-decision helper mutants red (QA-RESULTS "F-HARNESS-73: the
# parse margin (2026-11-18)"); the suite counts 2769.
# 2026-11-18, lane-dl30 (D-LOGO-30, the lead's call under the owner's
# standing authority of 2026-11-09): 2769 -> 2772 -- tests/test_logo_readings.py
# (3: logo_is_web over a literal table, and the parse's kept logos and
# over-length count); LogoSchemeShortcutTest rewritten to both readings
# keeps its 5. 7 of the two files' 20 tests red on 103ed5f and seven
# single-decision helper mutants red (QA-RESULTS "D-LOGO-30: one reading of
# a logo's scheme (2026-11-18)"); the suite counts 2772.
# 2026-11-18, lane-plyb (D-PLY-40): 2772 -> 2773 -- the walk of the shipping
# player_stop under the player-bounds virtual clock (13.25 s, held inside the
# fixture's `stop` less the margin), red under a fixture mutant and a helper
# mutant (QA-RESULTS "D-PLY-39, -40 and -43: the player's timing
# (2026-11-18)"); the suite counts 2773.
# 2026-11-18, lane-plyb (D-PLY-39): 2773 -> 2794 -- tests/test_player_bounds.py's
# 21 new tests (the helper's verb bounds and reserves held to the fixture, every
# watched verb walked with mpv answering every request just inside its bound,
# where the deadline lands and what each verb leaves, MpvIpc's begin rule, the
# lifted first-load window, the seek's capped wait, the migration mark); 20 of
# them and the fixture-names test red on 7bcbfb4, fourteen single-decision helper
# mutants red (QA-RESULTS "D-PLY-39, -40 and -43: the player's timing
# (2026-11-18)"); the suite counts 2794.
# 2026-11-18, lane-plyb-settle (the settle of the reviews of 9d604cf):
# 2794 -> 2798 -- DeadlineAtEveryRequestTest's 4 (the deadline landed on each
# request a start, a replacing start and a restart ask, and on the
# stand-down's owner claim); 4 of 4 red on 9d604cf and four single-decision
# helper mutants red (QA-RESULTS "D-PLY-39, -40 and -43: the player's timing
# (2026-11-18)", "The settle"); the suite counts 2798.
# 2026-11-22, the 0.20.0 cut (the lead): 2798 -> 2991 -- re-levelled to what
# the suite counts on the tree being cut, as the release step asks; the floor
# had trailed the suite since the rounds after 2026-11-18; the suite counts
# 2991.
# 2026-11-24, lane-settle2-drel15 (D-REL-15's settle, the lead's call (dd)):
# 2991 -> 3030 -- re-levelled to what the suite counts on the tree: 3016 on
# baea04a (the floor had trailed the suite since the cut), D-REL-15's 12
# Closures tests in round one, and round two's two (a class handed to map
# stays refused; an async function is placed at its `async`), each red on
# its one-decision mutant of the guard (QA-RESULTS "D-REL-15 ... Round
# two"); the suite counts 3030. 3030 -> 3033: round three's three guard
# tests (judge() refuses a closure in each code-behind; a static method's
# two refusals; a header's exemption is its line's), each red on its
# mutant (QA-RESULTS "Round three"); the suite counts 3033.
# 2026-11-24, lane-fix-c5d (F-GATE-30): 3033 -> 3055 -- tests/test_helper_stdlib.py's
# 22 tests (CLAUDE.md's constraint 3, the helper's standard-library rule, read
# off every helper file the stub lists at any depth, its one dynamic import
# judged name by name); 3 red on a copy of the tree with a function-level
# third-party import added to a part and the stub resealed, and one-decision
# mutants of the reader red (QA-RESULTS "D-REL-14: call (d), the rechecks of
# the settle (lane-fix-c5d, 2026-11-24)"); the suite counts 3055.
# 2026-11-25, the nightly run (F-GATE-31): 3055 -> 3078 -- tests/test_argv_only.py's
# 23 tests (CLAUDE.md's constraint 2, argv-only launching, read off every
# helper file the stub lists and every shipped QML file, code-behind and
# model part); the row's four mutants refused on copies of the real files and
# 26 one-decision mutants of the readers red (QA-RESULTS "F-GATE-31: the
# argv-only launch guard (the nightly run, 2026-11-25)"); the suite counts 3078.
# 2026-11-25, the nightly run (F-GATE-32): 3078 -> 3098 -- 20 more tests in
# tests/test_helper_stdlib.py (the forms that load code or a library with no
# import statement, the preload's stricter reading, the optional standard
# modules, and the programs the helper starts); each refusal a case red on its form and 35
# one-decision mutants of the reader red (QA-RESULTS
# "F-GATE-32: the rest of constraint 3 (the nightly run, 2026-11-25)"); the
# suite counts 3098.
# 2026-11-25, lane-l3a (D-REL-16): 3098 -> 3129 -- tests/test_build_stamps.py's
# 23 tests (the guard over this tree, every case of its fixture, what each
# table refusal says, and the cut over a scratch copy of the 26 runtime
# files), 4 in tests/test_release.py (check and build call the guard), 3 in
# tests/test_split_model.py (the aggregator's stamp line) and 1 in
# tests/test_model_members.py; 20 one-decision mutants of build_stamps.py and
# 6 of release.py, split-model.mjs and model_files.py red (QA-RESULTS
# "D-REL-16: the build stamps and their guard"); the suite counts 3129.
# 2026-11-25, lane-l3b (D-REL-16, D-A11Y-14): 3129 -> 3130 --
# tests/test_bar_shown_names.py's report test (the SHIPPING bar reports its
# stamp and speaks the notice and the no-service name), red on the parent's
# bar and with the bar's report deleted; its fake computes the notice with
# the real Model.buildVerdict (rule 10: the old fake read as a service from
# before the stamps, 42 bad entries).
# 2026-11-25, lane-l3fix (D-REL-16, the gate recheck of 1c64c77): 3130 ->
# 3135 -- tests/test_build_stamps.py's needless restamp (a cut against an
# older main named and set back, its blob judged with the filters, none on a
# main from before the stamps), the CLI's default ref refs/heads/main, and
# every refusal case naming its message; red first and on four one-decision
# mutants (QA-RESULTS "D-REL-16: the three rechecks of 1c64c77").
# 2026-11-27, lane-dh15m (D-HOST-15): 3135 -> 3143 --
# tests/test_barconfig_window.py, the caged barConfig readout
# (scripts/dev-harness/spikes/barconfig-window/analyze.py) over logs in the
# shapes the runs printed; red first (8 run, 1 failure, 2 errors) and on nine
# one-decision mutants (QA-RESULTS "D-HOST-15: the barConfig window on the
# host's own order").
# 2026-11-27, lane-dh15fix2 (D-HOST-15): 3143 -> 3146 -- the readout's
# load that reads no Array is never `after`, the FIRST load is judged, and
# only the handed object's assignment closes the window; red on 616061f's
# analyzer (1 failure) and on the two mutants the code recheck found
# surviving (1 failure each).
# 2026-11-27, the lead (D-HOST-15): 3146 -> 3147 -- a fresh object whose
# sections already read as Arrays is closed at onShellChanged; red on the
# second code recheck's surviving mutant (a shell closed only when it read
# no section), 1 failure.
# 2026-11-27, the lead (D-PIP-8): 3147 -> 3151 -- run.sh's stand-in
# signature for a nested target; 3 of the 4 red on f5fb966, the desk's
# red on a mutant that takes the stand-in whatever the target.
# 3151 -> 3153 on 2026-11-28 (D-A11Y-15, the daily run): the shipping bar
# widget offscreen with a host that has no service yet -- starting until the
# first miss, and never "service not loaded" on the way to a service found
# at the first ask. Red on 4159ab8's widget and on four mutants of the wiring.
# 3153 -> 3155 on 2026-11-28 (F-HARNESS-76, the daily run): the stub's
# profile token against the shipping read-back, on a loose player (red on
# the old stub) and before the pin block.
# 3155 -> 3169 on 2026-11-28 (D-PLY-80, lane-ply80h): tests/
# test_player_census.py, `player probe`'s census of the lock's pending
# verbs -- the shared pendingCensus vectors through the shipping reading and
# the verb's own parse, a real stop waiting behind a held lock, stand-ins of
# another build's verbs, a zombie, the cap live, the census read before the
# player and the record, nothing of another argv printed, and D-PLY-38's
# refusal. 13 of the 14 red on 9a1da41's helper; the 14th, the probe's
# answer when the census cannot scan, red on the census that lists nothing
# then, one of 15 one-decision mutants that each redden at least one.
# 3169 -> 3170 on 2026-11-29 (D-PLY-80, lane-ply80fix2, the code recheck of
# b193431): another account's verb is not listed (the uid rule through its
# one seam); red on the census without proc_is_ours, which passed all 14.
# 3170 -> 3177 on 2026-11-30 (F-GATE-33, the daily run): tests/
# test_glyph_font.py, seven tests that ask the installed font for every glyph
# the plugin names; red on nine mutants and on a face without the glyphs.
# 3177 -> 3181 on 2026-12-02 (F-GATE-33, the daily run): tests/
# test_plugin_dir_untouched.py, four tests that run the shipped helper's
# verbs from a copy and read the plugin folder after each; red on four
# mutants that write there.
# 3181 -> 3185 on 2026-12-03 (F-HARNESS-143, lane-a11y13): tests/
# test_a11y_probe_target.py, four tests that drive scripts/a11y-probe.sh's
# refusal of the session's own compositor alone, Qt out of reach (a stub
# python3 first on PATH); red 4 of 4 on 6ab3c63's script, 3 and 1 on two
# mutants of the guard.
# 3185 -> 3195 on 2026-12-03 (F-HARNESS-143, lane-a11y13-fix, the code
# review of 56d0f57): the guard asks the one predicate about the absolute
# target from every side and walk.py asks it before every qml; ten more
# tests in tests/test_a11y_probe_target.py (the amended wlroots case, the
# four desk calls the review drove alone, the inherited socket,
# --target-check, walk.py's three), red 11 of 14 on 56d0f57's script and
# walk.py, and red on four one-decision mutants of the guard.
# 3195 -> 3200 on 2026-12-03 (F-HARNESS-143, the lead's settle of the review
# of 8f48bdf): the guard reads its uid with `id -u` rather than bash's $UID,
# which an exported UID sets, and refuses a target where no socket is; five
# more tests (an exported UID against the live desk, through the guard and
# through walk.py; no socket, through both; an `id` that names no uid), red
# 5 of 19 on 8f48bdf's script, 3 on a guard that reads $UID, 2 on one with
# the socket test removed.
# 3200 -> 3201 on 2026-12-03 (F-HARNESS-143, the lead's second settle, the
# review of 66a03fa): the guard also asks under the folder the resolved
# target sits in, which needs no uid; one test more (an `id` that lies),
# red on 66a03fa's script and on the guard without that question. The
# unset-display test is given a socket so it can go red for its own
# decision (mutant mD), where the no-socket refusal had answered for it.
# 3201 -> 3204 on 2026-12-03 (F-HARNESS-143, the lead's third settle, the
# review of 1200764): the guard puts globbing back before its questions and
# refuses a display name with no absolute runtime folder; three tests more
# (an inherited noglob, an inherited failglob, a name with no runtime
# folder), red on 1200764's script and on three one-decision mutants.
# 3204 -> 3207 on 2026-12-03 (F-HARNESS-143, the lead's fourth settle, the
# review of b2e334b): walk.py asks the guard under `bash -p`, and the guard
# refuses an empty WAYLAND_DISPLAY and any set WAYLAND_SOCKET; three tests
# more: two red on b2e334b's script and walk.py, and each red on one of
# three mutants.
# 3207 -> 3208 on 2026-12-03 (F-HARNESS-143, the lead's fifth settle, the
# review of b33005e): walk.py hands the check Qt's environment less
# BASH_SOURCE; one test more, red on b33005e's walk.py.
# 3208 -> 3272 on 2026-12-05 (F-HARNESS-145, lane-fh145): re-levelled to the
# tree. 3234 at 719637c, 26 of them added by the runs since 2026-12-03
# without a re-level; and tests/test_desk_judges.py's 38, every judge of the
# desk driven alone, red on 719637c (32 of 38) and on 15 of 17 one-decision
# mutants (docs/QA-RESULTS.md "F-HARNESS-145").
# 3273 -> 3296 on 2026-12-05 (F-HARNESS-114's open half and F-HARNESS-148,
# lane-h148): tests/test_desk_judges.py's RunTools (7) and
# PlayerWindowCounts (2), and tests/test_cage_stop.py (14): the tools handed
# the judged display, the cage's child named and every stop's signal
# checked, the two listener stops and qa_offer_listed. Red on d2aa137 (22
# of 23; the named-child control holds) and on 19 of 19 one-decision
# mutants (docs/QA-RESULTS.md "F-HARNESS-114 and F-HARNESS-148").
# 3296 -> 3301 the same day (the lead's settle of both rechecks of 5c8c2b5):
# test_desk_judges' LockGuard and RunTools gain one each, the lock's host
# query handed the judged instance (Y10), and tests/test_cage_stop.py's
# CageDown three (Y11), red on 5c8c2b5 and on the mutants the recheck found
# surviving (docs/QA-RESULTS.md "The rechecks of 5c8c2b5, settled").
# 3301 -> 3313 on 2026-12-05 (F-HARNESS-149 and F-HARNESS-150, lane-h150):
# tests/test_named_stops.py's 12, the two spikes' cage stop, start, refusal
# of a set WAYLAND_SOCKET and other needles, PLY-H12's counter and
# qa-sources' harness stop, taken out of their scripts and driven alone. Red
# on efb126f5 (10 of 12; the two named controls hold, as the old stops
# TERMed them too) and on 17 of 17 one-decision mutants (docs/QA-RESULTS.md
# "F-HARNESS-149 and F-HARNESS-150").
# [2026-12-05, the lead's settle (Z16): the 17 are the 12's and
# test_cage_stop.py's amended rewind case's together; mRWFIX reddens only
# the latter. The settle (Z10) takes that case's server arguments from
# rewind-scenario.sh's own start line: a test amended, not added, so the
# floor stays.]
# 3313 -> 3330 on 2026-12-05 (F-HARNESS-61, lane-fh61): tests/test_wait_settled.py's
# 17, pointerState's state-mode, state-private and cache-queue fields driven
# in node (6) and key-scenario's wait_settled taken out of the script and
# driven with stub ipc, helper_jobs and sleep (11). Red on 7d833a2f (15 of
# 17; two controls hold) and on every one-decision mutant
# (docs/QA-RESULTS.md "F-HARNESS-61: wait_settled reads the service's own
# accounting").
# 3330 -> 3332 the same day (the lead's settle of lane-fh61, W10 and W13):
# a held read inside a clear run starts the window again, and the asks
# line waits for a reply that says ok -- the two the recheck's mutants
# O7 and O3 survived; each red on its mutant and on 7d833a2f.
# 3332 -> 3351 on 2026-12-06 (D-DOC-33, lane-dd33): tests/test_host_citations.py's
# 19, every living citation of a host line joined to
# tests/fixtures/host-citations.json both ways and each `expect` pin held
# to the installed Omarchy's cited lines. Red on 55d03a6a's documents (4 of
# 19), on the 4.0.6-1 package's tree (1), on a copy of the installed tree
# with one cited line changed (1, that pin alone) and on 13 of 13
# one-decision mutants (docs/QA-RESULTS.md "D-DOC-33: every living host
# citation is pinned or dated").
# 3351 -> 3371 the same day (D-DOC-33 round 2, lane-dd33b): the net (a
# number shaped like a line near a host file's name, refused unless the
# manifest's prose map says what it is), the shift check, the unused
# reading, and one case for each refusal the code recheck's mutants left
# green. Red on 042f08af's documents (93 near-misses, 8 continuations) and
# manifest (58 pins a moved file leaves green), and on 30 of 32 one-decision
# mutants (two layers each green alone because its twin reads the same
# line; both broken, red) (docs/QA-RESULTS.md "Round 2 (lane-dd33b,
# 2026-12-06)").
# 3371 -> 3373 on 2026-12-07 (D-DOC-33, the lead's settle of round 2,
# DS10): a case for the fence join in paragraph_spans and one for a prose
# entry's context, each red on its own one-decision mutant.
# 3373 -> 3375 the same day (D-DOC-45, the daily run): the files a release
# ships are scanned as living documents; a shipped file is read and an
# unshipped one is not, and a tree with no literal ALLOWLIST ships nothing,
# each red on its own one-decision mutant.
# 3375 -> 3393 on 2026-12-10 (D-HOST-20, lane-dh20, commit 1): the tree ran
# 3388 on 04647710, and tests/test_host_fullscreen_quiet.py adds five -- the
# host's fullscreen quiet run in Qt's engine over the installed Delivery.js,
# its arrival call and fullscreenOn pinned in the host's Service.qml, and the
# installed quickshell pinned -- red on the 4.5.0-3 package's tree, three of
# five; on each mutated 4.6.0-1 copy, one; and on another quickshell, one.
# 3393 -> 3395 (D-HOST-20, commit 2): the qt revision guard reads an
# umbrella module's empty type file (Quickshell.Hyprland's) as no types and
# keeps every other empty one red -- red on 04647710's guard and on four
# one-decision mutants of it; and the load-patch probe's import reader reads
# an aliased module import, so it stubs Quickshell.Hyprland -- red on
# 04647710's reader, with the two shipped-QML probes beside it.
# 3395 -> 3401 on 2026-12-11 (D-SINK-121, dsink121): the tree discovers
# 3397 on a00f2c58, and four tests join it -- prefer_libcurl removed before
# the load, the probe migrating an adopted player whose map holds it, the
# key refused as a token and counted by the read-back, and libcurl on no
# protocol list the helper gives the player -- the first three red on
# a00f2c58's helper, the fourth on a mutant that adds libcurl to the rtsp
# list (docs/QA-RESULTS.md, "D-SINK-121").
# 3401 -> 3405 on 2026-12-11 (D-SINK-121 and D-SINK-122, round 2): the
# read-back judging each key by its ASCII-folded form (the reading table),
# the fold over every code point, a key in another case removed under its
# own spelling before the load, and the probe migrating an adopted player
# whose map holds case shadows -- all four red on 271bfd26's helper
# (docs/QA-RESULTS.md, "D-SINK-121 and D-SINK-122").
# 3405 -> 3422 on 2026-12-11 (F-GATE-37, fgate37): fifteen in
# test_mpv_options -- the guard red on a new key in each kind of section, a
# key or a section the listing drops, a refused key no word catches, a class
# the helper does not carry out, a section the helper's lists reach and the
# fixture lacks, a type, header or unprinted key that moved, and a helper
# that does not load; no ffmpeg a note; five reader tests on the saved n9.1
# listings; two that hold the helper's filter to the sections -- and one each
# in test_mpv and test_player, method and mov's reference keys removed before
# the load and on adoption. The thirteen guard tests red on f497078d's guard
# and each on one of 28 one-decision mutants of the new one; the other four
# red on f497078d's helper (docs/QA-RESULTS.md, "F-GATE-37").
# 3422 -> 3433 on 2026-12-11 (F-GATE-37 round 2, the lead's calls G1-G9):
# eleven in test_mpv_options -- the guard red on an entry with no evidence
# or why, a classless section with no why or with keys, an empty listing, an
# allowed key a generic or protocol listing drops, a format the helper's own
# list adds, and (G8) a constant added or dropped, a held range or default
# changed or no longer printed, and a hold nothing can check; a reader test
# for constants, ranges and defaults; and the held numbers and the sixteen
# unprinted entries. Each red on round 1's guard or fixture or on one of 23
# one-decision mutants (docs/QA-RESULTS.md, "F-GATE-37", "Round 2").
# 3433 -> 3435 on 2026-12-11 (F-GATE-37 round 3): two gate tests in
# test_mpv_options for red paths of G8 that round 2's recheck found live and
# untested -- every constant of one key gone from a saved listing, or printed
# in a shape neither reader takes for a constant (red on the recheck's
# mutant M29, which judged a dropped constant only while its key still
# printed one), and a constant under a tls key that ffmpegTls.held does not
# name (red on its M14 and M30, which judged held keys alone)
# (docs/QA-RESULTS.md, "F-GATE-37", "Round 3").
# 3435 -> 3449 on 2026-12-12 (D-HOST-23, the lead's settle, J11): the build
# lane's 14 -- five in test_mpv, two in test_mpv_options, one in test_player
# and six in test_stream_host_names, for the two lists of an rtp load, the
# rtp_flags refusal and removal, the guard's rtp section and the demuxer's
# cut reading -- which the lane, running no whole suite (J8), left
# uncounted. Each red on a mutant of its decision, the lane's and the tests
# recheck's (docs/QA-RESULTS.md, "D-HOST-23: rtp channels on mpv 0.42",
# "The two rechecks and the lead's settle").
# 3449 -> 3453 on 2026-12-12 (D-SINK-129, the daily run): LiteralDotTest's
# four in test_host_grammar, an IPv4 literal followed by a dot refused by
# the host-name predicate, said by the validator and by the connection
# layer; red on dev's code, where nine of that file's tests were
# (docs/QA-RESULTS.md, "D-SINK-129: an address followed by a dot").
# 3453 -> 3468 on 2026-12-12 (D-HOST-24 and D-PLY-110, the build lane, the
# lead's calls J17 to J21): fifteen -- nine in test_mpv, four in
# test_player and two in test_relay_player, for the probe's reading of a
# playing rtp or rtsp file's own lists, the load's exact read-back beside
# it, and the scheme handed to the player in lower case. Eleven are red
# on d4e3d840's helper; the four that pass there hold what must not
# change, each red on a mutant of its decision (docs/QA-RESULTS.md,
# "D-HOST-24: the probe during an rtp channel").
# 3468 -> 3469 on 2026-12-12 (the lead's settle of that build's recheck,
# J22): one in test_relay_player, an empty query or fragment handed over
# as written, typed and cached; red, with four new vectors of test_mpv's
# lower-case test, on a lowering that rebuilds the address through the URL
# library, which had passed every test. The settle's other vectors (J23,
# a scheme with no `://` after it) ride existing tests.
# 3469 -> 3500 on 2026-12-12 (D-SINK-126, the build lane, the lead's calls
# J29 to J31): thirty-one, all of tests/test_stream_transport.py. A
# loopback playlist's port is held with its transport: the table of every
# scheme's transport and its keys held to STREAM_SCHEMES; the host rule by
# call over every scheme, source and spelling of this machine; the parse
# and the shipping `playlist` verb; play time from a cache and through the
# lookup with a stated resolver; one answer's judgment, and the relay's as
# it hands it. Eighteen are red on 0364730a's helper; the thirteen that
# pass there are the controls (a typed address, a playlist file, a LAN
# playlist, the relay's own port over TCP, the LAN), each red on a mutant
# of its decision. Thirteen rows of the shared fixture's `streamHosts` and
# the reworded sentence ride two existing tests of test_destinations and
# one of its ConnectPolicyTest, red there too (docs/QA-RESULTS.md,
# "D-SINK-126: a loopback playlist's port is held with its transport").
# 3500 -> 3501 on 2026-12-12 (D-SINK-126, the settle of the round's
# recheck, the lead's call J34): one, in tests/test_stream_transport.py's
# PlayTimeTest. Play time reads a cached channel's scheme lowered before it
# asks the port rule, so a loopback relay's `HTTP://` or `RTSP://` channel
# on its own port still plays from a cache and `SRT://` there is refused.
# Red on the recheck's surviving mutant rebuilt (every scheme but udp, rtp
# and srt read as written), on two more, and on 0.22.0's helper; three more
# rows of the shared fixture's `streamHosts` ride the two existing readers
# of test_destinations, red on the first two mutants too (the same section,
# "The settle of the recheck (J34 to J39)").
# 3501 -> 3507 on 2026-12-12 (D-SRC-78, lane A1 of the keep18100 round):
# the shared fixture state-repair.json through normalize_state and
# state_as_written (H1, 3) and every helper writer as a child process (H2,
# 3). Red on c6d7d5ba's helper and on the mutations each names (the same
# section of docs/QA-RESULTS.md).
# 3507 -> 3514 on 2026-12-12 (D-SRC-78, D-SRC-81, lane A2 of the keep18100
# round): the helper's replies, edit and removal of a record kept for repair
# as a child process and the fixture's removal rows (H3, 5), the cap and the
# key draw (H5, 2). Red on 8e05fb55's helper and on the mutations each names
# (the same section of docs/QA-RESULTS.md).
# 3514 -> 3521 on 2026-12-13 (the keep18100 settle): lane S1's 6 -- a
# `bad_url` reply names no host (D-SINK-132, 2) and a record kept for
# repair draws the key-only lines (D-STATE-15, 4) -- and lane S2's 1, the
# shared fixture's update rows through the helper's `state source update`
# (F-GATE-39). Red on the old helper or on the mutation each names (the
# same two sections of docs/QA-RESULTS.md).
# 3521 -> 3522 on 2026-12-13 (lane S3 of the keep18100 settle): a record
# kept for repair stored after the fiftieth usable record draws its
# key-only drop line (D-STATE-15). Red on a5f8f696's helper, 1 failure (the
# lane S3 section of docs/QA-RESULTS.md).
# 3522 -> 3543 on 2026-12-15 (D-SINK-127, the build lane, the lead's calls
# J102 to J117): the whole suite counted on the tree, 3543 run (one
# skipped). That is 3f97a97a's 3527 -- five tests dev gained after the
# floor was last set, counted with the loader on a `git archive` of it --
# and this round's sixteen: tests/test_stream_buffers.py's fifteen and
# test_parse_margin's rule-order test. Thirteen of the sixteen are red on
# 3f97a97a's helper; the other three are controls, each red on a mutant of
# its decision (the D-SINK-127 section of docs/QA-RESULTS.md).
# 3543 -> 3544 the same day (D-SINK-127, the fix lane after the round's
# three checks): tests/test_stream_buffers.py's play-time order test, the
# buffer asked after the host and label rules from a cache, red on
# 3f97a97a's helper and on the check moved before either rule; counted
# with the loader on the tree.
# 3544 -> 3613 on 2026-12-20 (the look-alike round, D-SINK-140 and
# D-SINK-142), re-levelled to the count on the tree: the rounds since
# D-SINK-127, never re-levelled, and this round's tests (the guard's seven,
# DelimiterAlikeTablesTest, DelimiterAlikeLabelTest, the alike sentence),
# red on cbe1afa1's helper as the round's section of docs/QA-RESULTS.md
# counts; counted with the loader on the tree.
# 3613 -> 3628 on 2026-12-20 (the settle of the look-alike round's review,
# J262 and J263), re-levelled to the count on the tree: the guard's thirteen
# new tests (a stand-in gdb for its live check, copied fixtures for its
# fixture checks; 1 of the 20 red on bd6d8aee's guard, every new one red
# under some mutant) and ChangelogHeadingTest's two (an Unreleased section
# refused at the cut, red on bd6d8aee's release.py; deeper headings and
# prose passing) (docs/QA-RESULTS.md, "The review of the look-alike round,
# settled (2026-12-20)").
# 3628 -> 3645 on 2026-12-22 (the free-text round, D-SINK-137, D-SINK-139,
# D-SINK-143, D-SINK-147), re-levelled to the count on the tree: 5822e0bf
# runs 3631 (the nightly's D-SRC-99 tests, never re-levelled), and this round
# adds fourteen -- tests/test_free_text_fold.py's twelve (10 red on
# 5822e0bf's helper), the EPG path's T9 in test_epg_fold (red there) and one
# in test_shown_text; counted with the loader on both trees
# (docs/QA-RESULTS.md, "The free-text round: encoded and look-alike
# delimiters (2026-12-22)").
# 3645 -> 3646 on 2026-12-22 (the settle of the free-text round's review,
# J294 to J315), re-levelled to the count on the tree: J294's test in
# tests/test_free_text_fold.py, a decimal and a hex entity of `@` behind
# 5,000 zeros through every reader (red on 879160a5's helper, which raised
# ValueError past CPython's 4,300-digit limit) (docs/QA-RESULTS.md, "The
# review of the free-text round, settled (2026-12-22)").
# 3646 -> 3647 on 2026-12-22 (the D-SINK-151 round, the lead's calls J323
# to J339), re-levelled to the count on the tree: tests/test_free_text_fold.py's
# SupersetTest.test_the_tvg_id_rule_over_the_superset, the tvg-id rule as
# written and widened over the free-text superset (red on 180e6f71's
# helper, 905 refused for 14,681); the spec's other new test folded into
# IdTest (J329) (docs/QA-RESULTS.md, "D-SINK-151: a `t:` id read as the
# free-text fold writes it (2026-12-22)").
# 2026-12-22, the settle of the D-SINK-151 round's review (J340 to J358):
# the floor stays 3647, the count on the tree. J355's `whySince` check is
# an assertion inside IdTest, not a new test (red on 3170121f's fixture,
# which has no `whySince`) (docs/QA-RESULTS.md, "The review of the
# D-SINK-151 round, settled (2026-12-22)").
# 3647 -> 3669 on 2026-12-23 (the D-SINK-149 round, the lead's calls J360
# to J382), re-levelled to the count on the tree: J374's held-entity sweep
# and J375's two slice tests (tests/test_epg_fold.py), the row D-SINK-150
# holds apart there and the fast exit's premise; the rows held apart in
# test_group_split and test_attr_grammar; CuttersTest's six
# (test_free_text_fold), the space-run fold beside them, FoldCutTest's two
# (test_cut_urls), the tvg-id the fold reads whole (test_channel_ids), the
# cutters' twin parity (test_url_marks); and D-PERF-15's W1 to W4, skipped
# in test_playlist. Red on a3f79424, each, but the four skipped and five
# green there by design: the two that state a premise (the fast exit's, the
# space-run fold's) and the three that hold rows apart, which pin what the
# round leaves as it is. 3669 tests, OK (skipped=5). [The settle of the
# round's review, J410: six are green there by design, the sixth
# CuttersTest.test_the_rows_are_whole, which reads the fixture alone.]
# 3669 -> 3672 on 2026-12-23 (the settle of the D-SINK-149 round's review,
# the lead's calls J383 to J399 and J401 to J412), re-levelled to the
# count on the tree: J396's split-point axis of the held-entity sweep
# (test_epg_fold, red on 86f1fec7's helper, 2,496 of 113,040 texts),
# J401's folded group text cut (test_group_split, red on the M1-cut
# mutant, which cuts none of its 3,705 texts shorter) and J402's guide
# rules number (test_epg_fold's GuideRulesTest, red with GUIDE_RULES 2)
# (docs/QA-RESULTS.md, "The review of the D-SINK-149 round, settled
# (2026-12-23)"). 3672 tests by the loader's count; the gate's run is in
# the lane's return.
# 3672 -> 3681 on 2026-12-24 (the D-SINK-156 round, the lead's calls J418
# to J438), re-levelled to the count on the tree: test_free_text_fold's
# LabelRowsTest (one), test_shown_text's DeletingSinkTest (six: the entity
# corpus with J436's output pin, the census, the stand-in corpus, join6
# and standin6, the 3,304 ordinary texts, the host sweep and the trailing
# corpus) and test_state's LabelCleaningTest (two), red on 4b0110d1 (the
# host and trailing test on the union alone) but LabelRowsTest and the
# ordinary texts, green there by design
# (docs/QA-RESULTS.md, "The D-SINK-156 round: the deleting sinks read
# what the guide reads (2026-12-24)"). 3681 tests, OK (skipped=5).
# 3681 -> 3689 on 2026-12-24 at the merge of dev 3e41259f into the
# D-SINK-156 round: the daily run's tests/test_package_citations.py (eight
# tests, D-DOC-41, the lead's call J500), which raised the floor 3672 ->
# 3680 on dev without a line of its own. The merged tree's count is in the
# gate's run.
# 3689 stays on 2026-12-24 at the round's settle (the lead's calls J451 to
# J472): the settle changed tests and added no test method (the loader
# counts 3,689) (docs/QA-RESULTS.md, "The review and its settle
# (2026-12-24)"). The settled tree's count is in the gate's run.
# 3690 on 2026-12-24 (the lead's call J478, F-EPG-24): the census grader
# reads a figure as a whole number, one new test method.
# 3690 -> 3700 on 2026-12-24 (D-LOGO-28, the lead's call J701),
# re-levelled to the count on the tree: test_logos's LogoSurveyTopTest
# (nine) and test_reply_bounds's LogoSurveyReplyBoundTest (one), for the
# survey's `--top N`; on df8864be the six of the nine that pass the flag
# and the bound's one are errors, and six one-decision mutants of the cut
# are red (docs/QA-RESULTS.md, "D-LOGO-28: the consent count off the main
# thread (2026-12-24)"). 3700 tests by the loader's count; the gate's run
# is in the lane's return.
# 3690 -> 3712 on 2026-12-24 (the attribute-cutter round, D-SINK-154 and
# D-SINK-157, the lead's calls J600 to J627), re-levelled to the count on
# the tree: test_attr_grammar 33 -> 44 (the rule on the two rows' shapes
# and its prechecks forced open, two; InnerQuoteCredentialTest, five;
# LaterReadingTest, two; UncutValueTest, two, J623), red on the shipping
# helper (10 of the judged 42 fail there) and, for UncutValueTest, red
# both on the judged sentence's pins and on a gate dropped;
# test_split_helper 48 -> 59 (F-GATE-50's OneNamespaceTest, ten, and one
# of ThisTreeTest, red on the script as it was: 9 failures and 1 error)
# (docs/QA-RESULTS.md, "D-SINK-154 and D-SINK-157: a quoted value's inner
# quote and a bare value's later readings (2026-12-24)"). The loader
# counts 3,712; the gate's count is in its run.
# 3712 -> 3718 on 2026-12-24 (the settle of the attribute-cutter round's
# review, the lead's calls J650 to J661), re-levelled to the count on the
# tree: test_attr_grammar 44 -> 46 (FetchedPieceTest, two, D-SINK-175: red
# on the shipping helper at the shape every gate admits, and its pins red
# under a gate dropped); test_split_helper 59 -> 63 (an import is a
# binding, two; every top-level compound statement; a `type` alias is not
# judged; J655), red on the branch's own script (2 failures and 1 error of
# 18) (docs/QA-RESULTS.md, "The review of the attribute-cutter round,
# settled (2026-12-24)"). The loader counts 3,718; the gate's count is in
# its run.
# 3700 and 3718 -> 3728 on 2026-12-25, at the merge of the two rounds
# (D-LOGO-28 first, then the attribute-cutter round): ten and twenty-eight
# over dev's 3,690, no test of one touching the other's. The loader counts
# 3,728 on the merged tree; the gate's count is in its run.
# 3728 -> 3730 on 2026-12-25 (the settle of the pre-cut review, the lead's
# call J840): test_host_grammar 2 more, idna_bidi exactly where the codec's
# own error is its bidi requirement, and each reason's own sentence; both
# red on the helper mutated to send every refusal to either reason (5
# failures of 22 each) (docs/QA-RESULTS.md, "The pre-cut review of the
# unreleased range (2026-12-25)"). The loader counts 3,730; the gate's
# count is in its run.
# 3730 -> 3731 on 2026-12-26 (D-SRC-104, the nightly; the lead's call J940):
# test_host_grammar 1 more, the xn-- remedy told exactly where the typed
# xn-- form validates; red on the helper mutated to tell it always, never
# or one character late (docs/QA-RESULTS.md, "D-SRC-104 (2026-12-26)").
# 3731 -> 3732 on 2026-12-26 (D-LOGO-32, the nightly; the lead's call J941):
# test_logos 1 more, the fetch's summary honours `--top 0` on both its
# paths; red on the helper mutated to cut only for the survey.
# 3732 -> 3735 on 2026-12-26 (D-LOGO-35, the nightly; the lead's call J942):
# test_logos 3 more, the survey's host key held to Python's ipaddress, to
# thirteen names and to the model's; red on three helper mutants and two
# of the model (docs/QA-RESULTS.md, "D-LOGO-35 (2026-12-26)").
# 3728 -> 3737 on 2026-12-25 (the line budget, D-PERF-20, the lead's calls
# J800 to J807), re-levelled to the count on the tree: test_attr_grammar
# 46 -> 54 (LineBudgetTest, eight: the fold's work counted on six long
# lines, a line under the budget, a base64 logo, a credential past the
# budget, a logo or hint grown past it, the fixture's built rows, the
# budget's size and that neither function folds but through it);
# test_m3u_bounds +1 (one long line under a 128 MiB limit, by
# subprocess). Red on 3de17811 (6 of the 9 fail there: 11 failures and 1
# error) and ten one-decision mutants red (docs/QA-RESULTS.md, "The line
# budget (D-PERF-20, 2026-12-25)"). The loader counts 3,737; the gate's
# count is in its run.
# 3737 -> 3740 on 2026-12-25 (the line budget's settle, the lead's calls
# J818 to J827): past the budget the channel is refused and counted, never
# rewritten, and test_attr_grammar 54 -> 57 (LineBudgetTest, eleven: the
# budget's size, the fold handed at most the budget, a line under it, a
# base64 logo, a line over it refused and counted, the sentences, a
# header line, the exact edge, the fold-side readers' count at four
# sizes, the fixture's rows, and the fold asked only through the budget).
# Red on 6674b5cb (19 failures and 4
# errors) and eight one-decision mutants red. The loader counts 3,740;
# the gate's count is in its run.
# D-PERF-20's second rule (2026-12-26, the cutleft branch; the lead's calls
# J928 to J930): one budget of 2,097,152 over a flat edit map.
# test_attr_grammar 57 -> 58 (a quoted value that closes at its own quote
# spends nothing), test_free_text_fold 22 -> 26 (FoldEditsTest: the edit
# map held index by index) and test_m3u_bounds 29 -> 30 (a line the budget
# pays loads at a 224 MiB limit). 21 one-decision mutants, 20 red; the
# survivor is stated beside the memory row. The loader counts 3,746 on
# the branch, which is cut from dev 3de17811: the lead re-levels at the
# merge.
# Re-levelled at the merge onto dev 21519d0b (2026-12-26, the lead): dev's
# 3,735 and the line budget's 18 (3,728 -> 3,746 on its branch). The
# loader counts 3,753 on the merged tree; the gate's count is in its run.
# The settle of the second rule's review (2026-12-26, the rel0230 branch;
# the lead's calls J937 and J938): the fold's memo is let go before the
# next fold is built and when a line's parse ends. test_free_text_fold
# 26 -> 28 (FoldMemoTest), test_attr_grammar 58 -> 60 (a line's fold is
# dead when its parse ends; the run memo answers only inside its run)
# and test_m3u_bounds 30 -> 31 (two lines at the budget's edge hold one
# fold). Eight one-decision mutants, each red. The loader counts 3,758
# on the branch's tip; the gate's count is in its run.
# The settle of the wide review of the 0.23.0 release tree (2026-12-26,
# the rel0230 branch; the lead's calls J945, J947, J948 and J950):
# test_destinations 63 -> 69 (HintedLocalFileTest: a local file named by
# an address the playlist chose is refused, D-SINK-183), test_relay_player
# 60 -> 63 (the player and its relay start without the TLS key log names,
# D-SINK-185), test_local_refusals 13 -> 15 (the player's lock is not
# opened through a link, D-PLY-112) and test_attr_grammar 60 -> 64
# (GluedEscapedValueTest: a quoted escaped address glued to the next
# attribute, D-SINK-186; green by design, red on three mutants). The
# loader counts 3,773 on the branch's tip; the gate's count is in its
# run. No node check was added: NODE_CHECKS_MIN stays 4774.
# 3773 -> 3775 on 2026-12-28 (D-HOST-18, the nightly): the shipping bar
# widget over the installed host's own facade type, made with and without a
# service lookup (tests/test_bar_shown_names.py).
# 3775 -> 3776 the same day: the README's quote of that bar's tooltip is
# joined to Model.barTooltip (tests/test_check_readme_notices.py).
PY_TESTS_MIN=${PY_TESTS_MIN:-3776}
QMLLINT_FILES_MIN=${QMLLINT_FILES_MIN:-5}
A11Y_TESTS_MIN=${A11Y_TESTS_MIN:-35}
# The M2-03 entry preflight: 20 seams plus its own "ran every check" line.
CHNO_ENTRY_MIN=${CHNO_ENTRY_MIN:-21}
# The M2-03 channel-number preflight (scripts/dev-harness/chno-scenario.sh
# check-tree, F-HARNESS-122): 15 seams over the service, the model, the bar,
# the manifest and the harness, plus its own "ran every check" line. It was
# never in this gate, though its comment said so, and its nowPlaying seam
# read stale for 24 days (432b710 moved the reply into Model.ipcNowPlaying on
# 2026-10-29) with nothing to say so; 9ed04be's scenario on 9ed04be reads 14
# passed, 1 failed, which is red here. In the gate since 2026-11-22, the
# lead's call under the owner's standing authority of 2026-11-09.
CHNO_PREFLIGHT_MIN=${CHNO_PREFLIGHT_MIN:-16}
# The M2-05 picture-in-picture preflight: 34 seams (integration added the
# four the scenario's header reserved for a merged lane V1, and four more for
# PIP15's single dispatch spelling and the snapshot key's one name), the
# stub's executable probe, and its own "ran every check" line.
PIP_PREFLIGHT_MIN=${PIP_PREFLIGHT_MIN:-41}
# The marketplace scan surface: 30 tracked files at the time this landed. A
# floor for the same reason as every other number here -- a scan that reads
# nothing exits 0 having proved nothing at all.
MARKETPLACE_FILES_MIN=${MARKETPLACE_FILES_MIN:-35}
# The text format guard: 49 Text blocks across the three shipped .qml files
# when this landed (D-TEXT-1). A floor for the same reason again -- the guard
# derives its file list from the release allowlist, and a list that resolves
# to nothing would scan nothing and exit 0 if the guard did not refuse that
# itself; this is the second line of defence, in the gate's own vocabulary.
# 61 -> 58 on 2026-10-13, D-SINK-19 round 11 (R21): the guide's three Text
# blocks that advertised `omarchy bar set ... playlistUrl|epgUrl` (the
# unconfigured surface's command box and its EPG line, and the first-run
# form's terminal caption) are gone with the route; every remaining one still
# declares its format.
TEXT_BLOCKS_MIN=${TEXT_BLOCKS_MIN:-58}
# The theme name guard (D-HOST-9, 2026-11-01, lane-fix160): 279 unqualified
# host-kit uses (Style, Util, Border and the qs.Ui types) judged across the
# three shipped .qml files when it landed. A floor for the text format
# guard's reason: a scanner that stopped seeing names would judge nothing.
THEME_NAME_USES_MIN=${THEME_NAME_USES_MIN:-279}
# The colour literal guard (F-GATE-17, 2026-11-16): the 7 "transparent" fills
# in Guide.qml when it landed, the only colour literals the shipped QML
# holds. A floor for the same reason: a scanner that read no literal at all
# would call any file clean.
COLOUR_LITERALS_MIN=${COLOUR_LITERALS_MIN:-7}
# The metric literal guard (F-GATE-24, 2026-11-19): 197 metric bindings in
# the three shipped files when it landed (Guide.qml 192, BarWidget.qml 4,
# Service.qml 1). A floor a little under that, so a refactor that folds a
# few bindings away is not a red gate and a scanner that reads none is.
METRIC_BINDINGS_MIN=${METRIC_BINDINGS_MIN:-180}
# The helper regex guard: 34 regex calls across the eleven helper parts when
# it landed (2026-10-21, lane-bounds-h, R30g). A floor for the text format
# guard's reason -- a scan that finds nothing has reviewed nothing. 36 once
# lane-bounds-g's two file-name patterns (_TEMP_SUFFIX, _LOGO_NAME) were
# merged beside it (2026-10-21, lane-bounds-h2).
HELPER_REGEX_SITES_MIN=${HELPER_REGEX_SITES_MIN:-36}
# The player stub's self-test (M5-01): 14 cases when wired in, 16 with F-RWD-15, 17 with the ordering cases, 19 with the F-MPV-1 broadcast pair.
# 19 -> 26 on 2026-10-07: the stub learned tls-verify and stream-lavf-o for
# D-SINK-16. The lane that grew it reported there was no floor on this step;
# there is, it sits here, and leaving it at 19 would have let seven cases be
# deleted without the gate noticing. Found by the review of that lane.
# 28 -> 38 on 2026-10-29: the stub learned the pin read-back (D-SINK-43,
# D-SINK-44) -- the replay of four measured mpv 0.41.0 transcripts and nine
# cases naming its rules -- and the floor moves with it for the same reason.
# 38 -> 43 on 2026-10-29 (lane-p1c): the stub answers what this
# tree's read-back asks -- set-from-commandline for every option the pin block
# holds, the demuxer's two lists from its argv -- held by two more measured
# transcripts in the replay and five cases naming the rules.
# 43 -> 47 on 2026-11-15 (dsink102): the stub learned http-proxy, the
# relay pin, from the argv and per file -- two transcripts measured on mpv
# 0.41.0 (relay-pin, relay-none; re-measured on 2026-11-15, 12 steps, 0
# differ) and the per-file read-back case.
# 47 -> 48 on 2026-11-28 (F-HARNESS-76, the daily run): the stub applies a
# --profile token at its place on the argv -- four transcripts measured on
# mpv 0.41.0 (argv-profile-a to -d) and the rules one at a time.
STUB_TESTS_MIN=${STUB_TESTS_MIN:-48}
# The D-LOGO-11 logo preflight (scripts/dev-harness/logo-scenario.sh
# check-tree): 32 checks over the shipping helper as a subprocess and the
# shell's Image as a probe under an address-space rlimit, plus its own "ran
# every check" line. 28 -> 32 on 2026-10-11: three reviewer-crafted bombs
# (an EXIF thumbnail before the real frame header, a 64x65535 column, a
# two-frame GIF) and the EXIF control. The red run against the shipped
# 0.13.3 (159da94) answers 9 passed, 24 failed; recipe in the scenario's
# footer, and scripts/qa-lib-test.sh asserts this number is the scenario's
# EXPECTED_CHECKS plus one. 32 -> 34 on 2026-10-29 (lane-p1c): a PNG carrying
# iCCP, zTXt and iTXt, fetched and planted, whose cache file must be the
# canonical form -- D-LOGO-13, which no check here observed until then.
LOGO_PREFLIGHT_MIN=${LOGO_PREFLIGHT_MIN:-35}
# The D-CLIP-1 clipboard preflight (scripts/dev-harness/clip-scenario.sh
# check-tree): 6 checks over the lead's three probes inside a nested headless
# cage -- the editable TextField reads a 25 MB foreign offer in full, the
# read-only one and the no-field window read nothing, a consumer on that
# display gets every byte, and everything started is gone by its pid -- plus
# its own "ran every check" line. The shell arm (the real Guide.qml over
# 100 MB: red on --baseline d55149b at +286 MB with a 723 ms stall, and red
# on --baseline 96f5261 at +310 MB over one Ctrl+V, the shell collecting
# wl-paste's whole output before the cut) is the live mode's, for a human.
# scripts/qa-lib-test.sh asserts this number is the scenario's check-tree
# EXPECTED_CHECKS plus one.
CLIP_PREFLIGHT_MIN=${CLIP_PREFLIGHT_MIN:-8}
# The D-SINK-19 key preflight (scripts/dev-harness/key-scenario.sh
# check-tree): 10 checks over the harness's own instrument -- entryKey in
# harness-lib.js, driven from node with the tree's Model.js (lead ruling R6:
# `sourceKey` first, the URL hash second, named candidates only; the first
# repair would have reported a user's `mpvArgs` of "deadbeef" as the active
# source) and three seams that keep shell.qml, hostEntry and run.sh reading
# through it -- plus its own "ran every check" line. The shell arm (the real
# Service.qml under cage over ten seeded starts: the start-up adoption
# watched across the dirs becoming ready with the reload the helper's chmod
# fires (D-SRC-15, R9 read off the service's own counter), a fresh install
# with no state.json, the two-source migration, the idempotent second
# start, a URL and an EPG set while the shell was down, the remove of the
# active source, and a SIGKILL between the two writes of a pointer change)
# is the live mode's, for a human; its STATUS paragraph records the drop it
# found on lane-key-r1 and the counts on the tree that closes it.
# scripts/qa-lib-test.sh asserts this number is the scenario's check-tree
# EXPECTED_CHECKS plus one.
# 11 -> 12 on 2026-10-20, R29e (lane-sweep-a3): S4, init_pids answers this
# run's start-up init only (its own --state-dir), seen red on the unscoped
# scanner that read another harness's helper as `left:` in B14.
KEY_PREFLIGHT_MIN=${KEY_PREFLIGHT_MIN:-12}
# R27f (2026-10-20, D-PERF-1): the async open instrument's preflight, plus
# the scenario's own "ran every check" line. The live arm (the guide's open at
# 10,000 channels under cage, cold and warm, list and wall) is a human's.
# 9 -> 16 on 2026-10-20, R28d (lane-sweep-a2): the instrument counts what is
# DRAWN -- HarnessLib.openDrawnSet driven over ten frames (D1..D10),
# openDrawnSettle over four (E1..E4) and the seam (S1); R27f's openSettle and
# its seven traces are gone with it.
# 16 -> 19 on 2026-10-20, R29e (lane-sweep-a3): D11..D13, a delegate at
# effective opacity 0 is not drawn (a screen of them, one of them) and one
# at 0.3 is (the claim narrowed to "painted at all"); seen red on the
# harness-lib that read visible alone.
OPEN_PREFLIGHT_MIN=${OPEN_PREFLIGHT_MIN:-19}
# D-SINK-102 (2026-11-15, dsink102): the relay scenario
# (scripts/dev-harness/relay-scenario.sh check-tree, tests/relay_rig.py):
# 103 checks over the shipping helper's `playlist`, `player start` and
# `play`, a real headless mpv and its relay, inside `unshare -rn`, against
# logging servers on 11.0.0.1 (the internet), 10.0.0.1 (the LAN) and
# 127.0.0.1 (this machine) -- R1..R20, the teardown -- plus the scenario's
# own crash-journal line. `--baseline 9e006be` (0.19.1) answers 55 passed,
# 47 failed (docs/QA-RESULTS.md "D-SINK-102").
# 104 -> 108 on 2026-11-16 (lane-launch-load, the conformance review):
# R15's four, an rtmps channel to 11.0.0.1 whose every connection must be one the relay made for that load's token; red with the
# per-file proxy emptied for rtmps (a direct connection, as an FFmpeg that
# stopped handing rtmps's TLS the option would make): 3 of the 4.
# 123 -> 142 on 2026-12-11 (D-SINK-121, dsink121): R22's nineteen, a player
# whose demuxer map is handed FFmpeg n9.1's prefer_libcurl from an mpv.conf
# line and from a token, zapped to an all-public HLS channel; a00f2c58's
# helper answers 133 passed, 9 failed (the key kept, every segment refused
# against the protocol list, the token not dropped), the fix 142 passed
# (docs/QA-RESULTS.md, "D-SINK-121").
# 142 -> 201 on 2026-12-11 (D-SINK-121 and D-SINK-122, round 2): R22's
# upper- and mixed-case arms, and R23, an upper-case HTTP_PROXY key in the
# demuxer map from a token, an mpv.conf line and another client's runtime
# append (with the pinned keys' case shadows), zapped to a public HLS
# master whose variant is on this machine, beside a no-key control;
# 271bfd26's helper answers 178 passed, 23 failed (the upper-case
# prefer_libcurl kept and chosen, the variant fetched from the trap past
# the relay), the fix 201 passed (docs/QA-RESULTS.md, "D-SINK-121 and
# D-SINK-122").
# 201 -> 228 on 2026-12-11 (F-GATE-37, fgate37): R24, http's method in
# the demuxer map (another client's CR LF value, an mpv.conf POST), and R25,
# mov's references (a token's enable_drefs on a relative one, an mpv.conf
# line with use_absolute_path on one naming 127.0.0.1:80), each zapped to
# from a direct stream; f497078d's helper answers 213 passed, 15 failed (ka
# fetched the injected line's /r24/leak, pub served x.mov past the relay,
# 127.0.0.1:80 served /x.mov), the fix 228 passed (docs/QA-RESULTS.md,
# "F-GATE-37").
# 228 -> 251 on 2026-12-11 (F-GATE-37 round 3, the lead's call G10): R26's
# twenty-three, what rtsp_flags' allowed class rests on, observed as a LISTEN
# socket in the namespace's /proc/net/tcp -- ffprobe alone with
# `-rtsp_flags listen` and `2` on an rtsp address nothing serves (each ends
# at tcp's refusal of listen_timeout -1000, nothing listens), its control
# with `-listen_timeout 2` (listens, and is seen), and the helper's `player
# start` on an rtsp channel nothing serves with the kept token
# `--demuxer-lavf-o=rtsp_flags=2` and with an mpv.conf `rtsp_flags=listen`.
# A resealed helper mutant that keeps a positive listen_timeout in the map
# whenever it holds rtsp_flags answers 247 passed, 4 failed (the player
# listened on 11.0.0.1:18557); a stand-in ffprobe that listens where the
# real one refuses and is deaf where it listens, 248 passed, 3 failed; the
# tree 251 passed (docs/QA-RESULTS.md, "F-GATE-37", "Round 3").
# 251 -> 258 on 2026-12-11 (the settle of round 3's recheck, the lead's call
# G12): R26's seven more, a third chain arm whose mpv.conf line holds
# `rtsp_flags=listen,listen_timeout=5`, so the helper's half of the class,
# the removal of listen_timeout before a load, is observed at the same sink.
# A resealed helper whose one change is listen_timeout out of the removed
# set answers 255 passed, 3 failed, all the new arm's (the key in the map,
# no range refusal, the player listened on 11.0.0.1:18557): every check of
# rounds 1 to 3 stayed green on it. The tree 258 passed (docs/QA-RESULTS.md,
# "F-GATE-37", "Round 3's recheck, settled").
# 258 -> 281 on 2026-12-11 (D-HOST-23, the lead's call J5): R27's 23, an
# rtp:// multicast channel played through the helper's own loadfile inside
# the rig's namespace -- zapped to from a udp channel it plays, with that
# file's own two lists in the map, two UDP sockets bound to the group and
# nothing else, and no datagram sent; a stream whose RTP header carries an
# extension plays with no damage line where the same stream as udp:// logs
# them; after another client's plain load the lists are the pins again, and
# a plain loadfile of the rtp address is refused. On 9897c165's helper 273
# passed, 8 failed, all R27's. Resealed exports of the tree, R27 alone (25
# checks with the teardown's two): the format pair dropped, 17 passed, 8
# failed; the protocol pair dropped, 17 and 8; the lists written into the
# map before the load instead of on the loadfile, 23 and 2 (the pins not
# back after a plain load, and a plain rtp load playing). The tree 281
# passed (docs/QA-RESULTS.md, "D-HOST-23: rtp channels on mpv 0.42").
# 281 -> 282 on 2026-12-12 (D-HOST-23, the lead's settle, J12): R27's 24th,
# that the capture filed no frame as TCP. The tests recheck's stand-in, one
# connection attempt to a closed loopback port, had passed every check of
# the case. On a copy of the rig that makes that attempt, R27 alone: 25
# passed, 1 failed, this one. The settled tree 282 passed.
# 282 -> 290 on 2026-12-12 (D-HOST-24 and D-PLY-110, the build lane): R27's
# eight more. Two probes while the rtp channel plays change nothing; the
# map's lists, the mark and the channel's two sockets after them; the
# control, another client's wider protocol list migrated by the next
# probe; a probe back on the udp channel; and the same address written
# RTP:// playing with the rtp file's own lists. With d4e3d840's helper R27
# alone: 29 passed, 5 failed. The tree 290 passed, twice. The rig's two
# reads of a failed load's log (R26's player arm, R27's plain load) keep
# the player past the load first (F-HARNESS-156), which adds no check.
# 290 -> 297 on 2026-12-12 (the lead's settle of that build's recheck,
# J25): R28's seven, D-HOST-24's rtsp half at the sink. A local playlist's
# rtsp channel plays with its load's own wider protocol list; two probes
# change nothing; the lists and the mark after them; it plays on; the
# control, one more protocol migrated by the next probe; and no probe
# printed a piece of the playing address. R28 alone: 9 passed on the tree;
# 7 passed, 2 failed with d4e3d840's helper and with rtsp dropped from the
# schemes the probe accepts; 8 passed, 1 failed with a probe that logs the
# address.
# 297 -> 309 on 2026-12-12 (D-SINK-126, the build lane, the lead's call
# J32): R29's twelve, the transport rule at the sink. A UDP socket of the
# rig on the loopback playlist's own port number counts datagrams: the
# premise (its own datagram is counted); the playlist parsed as a loopback
# source; the parse skipped the srt entry and counted it; a playlist FILE
# keeps the same entry; the playlist's http channel on its own port plays
# (three); a typed --url makes SRT handshakes arrive; the channel is back
# in the cache; the start on it answers local_address; no datagram for 6 s
# after; and the file's channel, started last, reaches the sink. R29
# alone: 14 passed on the tree; 11 passed, 3 failed with 0364730a's helper
# (the entry kept, the start not refused, 12 handshakes arrived). The tree
# 309 passed, twice.
# 309 -> 318 on 2026-12-15 (D-SINK-127, the build lane, the lead's call
# J113): R30's nine, the receive-buffer bound at the sink. Multicast on the
# rig's loopback (the premise); a public playlist of its own parsed with
# its udp channel at the bound; the parse skipped the same channel one
# over the bound and counted it; ffmpeg sending, the start at the bound
# plays and the player maps the 200 MiB ring; the over-bound channel is
# back in the cache; the start on it answers unsupported_scheme; the
# player plays on at its old path; a typed --url asking twice the bound
# plays with a 400 MiB ring. R30 alone: 11 passed on the tree; 8 passed, 3
# failed with 3f97a97a's helper (the entry kept, the start played it, the
# path moved). The tree 318 passed.
# 318 -> 320 the same day (D-SINK-127, the fix lane, K-6 of the tests
# check): R30 first starts the same group with no size, which plays, and
# whose largest anonymous mapping is above zero and under the ring, so the
# size (b) reads is the ring's and not one of the player's own. R30 alone:
# 13 passed on the tree; 10 passed, 3 failed with 3f97a97a's helper; the
# control set to fifo_size=1115505 turns only the control red. The tree
# 320 passed.
RELAY_SCENARIO_MIN=${RELAY_SCENARIO_MIN:-320}
# M2-06 (2026-12-28, the recording rig's step r4): the record scenario's
# preflight (scripts/dev-harness/record-scenario.sh check-tree,
# tests/record_rig.py): ONE check line over the rig's own parts -- its 55
# rows each with a function, the tools, the encoders, a private network
# namespace with its dummy interface and the bwrap root -- starting no
# player. The rows themselves are the live mode's, run under the heavy lock.
RECORD_PREFLIGHT_MIN=${RECORD_PREFLIGHT_MIN:-1}
# D-REL-14 (C2, 2026-11-22, lane-relsplit2): the service split guard
# (scripts/split-service.py --check) judges every `root.N` site in the
# service's files against the root's members -- 2,267 on this tree, all in
# Service.qml while no code-behind ships, and the same 2,267 over Part A's
# four-code-behind prototype of 9ed04be -- and then runs its own cases, 24 at
# first and 32 since the fix pass on 2a4ab03 (any script beside Service.qml
# that it does not import, a header nested at the root's indent, root?.[...]),
# so the step goes red when the judge stops judging even on a tree with
# nothing split. The site floor sits a little under the count, as the metric
# guard's does, so a refactor that folds a few references away is not a red
# gate and a judge that reads none is; the case floor is exact.
# D-REL-14 (C3, 2026-11-23, lane-relsplit3-move): the M5-01 region moved into
# Service-rewind.js and Service-sources.js, and the judge reads the same
# 2,267 sites across the three files (32 of 32 cases), so both floors stand.
# D-REL-14 (C4, 2026-11-24, lane-relsplit4-move): pip's 23 functions and
# player's 54 moved into Service-pip.js and Service-player.js, and togglePause
# and sources' other 44 after C3's in Service-rewind.js and Service-sources.js;
# the judge reads the same 2,267 sites across the five files (158 forwarders,
# 32 of 32 cases), so both floors stand.
# D-REL-15 (2026-11-24, lane-drel15): the judge refuses a function a
# code-behind makes but the callback of a synchronous Array method and one a
# CLOSURE-EXCEPTION comment excuses (kind `closure`), and gains two cases, a
# refusal and a clean layout: 32 -> 34 cases. persistActiveLater adds a root
# function and one site (2,268), so the site floor stands.
SERVICE_SPLIT_SITES_MIN=${SERVICE_SPLIT_SITES_MIN:-2200}
SERVICE_SPLIT_CASES_MIN=${SERVICE_SPLIT_CASES_MIN:-34}
# D-REL-16 (2026-11-25, lane-l3a): the build stamp guard
# (scripts/build_stamps.py --check) reads every runtime file release.py's
# runtime_files reaches -- 26 on this tree: the three QML entry points,
# Model.mjs, the four code-behinds and the 18 model parts -- and a stamp from
# each, then runs its own cases (46: every refusal kind, the cut and the
# strict check), so the step goes red when the judge stops judging. Both
# floors sit at the tree's counts, and are floors, not equalities: a runtime
# file the guard stops reading is one whose mixed build nothing could see, and
# a new one raises the floor in the same commit (the gate recheck of 1c64c77
# read "exact" here beside a `<` comparison).
# D-REL-16 (2026-11-25, lane-l3fix): two cases for `needless`, a file that
# differs from the main a cut compares with only in its stamp (a cut against
# a local main behind origin's), one strict and one cut: 46 -> 48.
BUILD_STAMPS_FILES_MIN=${BUILD_STAMPS_FILES_MIN:-26}
BUILD_STAMPS_CASES_MIN=${BUILD_STAMPS_CASES_MIN:-48}
# D-PERF-3 (2026-10-21, lane-bounds-s): the trim shape guard reads Model.mjs,
# the 18 parts and the 3 shipped .qml files; fewer means it stopped reading
# some of them.
TRIM_GUARD_FILES_MIN=${TRIM_GUARD_FILES_MIN:-22}
# D-PERF-11 (2026-10-22, lane-bounds-s4): the model regex guard reads the same
# 22 files and every regex literal the trim guard reads (68 on this tree);
# fewer literals means its scanner stopped seeing some of them.
MODEL_REGEX_LITERALS_MIN=${MODEL_REGEX_LITERALS_MIN:-60}
# F-HARNESS-35 (2026-10-24, lane-p23-docs): the README notice join reads 28
# backticked notices from README.md and joins 19 (14 exact, 2 composed, 3
# elided; 9 skipped as key chords or a command, each printed). Fewer joined
# means the extraction stopped seeing quotes, not that the README improved.
# 2026-11-25, lane-l3b (D-REL-16): 19 -> 32, the count the tree joins -- 31
# on its parent, and `Loaded mid-update` (model/view.mjs) the 32nd.
# 2026-11-25, lane-l3fix (D-REL-16, the words recheck): 32 -> 34, the
# Updating sentence and the Troubleshooting bullet quoting `Loaded
# mid-update` once more each for a disable and an enable after an update.
# 2026-12-02, lane-cut021 (the 0.21.0 cut): 34 -> 35, the count the tree
# joins: the Updating paragraph's sentence on a shell still running 0.20.0
# quotes `Updated` once more.
README_NOTICES_MIN=${README_NOTICES_MIN:-35}
# F-M3-20 (2026-10-24, lane-p23-docs): the SR register holds 40 rows, the
# one count the gate reads from the checker's summary line (its citation
# and file counts are printed, never floored, and the first version of
# this comment quoted two of them that the tree no longer read); fewer
# rows means the register table moved out from under the row regex,
# which is the failure this guards.
SR_REGISTER_ROWS_MIN=${SR_REGISTER_ROWS_MIN:-40}
# D-DOC-28 (2026-10-28, lane-doc28): the double-encoding guard reads every
# UTF-8 text file the tree lists, tracked or not yet staged -- 405 on
# lane-doc28, with preview.png and the gzipped EPG fixture skipped by name.
# Fewer means it stopped reading part of the tree. A commit that deletes
# files lowers this in the same commit and says which, as the text format
# guard's 61 -> 58 did; a new file needs nothing.
DOUBLE_ENCODING_FILES_MIN=${DOUBLE_ENCODING_FILES_MIN:-405}
# The mpv option guard (D-SINK-43..46, 2026-10-29): mpv 0.41.0 lists 899
# option bases; a guard that classified fewer read a different mpv or none.
# 899 -> 936 on 2026-12-12, the 0.22.0 cut: mpv 0.42.0 lists 936 (the host
# update of 2026-12-07; the gate has printed 936 since).
MPV_OPTIONS_MIN=${MPV_OPTIONS_MIN:-936}
# F-GATE-37 (2026-12-11): FFmpeg n9.1 prints 237 keys in the 27 sections a
# --demuxer-lavf-o map reaches (the format, I/O and URL contexts, the
# protocols on the helper's lists, the formats on its format list); a guard
# that counted fewer read a different ffmpeg or skipped a section. Judged
# only when ffmpeg is installed: without it the guard says so in a note.
# Re-levelled on 2026-12-11 (F-GATE-37 round 2, the lead's call G6) to the
# tree's count, still 237: round 2 added two keys the listing does not print
# (held by name, not counted here) and held constants, ranges and defaults,
# which a broken reader turns red on its own, so they need no floor.
# 237 -> 243 on 2026-12-11 (D-HOST-23, the lead's call J6): the helper's own
# loadfile of an rtp:// channel carries a format list naming FFmpeg's rtp
# demuxer, so the guard reads `-h demuxer=rtp` too, a 28th section of six
# printed keys (rtp_flags and listen_timeout removed, four allowed), with
# pkt_size held unprinted, the seventeenth such entry.
FFMPEG_KEYS_MIN=${FFMPEG_KEYS_MIN:-243}

step() { printf '\n== %s\n' "$*"; }
ok()   { printf 'ok   %s\n' "$*"; }
bad()  { printf 'FAIL %s\n' "$*"; fail=1; }

# --- the corpus the two byte scans run over -------------------------------
#
# E3, kept because it is the first half of the same story: the ASCII list used
# to be hand-maintained, and `[[ -f $file ]] || continue` dropped directories -
# so scripts/gen-playlist.py (a .py source, which CLAUDE.md rule 8 covers),
# every scripts/*.sh, everything under scripts/dev-harness/ and every fixture
# SUBdirectory went unscanned. The gate was green partly by accident:
# tests/fixtures/qa-nonascii/ was skipped because it is a directory, not
# because anyone excluded it. That is why the list is a pathspec against git
# and the exclusions are BY NAME.
#
# F-GATE-1. Both scans were driven from `git ls-files`, which lists the INDEX.
# A file that EXISTS in the working tree but has not been staged was therefore
# not scanned at all -- and a lane adding files is precisely the population
# these two checks exist to police. Found by the helper lane on itself: its
# first commit was red for a literal e-acute in a brand-new test file, a byte
# this gate had called green minutes earlier, because the check that was meant
# to stop it ran before the `git add` that made it visible. The printed count
# ("162 files scanned") read as coverage while silently excluding exactly that
# population, which is CLAUDE.md rule 14's shape: a check that cannot go red
# for the failure it guards is not a check.
#
# `--cached --others --exclude-standard` is the whole fix:
#   --cached            everything in the index -- ls-files' old default, so
#                       nothing that used to be scanned stops being scanned
#   --others            every path present in the working tree that is NOT in
#                       the index: the new file, BEFORE it is staged
#   --exclude-standard  apply .gitignore, .git/info/exclude and
#                       core.excludesFile. This one is load-bearing, not
#                       tidiness: without it the scan reads __pycache__/*.pyc,
#                       which are control bytes end to end, and the gate is
#                       red for everyone who has ever run the python suite.
# The two sets are disjoint -- a path is in the index or it is an "other",
# never both -- so the count does not double-count. The untracked share is
# printed SEPARATELY so the number stays honest about what it scanned.
#
# Rejected: `find`, which cannot read .gitignore and would walk .git/ and
# node_modules/; and `git status --porcelain`, which reports only CHANGED
# tracked paths and would drop the clean majority of the corpus.
#
# Consequence, accepted deliberately: an unignored stray file in the working
# tree is now scanned, and fails the gate if it carries the bytes rule 8
# forbids. That is wanted. An unignored file in the tree is a file somebody is
# about to commit -- `git add -A` cannot tell whose it is (rule 4b) -- and the
# declaration that a path is scratch belongs in .gitignore, where the next
# contributor can also see it. The finding line says "untracked" and names
# that remedy so the diagnosis is one line rather than a puzzle.
gate_corpus=()
declare -A gate_is_new=()
gate_load_corpus() {   # argv: pathspecs. Fills gate_corpus[] and gate_is_new[].
  local rel
  gate_corpus=()
  gate_is_new=()
  while IFS= read -r -d '' rel; do gate_is_new["$rel"]=1; done \
    < <(git -C "$ROOT" ls-files --others --exclude-standard -z -- "$@")
  while IFS= read -r -d '' rel; do gate_corpus+=( "$rel" ); done \
    < <(git -C "$ROOT" ls-files --cached --others --exclude-standard -z -- "$@")
}
gate_new_suffix() {   # $1: repo-relative path. A note if it is not in the index.
  [[ -v gate_is_new[$1] ]] || return 0
  printf ' (untracked -- in your tree, not in the index; if it is scratch, .gitignore it)'
}

gate_ascii_scan() {
  local rel file suffix bad_any=0 scanned=0 newly=0
  local -a specs=( '*.js' '*.mjs' '*.py' '*.json' 'bin/*' 'scripts/*.sh' \
                   'scripts/dev-harness/*' 'tests/fixtures/*' 'docs/ARCHITECTURE.md' )
  local -a exempt_files=( 'tests/fixtures/qa-player/qa-player.m3u' \
                          'scripts/dev-harness/fixtures/harness.m3u.in' )
  gate_load_corpus "${specs[@]}"
  for rel in "${gate_corpus[@]}"; do
    # Product owner ruling, 2026-09-14. The gate exists so that SOURCE stays
    # ASCII: escapes stay escapes and no tool silently rewrites a byte. A data
    # fixture that carries non-ASCII is the opposite case - carrying it IS what
    # it tests, because channel names are Cyrillic, Japanese and accented Latin
    # in the real world. So fixtures are exempt, but only BY NAME, one line per
    # file with the reason. A directory-wide glob would let the next file in
    # slip past unnoticed, which is how this gate was quietly green before.
    case $rel in
      */nonascii/*|tests/fixtures/qa-nonascii/*) continue ;;       # a whole tree, named for the purpose
      tests/fixtures/qa-player/qa-player.m3u) continue ;;          # channel names in German, Japanese and a check mark
      scripts/dev-harness/fixtures/harness.m3u.in) continue ;;     # channel names in French and Russian
    esac
    file="$ROOT/$rel"
    [[ -f $file ]] || continue
    scanned=$(( scanned + 1 ))
    [[ -v gate_is_new[$rel] ]] && newly=$(( newly + 1 ))
    if LC_ALL=C grep -n -P '[^\x00-\x7F]' "$file" >/dev/null; then
      suffix=$(gate_new_suffix "$rel")
      printf 'non-ASCII bytes in %s%s:\n' "$rel" "$suffix"
      LC_ALL=C grep -n -P '[^\x00-\x7F]' "$file" | head -5
      bad_any=1
    fi
  done
  # An exclusion that names a file which no longer exists is a dead line: it
  # goes on reading like a considered exemption while guarding nothing, and the
  # next person to move that fixture gets no signal. Same join-by-name failure
  # as rule 13, inside this very step, so assert the join.
  for rel in "${exempt_files[@]}"; do
    if [[ ! -f "$ROOT/$rel" ]]; then
      printf 'ascii exclusion names a path that does not exist: %s\n' "$rel"
      bad_any=1
    fi
  done
  if (( scanned == 0 )); then
    bad "ascii check scanned no files at all (is this a git checkout?)"; return 1
  elif (( bad_any )); then
    bad "ascii check ($scanned files scanned, $newly untracked)"; return 1
  else
    ok "ascii check ($scanned files scanned, $newly untracked)"; return 0
  fi
}

gate_control_scan() {
  local rel file suffix bad_any=0 scanned=0 newly=0
  local -a specs=( '*.js' '*.mjs' '*.py' '*.qml' '*.json' '*.sh' 'bin/*' 'scripts/dev-harness/*' )
  gate_load_corpus "${specs[@]}"
  for rel in "${gate_corpus[@]}"; do
    case $rel in
      *.gz|*.png|*.jpg) continue ;;                               # binary by definition
    esac
    file="$ROOT/$rel"
    [[ -f $file ]] || continue
    scanned=$(( scanned + 1 ))
    [[ -v gate_is_new[$rel] ]] && newly=$(( newly + 1 ))
    # -a is load-bearing: without it grep SKIPS the file the moment it holds a
    # NUL, which is exactly the file this check exists to find.
    if LC_ALL=C grep -a -q -P '[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]' "$file" 2>/dev/null; then
      suffix=$(gate_new_suffix "$rel")
      printf 'raw control bytes in %s%s (write them as \\uXXXX escapes)\n' "$rel" "$suffix"
      bad_any=1
    fi
  done
  if (( scanned == 0 )); then
    bad "control-byte check scanned no files at all"; return 1
  elif (( bad_any )); then
    bad "control-byte check ($scanned files scanned, $newly untracked)"; return 1
  else
    ok "control-byte check ($scanned files scanned, $newly untracked)"; return 0
  fi
}

# The qmllint step's two halves, as functions above the first `step` so the
# door below can run them alone (tests/test_qmllint_count.py drives it over a
# generated file: the count the gate PRINTS is what F-GATE-16 is about, and a
# test that called only the counting script could pass while this file went
# on grepping qmllint's text).
gate_qmllint_root() {
  mkdir -p "$QMLROOT/qs" || bad "could not create the qmllint import root $QMLROOT"
  ln -sfn "$SHELL_DIR/Commons" "$QMLROOT/qs/Commons" || bad "could not link qs.Commons into $QMLROOT"
  ln -sfn "$SHELL_DIR/Ui" "$QMLROOT/qs/Ui" || bad "could not link qs.Ui into $QMLROOT"
  [[ -d $QMLROOT/qs/Commons && -d $QMLROOT/qs/Ui ]] || bad "qs.Commons / qs.Ui do not resolve under $QMLROOT"
}

gate_qmllint_file() {
  local file=$1 output lint_status counts errors warnings model_members members_out members_status
  # F-GATE-16: counted from qmllint's `--json` report, which is whole.
  # The text output these counts were grepped from is, on qmllint 6.12.0,
  # only a trailing run of what it finds (Guide.qml 385 lines of 649
  # entries), so every count printed here read low and CHECK_VERBOSE
  # showed a fraction. qmllint-count.py runs qmllint, reads the report and
  # prints `errors warnings model-members`, then every entry; a syntax
  # error is typed a warning and told only by qmllint's exit status, which
  # the script turns into an error. A report it cannot read is red.
  output=$(python3 "$ROOT/scripts/qmllint-count.py" --list "$QT_BIN/qmllint" -I "$QMLROOT" -I "$QML_IMPORTS" "$file" 2>&1)
  lint_status=$?
  counts=${output%%$'\n'*}
  if [[ $output == *$'\n'* ]]; then output=${output#*$'\n'}; else output=""; fi
  if (( lint_status != 0 )) || [[ ! $counts =~ ^([0-9]+)\ ([0-9]+)\ ([0-9]+)$ ]]; then
    bad "$(basename "$file"): qmllint's findings could not be counted"
    printf '%s\n' "$counts" "$output"
    return
  fi
  errors=${BASH_REMATCH[1]}
  warnings=${BASH_REMATCH[2]}
  model_members=${BASH_REMATCH[3]}
  # D-REL-5: qmllint reads no ES module's exports, so since the model
  # became Model.mjs every Model member it reaches is a `missing-property`
  # on type "Model". The first version of this comment said the classic
  # Model.js was not resolved either, so no check was lost. Measured, that
  # was false: Model.js WAS resolved, a real member drew nothing and a
  # mistyped one drew a warning naming it (BarWidget.qml 0 -> 1). Here that
  # warning would be one line in a bucket of hundreds, so the member lines
  # are counted apart, to keep the rest comparable with the baseline.
  # They are NOT what judges a member any more (Qt 6.12): the judge used
  # to read the names out of these lines, and qmllint 6.12.0's text output
  # prints only a trailing run of what it finds (BarWidget.qml 7 of the 25
  # warnings its --json lists), so a mistyped member at BarWidget.qml:86
  # drew no line and the judge passed. check-model-members.py now reads the
  # QML itself and judges every `Model.<name>` in code against the
  # aggregator's export names, including the positions qmllint never
  # reached; an unknown one is red, and so is a file it could not read.
  members_out=$(python3 "$ROOT/scripts/check-model-members.py" --root "$ROOT" --file "$file")
  members_status=$?
  if (( errors > 0 )); then
    bad "$(basename "$file"): $errors error(s), $warnings warning(s)"
    printf '%s\n' "$output"
  else
    ok "$(basename "$file"): 0 errors, $(( warnings - model_members )) warning(s) + $model_members on Model members"
    if [[ ${CHECK_VERBOSE:-0} == 1 && -n $output ]]; then printf '%s\n' "$output"; fi
  fi
  if (( members_status != 0 )); then
    bad "$(basename "$file"): a Model member that Model.mjs does not export"
    printf '%s\n' "$members_out"
  fi
}

# F-GATE-29 (2026-11-23): the service's INLINE view through qmllint. Since
# D-REL-14's C3 a function moved into a code-behind (`Service-<domain>.js`)
# is read by no linter on its own: qmllint does not follow a script import,
# and given the .js it checks its syntax alone (measured on 6.12.0: a
# block-scoped `var` and an unknown name drew nothing), so C3 took
# Service.qml's entries from 433 to 371 and nothing reported the 62 it
# dropped. The view is the one-file Service.qml the split was cut from
# (scripts/service_files.py), which is the scope the moved bodies run in;
# qmllint-count.py --service lints it beside the files Service.qml imports
# and names each finding at the file and line it stands on. A Model member
# is not judged here: check-model-members.py, run on Service.qml above,
# already reads each code-behind under Service.qml's imports.
gate_qmllint_view() {
  local service=$1 names label output lint_status counts errors warnings model_members
  names=$(python3 "$ROOT/scripts/service_files.py" names "$service" 2>&1)
  if (( $? != 0 )); then
    bad "$(basename "$service"): its files are refused by the service readers, so its inline view was not linted"
    printf '%s\n' "$names"
    return
  fi
  if [[ $names != *$'\n'* ]]; then
    ok "$(basename "$service") declares no code-behind: its own lint above reads all of it"
    return
  fi
  label=${names//$'\n'/, }
  output=$(python3 "$ROOT/scripts/qmllint-count.py" --list --service "$QT_BIN/qmllint" -I "$QMLROOT" -I "$QML_IMPORTS" "$service" 2>&1)
  lint_status=$?
  counts=${output%%$'\n'*}
  if [[ $output == *$'\n'* ]]; then output=${output#*$'\n'}; else output=""; fi
  if (( lint_status != 0 )) || [[ ! $counts =~ ^([0-9]+)\ ([0-9]+)\ ([0-9]+)$ ]]; then
    bad "$(basename "$service")'s inline view ($label): qmllint's findings could not be counted"
    printf '%s\n' "$counts" "$output"
    return
  fi
  errors=${BASH_REMATCH[1]}
  warnings=${BASH_REMATCH[2]}
  model_members=${BASH_REMATCH[3]}
  if (( errors > 0 )); then
    bad "$(basename "$service")'s inline view ($label): $errors error(s), $warnings warning(s)"
    printf '%s\n' "$output"
  else
    ok "$(basename "$service")'s inline view ($label): 0 errors, $(( warnings - model_members )) warning(s) + $model_members on Model members"
    if [[ ${CHECK_VERBOSE:-0} == 1 && -n $output ]]; then printf '%s\n' "$output"; fi
  fi
}

# One file through the qmllint step, and nothing else: the door
# tests/test_qmllint_count.py drives. Like the byte-scan door below it stays
# above the first `step`, so no other gate runs.
if [[ ${1:-} == --qmllint-file ]]; then
  if (( $# != 2 )) || [[ ! -f $2 ]]; then
    printf 'usage: %s --qmllint-file <file.qml>\n' "$0" >&2; exit 2
  fi
  [[ -x "$QT_BIN/qmllint" ]] || { printf 'qmllint not found at %s\n' "$QT_BIN/qmllint" >&2; exit 2; }
  gate_qmllint_root
  gate_qmllint_file "$2"
  exit $fail
fi

# The service's inline view through the qmllint step, and nothing else: the
# door tests/test_qmllint_count.py drives for F-GATE-29.
if [[ ${1:-} == --qmllint-view ]]; then
  if (( $# != 2 )) || [[ ! -f $2 ]]; then
    printf 'usage: %s --qmllint-view <Service.qml>\n' "$0" >&2; exit 2
  fi
  [[ -x "$QT_BIN/qmllint" ]] || { printf 'qmllint not found at %s\n' "$QT_BIN/qmllint" >&2; exit 2; }
  gate_qmllint_root
  gate_qmllint_view "$2"
  exit $fail
fi

# One byte scan, against one root, and nothing else. This is the door
# tests/test_gate_file_scan.py drives: it builds throwaway git repositories in
# a temp directory and runs the REAL functions above over them, rather than
# reimplementing the scan in python where it could pass while the gate is
# broken (CLAUDE.md 12). It must stay above the first `step` so that no other
# gate runs, and it never touches this repository.
if [[ ${1:-} == --byte-scan ]]; then
  if (( $# != 3 )); then
    printf 'usage: %s --byte-scan ascii|control <root>\n' "$0" >&2; exit 2
  fi
  ROOT=$(cd "$3" 2>/dev/null && pwd) || { printf 'no such root: %s\n' "$3" >&2; exit 2; }
  case $2 in
    ascii)   gate_ascii_scan ;;
    control) gate_control_scan ;;
    *)       printf 'unknown scan: %s\n' "$2" >&2; exit 2 ;;
  esac
  exit $?
fi

step "omarchy plugin validate $ROOT"
if omarchy plugin validate "$ROOT"; then ok "manifest valid"; else bad "manifest invalid"; fi

step "qmllint (imports: $QMLROOT, $QML_IMPORTS)"
gate_qmllint_root
if [[ ! -x "$QT_BIN/qmllint" ]]; then
  # Name the package, not an install command: the marketplace security baseline
  # scans this file as commands and cannot tell a message string from a real one.
  # scripts/check-marketplace-capabilities.py is what holds this phrasing in
  # place; this comment alone never did.
  bad "qmllint not found at $QT_BIN/qmllint (it ships in the qt6-declarative package)"
else
  linted=0
  # E2: the list was "$ROOT"/*.qml and "$ROOT"/tests/*.qml, so
  # scripts/dev-harness/shell.qml - the fake EVERY scenario in this repo runs
  # against, and the thing CLAUDE.md rule 10 says must never be more forgiving
  # than the real host - was never linted. A QML error there leaves this gate
  # green while every harness scenario fails to start.
  #
  # The harness fake imports "Model.mjs", which run.sh stages beside it in the
  # scratch root with the parts under model/ it re-exports (D-REL-5). Lint it
  # the way it actually runs, or the import warning is noise and the Model.*
  # calls are never resolved at all.
  stage="$CHECK_TMP/dev-harness"
  mkdir -p "$stage"
  for f in "$ROOT"/scripts/dev-harness/*.qml "$ROOT"/scripts/dev-harness/*.js; do
    [[ -f $f ]] || continue
    cp "$f" "$stage/" || bad "could not stage $(basename "$f") for linting"
  done
  ln -sfn "$ROOT/Model.mjs" "$stage/Model.mjs"
  ln -sfn "$ROOT/model" "$stage/model"
  for file in "$ROOT"/*.qml "$ROOT"/tests/*.qml "$stage"/*.qml; do
    [[ -f $file ]] || continue
    linted=$(( linted + 1 ))
    gate_qmllint_file "$file"
  done
  gate_qmllint_view "$ROOT/Service.qml"
  # `[[ -f $file ]] || continue` means an unmatched glob lints NOTHING while
  # the gate reports green. Count what was actually linted.
  if (( linted < QMLLINT_FILES_MIN )); then
    bad "qmllint examined $linted file(s), expected at least $QMLLINT_FILES_MIN"
  else
    ok "qmllint examined $linted file(s)"
  fi
fi

step "node tests/Model.test.js"
if command -v node >/dev/null 2>&1; then
  node_log="$CHECK_TMP/node.log"
  if node "$ROOT/tests/Model.test.js" >"$node_log" 2>&1; then
    cat "$node_log"
    # The runner prints "<n> checks, <m> failure(s)". An emptied or renamed
    # test file exits 0 having asserted nothing; assert the count.
    node_checks=$(grep -oE '^[0-9]+ checks' "$node_log" | head -1 | grep -oE '^[0-9]+')
    if [[ -z $node_checks ]]; then
      bad "node tests printed no check count at all"
    elif (( node_checks < NODE_CHECKS_MIN )); then
      bad "node tests ran $node_checks checks, expected at least $NODE_CHECKS_MIN"
    else
      ok "node tests ($node_checks checks)"
    fi
  else
    cat "$node_log"; bad "node tests"
  fi
  # R23g (round 13). The real FileView delivers the reload its OWN save
  # raises only sometimes (never for a lone save at idle; under load, or
  # with a later write queued, it lands carrying our own text), measured in
  # scripts/dev-harness/spikes/filewatch/. The harness delivers it by
  # default; this run delivers it never, so a pin that holds only because
  # the echo arrived goes red here. Same suite, same count.
  # F-HARNESS-136 (2026-11-28). This run also boots every service in the
  # host's usual order, IPTV_HARNESS_FRESH=creation: the fresh API's
  # wrappers end at the host's sync BEFORE the state load, where the first
  # run keeps them through it. A check red here alone names one of the two
  # levers; run it with each variable alone to tell which.
  node_log2="$CHECK_TMP/node-no-echo.log"
  if IPTV_HARNESS_OWN_ECHO=none IPTV_HARNESS_FRESH=creation node "$ROOT/tests/Model.test.js" >"$node_log2" 2>&1; then
    node_checks2=$(grep -oE '^[0-9]+ checks' "$node_log2" | head -1 | grep -oE '^[0-9]+')
    if [[ -z $node_checks2 || $node_checks2 != "${node_checks:-}" ]]; then
      bad "node tests without the own-write echo ran ${node_checks2:-no} checks, against ${node_checks:-no} with it"
    else
      ok "node tests without the own-write echo, R23g ($node_checks2 checks)"
    fi
  else
    grep -E 'FAIL|failure' "$node_log2" | head -40; bad "node tests without the own-write echo (R23g)"
  fi
else
  bad "node not found (dev-only dependency: mise use node)"
fi

step "python3 -m unittest discover -s tests"
py_log="$CHECK_TMP/python.log"
# F-HARNESS-113. tests/helper_loader.py fingerprints the owner's real
# state.json and shell.json and two test modules assert them unchanged, which
# read the owner's own running shell saving its state (every refresh, six
# hours by default) as five failures in a gate that wrote nothing. So where
# bwrap can do it, the suite runs in a mount namespace in which those two
# folders are read-only: nothing the suite starts can write them, the guard
# asks the kernel whether that held (mount_is_read_only), and only then
# takes a moved fingerprint as somebody else's. Without bwrap, or with a
# folder absent, the guard is as strict as it was.
py_wrap=()
py_wrap_note="the owner's state and settings folders writable, so any change to them is red"
if command -v bwrap >/dev/null 2>&1; then
  live_state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy-iptv"
  live_config_dir="$HOME/.config/omarchy"
  py_try=(bwrap --dev-bind / / --ro-bind-try "$live_state_dir" "$live_state_dir"
          --ro-bind-try "$live_config_dir" "$live_config_dir")
  if "${py_try[@]}" true >/dev/null 2>&1; then
    py_wrap=("${py_try[@]}")
    py_wrap_note="the owner's state and settings folders read-only to them"
  fi
fi
if (cd "$ROOT" && "${py_wrap[@]}" python3 -m unittest discover -s tests) >"$py_log" 2>&1; then
  cat "$py_log"
  # `Ran 0 tests ... OK` exits 0. A tests/ directory that stops being
  # discoverable is invisible without this.
  py_tests=$(grep -oE '^Ran [0-9]+ test' "$py_log" | head -1 | grep -oE '[0-9]+')
  if [[ -z $py_tests ]]; then
    bad "python tests printed no test count at all"
  elif (( py_tests < PY_TESTS_MIN )); then
    bad "python ran $py_tests tests, expected at least $PY_TESTS_MIN"
  else
    ok "python tests ($py_tests tests; $py_wrap_note)"
  fi
else
  cat "$py_log"; bad "python tests"
fi

step "model split (scripts/split-model.mjs --check)"
# D-REL-5. The model is Model.mjs and the parts under model/ it re-exports.
# This proves the tree as it stands: every part's generated import and export
# lines are what the script would write, no top-level initializer reads
# another part (a cyclic import hands it undefined, silently -- measured), no
# code writes to a top-level binding, every part loads, and Model.mjs exports
# exactly the names its own lines list. `--relink` repairs the generated lines
# after an edit adds a call across parts.
if command -v node >/dev/null 2>&1; then
  if node "$ROOT/scripts/split-model.mjs" --check --root "$ROOT" >"$CHECK_TMP/split.log" 2>&1; then
    ok "model split ($(grep -oE '^declarations: [0-9]+ in [0-9]+ parts' "$CHECK_TMP/split.log" | head -1))"
  else
    bad "model split"; cat "$CHECK_TMP/split.log"
  fi
else
  bad "node not found; the model split cannot be checked"
fi

step "helper split (scripts/split-helper.py --check)"
# D-REL-7. The helper is bin/omarchy-iptv, a stub that shields and then
# compiles the parts its HELPER_PARTS names, from bin/helper/, into its own
# namespace, so they run as the one file they were cut from. This proves the
# tree as it stands: the list is a literal of distinct names (read the one way
# every reader reads it, scripts/helper_files.py); the stub carries exactly
# the loader those names generate, directly after the shield, so nothing is
# compiled before the process is non-dumpable (D-SINK-9); every named part
# starts with the generated header, matches the length and CRC-32 its entry
# in the list gives (with CRLF read as LF, as the stub reads it, so a
# core.autocrlf checkout is not damage; an edit is sealed with --seal) and
# compiles; and bin/helper/ holds nothing the list leaves out but names
# starting with ".", a bytecode directory included, because the stub
# refuses to start beside any of it. The release allowlist step below proves
# every part ships, and the python suite runs the helper they make.
if python3 "$ROOT/scripts/split-helper.py" --check --root "$ROOT" >"$CHECK_TMP/split-helper.log" 2>&1; then
  ok "helper split ($(sed -n 's/^split-helper: check ok (\(.*\))$/\1/p' "$CHECK_TMP/split-helper.log" | head -1))"
else
  bad "helper split"; cat "$CHECK_TMP/split-helper.log"
fi

step "service split guard (scripts/split-service.py --check)"
# D-REL-14. Service.qml's functions move by domain into classic-JS
# code-behinds, Service-<domain>.js, each reached through a one-line
# forwarder left at its old place; the readers (scripts/service_files.py and
# tests/service-files.js) are the one list of them. This proves the tree as it
# stands: whatever the readers refuse, and on top of their verdict a name
# declared twice at the root, any script (*.js, *.mjs) beside Service.qml
# that it does not import as a code-behind, the model's own excepted,
# a qualifier named outside its forwarders, `this` or `arguments` in a
# code-behind, a code-behind naming its own function unqualified, a function
# a code-behind makes that is no synchronous Array method's callback and
# carries no CLOSURE-EXCEPTION (D-REL-15: one can take the QML engine down,
# a SIGSEGV, measured, when anything calls it after its Service is deleted),
# and a root.N that is no member of the root -- the member check qmllint
# stopped making once a body moved, and only ever warned about. Then the
# script's own cases, so the judge is seen judging on a tree with nothing
# split.
split_service_log=$CHECK_TMP/split-service.log
if python3 "$ROOT/scripts/split-service.py" --check --root "$ROOT" --qml-dir "$QML_IMPORTS" >"$split_service_log" 2>&1; then
  split_sites=$(grep -oE '[0-9]+ root member site\(s\) judged' "$split_service_log" | head -1 | grep -oE '^[0-9]+')
  split_cases=$(grep -oE 'self-test [0-9]+ of [0-9]+ cases' "$split_service_log" | head -1 | grep -oE '^self-test [0-9]+' | grep -oE '[0-9]+')
  if [[ -z $split_sites || -z $split_cases ]]; then
    cat "$split_service_log"; bad "service split guard printed no site or case count"
  elif (( split_sites < SERVICE_SPLIT_SITES_MIN )); then
    cat "$split_service_log"; bad "service split guard judged $split_sites root member site(s), expected at least $SERVICE_SPLIT_SITES_MIN"
  elif (( split_cases < SERVICE_SPLIT_CASES_MIN )); then
    cat "$split_service_log"; bad "service split guard ran $split_cases of its own cases, expected at least $SERVICE_SPLIT_CASES_MIN"
  else
    ok "service split guard ($(sed -n 's/^split-service: check ok (\(.*\))$/\1/p' "$split_service_log" | head -1))"
  fi
else
  cat "$split_service_log"; bad "service split guard"
fi

step "build stamp guard (scripts/build_stamps.py --check)"
# D-REL-16. A shell that starts while `omarchy plugin update` writes the
# plugin can load files of two builds, and Qt's disk cache can keep the mix
# through every restart (call (d), measured). So every runtime file carries a
# build stamp, a literal of the version of the last cut that changed it, in
# its kind's one form, and model/build.mjs's BUILD_FILES names each file with
# the stamp it carries. This proves the tree as it stands: each runtime file
# (release.py's runtime_files, in load order) carries exactly one stamp of
# its kind, by its own name, in the exact form and place (a code-behind's is
# its first function, a part's its first declaration), whose value is a
# version no higher than PLUGIN_VERSION; and BUILD_FILES is the generated
# block directly under PLUGIN_VERSION, a row for each other runtime file in
# load order, each equal to what that file carries. Then the script's own
# cases, the --cut and strict ones in scratch repositories, so the judge is
# seen judging. release.py check calls the same judge; release.py build adds
# the cut's own check, that a file the cut changes carries its version.
build_stamps_log=$CHECK_TMP/build-stamps.log
if python3 -I "$ROOT/scripts/build_stamps.py" --check --root "$ROOT" >"$build_stamps_log" 2>&1; then
  stamp_files=$(sed -n 's/^build-stamps: check ok (\([0-9]*\) runtime file(s), \([0-9]*\) stamp(s) read, .*$/\1 \2/p' "$build_stamps_log" | head -1)
  stamp_cases=$(grep -oE 'self-test [0-9]+ of [0-9]+ cases' "$build_stamps_log" | head -1)
  stamp_ran=$(printf '%s\n' "$stamp_cases" | grep -oE 'of [0-9]+' | grep -oE '[0-9]+')
  stamp_passed=$(printf '%s\n' "$stamp_cases" | grep -oE '^self-test [0-9]+' | grep -oE '[0-9]+')
  if [[ -z $stamp_files || -z $stamp_ran || -z $stamp_passed ]]; then
    cat "$build_stamps_log"; bad "build stamp guard printed no file or case count"
  elif (( ${stamp_files% *} < BUILD_STAMPS_FILES_MIN || ${stamp_files#* } < BUILD_STAMPS_FILES_MIN )); then
    cat "$build_stamps_log"; bad "build stamp guard read ${stamp_files#* } stamp(s) over ${stamp_files% *} runtime file(s), expected at least $BUILD_STAMPS_FILES_MIN"
  elif (( stamp_passed != stamp_ran || stamp_ran < BUILD_STAMPS_CASES_MIN )); then
    cat "$build_stamps_log"; bad "build stamp guard passed $stamp_passed of its own $stamp_ran cases, expected all of at least $BUILD_STAMPS_CASES_MIN"
  else
    ok "build stamp guard ($(sed -n 's/^build-stamps: check ok (\(.*\))$/\1/p' "$build_stamps_log" | head -1))"
  fi
else
  cat "$build_stamps_log"; bad "build stamp guard"
fi

step "qmltestrunner tests/Model.spec.qml"
if [[ -x "$QT_BIN/qmltestrunner" ]]; then
  qml_log="$CHECK_TMP/qmltest.log"
  # F-HARNESS-20's sibling in the gate itself. Run with a decoy HOME and decoy
  # XDG directories on 2026-10-13, the whole gate left exactly two things in
  # the decoy, both from this step: a QML bytecode cache
  # (~/.cache/qmltestrunner/qmlcache) and ~/.config/fcitx/dbus. On an ordinary
  # run that decoy is the developer's real home, on every commit. Both are
  # content-free, and still not ours to write: the runner gets a home inside
  # CHECK_TMP, which the EXIT trap removes. (The clip and logo check-trees did
  # the same and are fixed in their own files.)
  qml_home="$CHECK_TMP/qml-home"
  mkdir -p -m 700 "$qml_home"
  # F-HARNESS-105: with no display reachable (a headless lane's run), the
  # session's gtk3 platform theme ends the runner with status 1 before any
  # test function runs; drop the theme then, and only then.
  qml_theme_unset=()
  qa_display_reachable || qml_theme_unset=(-u QT_QPA_PLATFORMTHEME)
  if env -u MPV_HOME -u XCOMPOSEFILE "${qml_theme_unset[@]}" HOME="$qml_home" XDG_CONFIG_HOME="$qml_home/.config" \
       XDG_CACHE_HOME="$qml_home/.cache" XDG_DATA_HOME="$qml_home/.local/share" \
       XDG_STATE_HOME="$qml_home/.local/state" QT_QPA_PLATFORM=offscreen QT_FORCE_STDERR_LOGGING=1 \
       "$QT_BIN/qmltestrunner" -input "$ROOT/tests/Model.spec.qml" >"$qml_log" 2>&1; then
    # E1: this used to be `ok "qml spec ($(grep -c '^PASS' ...) passed)"` - the
    # count interpolated into a message, the grep's status discarded inside
    # the argument. A runner that exits 0 having executed ZERO test functions
    # printed `ok   qml spec (0 passed)` and the gate stayed green, while
    # CLAUDE.md and docs/QA-PLAYER.md cite the number as evidence.
    qml_passed=$(grep -c '^PASS' "$qml_log")
    if (( qml_passed < QML_SPEC_MIN )); then
      bad "qml spec ran $qml_passed test function(s), expected at least $QML_SPEC_MIN"
      cat "$qml_log"
    else
      ok "qml spec ($qml_passed passed)"
    fi
  else
    bad "qml spec"; cat "$qml_log"
  fi
else
  bad "qmltestrunner not found at $QT_BIN/qmltestrunner"
fi

step "scripts/qa-lib-test.sh (the harness predicates)"
# The tooling this project tests itself with is tested here. Every predicate
# is driven against the condition that used to make its check pass silently.
# Run with OMARCHY_IPTV_HARNESS_DIR UNSET (D-SINK-19 round 6, the round-5
# live lens's P3): the suite pins the DEFAULT transcript directory, and a
# gate started from a shell that exported the variable for a scenario run
# went red on that pin over a green tree. The suite sets the variable
# itself, per call, wherever it means to, and since round 7 the default pin
# unsets it inside its own subshell too (a bare run of the suite was still
# red, the round-6 live lens's P3); the `env -u` stays as belt and braces.
if env -u OMARCHY_IPTV_HARNESS_DIR bash "$ROOT/scripts/qa-lib-test.sh" >"$CHECK_TMP/qalib.log" 2>&1; then
  ok "harness predicates ($(grep -c '^PASS' "$CHECK_TMP/qalib.log") checks)"
  if [[ ${CHECK_VERBOSE:-0} == 1 ]]; then cat "$CHECK_TMP/qalib.log"; fi
else
  bad "harness predicates"; cat "$CHECK_TMP/qalib.log"
fi

step "scripts/qa-stub-mpv.py --self-test (the stub refuses like mpv)"
# M5-01: the player stub's seek semantics are measured facts (a seek below
# the floor answers success and moves nothing; a negative absolute target
# counts from the cache end; a loadfile restarts the timeline), and a stub
# more forgiving than mpv is the hazard rule 10 names. The cases live in the
# stub so they travel with it; the gate runs them so they cannot rot unseen.
if python3 -B "$ROOT/scripts/qa-stub-mpv.py" --self-test >"$CHECK_TMP/stub.log" 2>&1; then
  stub_n=$(grep -oE '^Ran [0-9]+ tests?' "$CHECK_TMP/stub.log" | grep -oE '[0-9]+' || echo 0)
  if (( stub_n >= STUB_TESTS_MIN )); then ok "player stub self-test ($stub_n cases)"
  else bad "player stub self-test ran $stub_n cases, floor $STUB_TESTS_MIN"; cat "$CHECK_TMP/stub.log"; fi
else
  bad "player stub self-test"; cat "$CHECK_TMP/stub.log"
fi

step "scripts/dev-harness/chno-entry-scenario.sh check-tree (M2-03 CN23)"
# The number-entry scenarios had no runner for a whole milestone, and nothing
# in this gate would have said so. The preflight half needs no display and no
# quickshell, so it runs here on every commit: if the four harness verbs or
# the seams they drive disappear, the gate goes red on this machine rather
# than on the display lane's, weeks later. It proves the code is present,
# never that it works - only the live half does that.
chno_log="$CHECK_TMP/chno-entry.log"
if bash "$ROOT/scripts/dev-harness/chno-entry-scenario.sh" check-tree >"$chno_log" 2>&1; then
  chno_checks=$(grep -c '^PASS' "$chno_log")
  if (( chno_checks < CHNO_ENTRY_MIN )); then
    bad "chno-entry preflight ran $chno_checks checks, expected at least $CHNO_ENTRY_MIN"
    cat "$chno_log"
  else
    ok "chno-entry preflight ($chno_checks checks)"
    if [[ ${CHECK_VERBOSE:-0} == 1 ]]; then cat "$chno_log"; fi
  fi
else
  bad "chno-entry preflight"; cat "$chno_log"
fi

step "scripts/dev-harness/chno-scenario.sh check-tree (M2-03, F-HARNESS-122)"
# The channel-number seams the live half of M2-03 drives: the service's index,
# its resolver and tuneByNumber, the IPC verb, status and nowPlaying handing
# the number to the model's reply, the bar's number, the manifest's three
# settings and the harness's two verbs. Like chno-entry's above it needs no
# display and no quickshell and proves the code present, never working; it
# is here because outside the gate one of its seams read stale for 24 days.
chno_pre_log="$CHECK_TMP/chno-scenario.log"
if bash "$ROOT/scripts/dev-harness/chno-scenario.sh" check-tree >"$chno_pre_log" 2>&1; then
  chno_pre_checks=$(grep -c '^PASS' "$chno_pre_log")
  if (( chno_pre_checks < CHNO_PREFLIGHT_MIN )); then
    bad "chno preflight ran $chno_pre_checks checks, expected at least $CHNO_PREFLIGHT_MIN"
    cat "$chno_pre_log"
  else
    ok "chno preflight ($chno_pre_checks checks)"
    if [[ ${CHECK_VERBOSE:-0} == 1 ]]; then cat "$chno_pre_log"; fi
  fi
else
  bad "chno preflight"; cat "$chno_pre_log"
fi

step "scripts/dev-harness/pip-scenario.sh check-tree (M2-05)"
# The same preflight discipline for picture in picture, and for a sharper
# reason: PiP is the first feature here whose correctness depends on how a
# program OUTSIDE the plugin answers, so the seams that must exist are
# scattered across Service.qml, the harness fake and the stub compositor.
# This half needs no display, no quickshell and no hyprctl -- it proves the
# code is present, never that it works. Only the live half does that.
#
# D-PIP-6: the live half stays out of this gate, deliberately. It starts a
# quickshell and a real player, and no check that runs on every commit may do
# that on somebody's desktop. What changed is that the live half can no
# longer fail in silence: it refuses to start on a machine that cannot run it
# and exits 77, and scripts/qa-lib-test.sh (the step above) asserts that
# refusal is wired in. The live half is the display lane's to run, by hand,
# and its result belongs in docs/QA-RESULTS.md like every other live pass.
pip_log="$CHECK_TMP/pip-scenario.log"
if bash "$ROOT/scripts/dev-harness/pip-scenario.sh" check-tree >"$pip_log" 2>&1; then
  pip_checks=$(grep -c '^PASS' "$pip_log")
  if (( pip_checks < PIP_PREFLIGHT_MIN )); then
    bad "pip preflight ran $pip_checks checks, expected at least $PIP_PREFLIGHT_MIN"
    cat "$pip_log"
  else
    ok "pip preflight ($pip_checks checks)"
    if [[ ${CHECK_VERBOSE:-0} == 1 ]]; then cat "$pip_log"; fi
  fi
else
  bad "pip preflight"; cat "$pip_log"
fi

step "scripts/dev-harness/id-rotate-scenario.sh check-tree (D-ID-3)"
# The fix for D-ID-3 lives in Service.qml, which no unit test can reach; the
# scenario's live half proved it at the sink headless under cage. Its
# check-tree half runs here so the three seams the fix depends on cannot be
# refactored away silently: the map per parsed list, the move at apply, the
# write gated on a move. Floor recipe in the scenario's footer.
ID_ROTATE_MIN=${ID_ROTATE_MIN:-14}
idrot_log=$CHECK_TMP/id-rotate.log
if "$ROOT/scripts/dev-harness/id-rotate-scenario.sh" check-tree >"$idrot_log" 2>&1; then
  idrot_n=$(grep -cE '^(PASS|ok) ' "$idrot_log" || true)
  if (( idrot_n < ID_ROTATE_MIN )); then cat "$idrot_log"; bad "id-rotate preflight ran $idrot_n checks, expected at least $ID_ROTATE_MIN"; else ok "id-rotate preflight ($idrot_n checks)"; fi
else
  cat "$idrot_log"; bad "id-rotate preflight"
fi

step "scripts/dev-harness/logo-scenario.sh check-tree (D-LOGO-11)"
# A provider logo's HEADER chose how much memory the shell allocated: 304
# bytes took the row slot's Image to 840 MB (the fifth maintainer finding,
# docs/QA-RESULTS.md 2026-10-09). The unit tests prove the parsers; this
# half observes the two sinks -- the helper as the subprocess the service
# runs, over an https provider the rig serves inside a network namespace of
# its own (`unshare -rn`), from an address that is public there and exists
# nowhere else (since 2026-10-29; a loopback provider is what DestinationPolicy
# now refuses, which the same run checks as its control), and the shell's
# Image as an offscreen
# probe under a 2.5 GB address-space rlimit (util-linux prlimit, on the qml
# process alone) -- so the gate goes red if the sweep, the refusal or the
# announcement stops happening, not only if a function changes its answer.
# It needs no network beyond its own namespace, no display, and it never decodes a
# bomb: on the fixed tree the helper withholds every one, and the 840 MB arm
# is `--baseline 159da94`, which a human runs.
#
# A machine without python3, openssl, prlimit or the qml runtime answers 77
# with the reason, and that is RED here unless LOGO_PREFLIGHT_SKIP_OK=1 is
# set in the environment. The first version printed the SKIP and went on to
# `all green`, so a machine with no qml runtime reported a green gate having
# observed neither sink; a scenario that measured nothing has proved nothing,
# and a gate that calls that green is the rule-14 shape. The reason prints
# either way, so the SKIP is never silent.
logo_log=$CHECK_TMP/logo-scenario.log
"$ROOT/scripts/dev-harness/logo-scenario.sh" check-tree >"$logo_log" 2>&1; logo_rc=$?
if (( logo_rc == 0 )); then
  logo_n=$(grep -c '^PASS' "$logo_log" || true)
  if (( logo_n < LOGO_PREFLIGHT_MIN )); then cat "$logo_log"; bad "logo preflight ran $logo_n checks, expected at least $LOGO_PREFLIGHT_MIN"; else ok "logo preflight ($logo_n checks)"; fi
elif (( logo_rc == 77 )); then
  logo_why=$(grep -a '^SKIP' "$logo_log" | head -1 | sed 's/^SKIP logo-scenario: //')
  if [[ ${LOGO_PREFLIGHT_SKIP_OK:-0} == 1 ]]; then
    printf 'SKIP logo preflight (LOGO_PREFLIGHT_SKIP_OK=1): %s\n' "$logo_why"
  else
    bad "logo preflight SKIPPED, which is not green: $logo_why (set LOGO_PREFLIGHT_SKIP_OK=1 to accept a gate that observed neither sink)"
  fi
else
  cat "$logo_log"; bad "logo preflight (exit $logo_rc)"
fi

step "scripts/dev-harness/clip-scenario.sh check-tree (D-CLIP-1)"
# An editable QtQuick TextInput subscribes to QClipboard::dataChanged, and
# on the released Qt 6.11.2 that slot reads the whole foreign offer -- 1 s
# per read, no byte limit, no deadline -- on the shell's main thread, at
# every clipboard change by any application while the form is open (the
# sixth maintainer finding, docs/QA-RESULTS.md 2026-10-11). The fix is
# `readOnly: true` on every form field, and `readOnly` is the one switch on
# that slot. This half re-measures the fact the fix rests on, on THIS
# machine, on every commit: the lead's three probes run inside a nested
# headless cage on a display of its own, a foreign producer there offers
# 25 MB of text/plain (DR-B1: a quarter of the live run's 100 MB, so the
# editable probe's transient stays under 100 MB on a machine short of
# memory; +58..+80 MB measured at 20 ms sampling, settling to +36 kept)
# with a virtual keyboard held on the seat (without one the compositor
# hands the selection to nobody and the measurement is vacuous), and the
# resident set is sampled from outside: the editable probe grows by the
# payload or more, the read-only probe and the no-field window by nothing.
# Nothing touches the user's session or clipboard; the nested display is
# read from cage's own child and refused if it names the live one. About
# 12 s idle since F-HARNESS-124's warm start (18 s on a cold page cache).
#
# A machine without cage, wl-copy, wl-paste, wtype, python3, node or the
# qml runtime answers 77 with the reason, and so does a cage that brings up
# no display: RED here unless CLIP_PREFLIGHT_SKIP_OK=1 is set, printing the
# reason either way, for the same reason as the logo step above -- a gate
# that measured nothing has proved nothing. A runtime directory cage cannot
# make its socket in is not that case: it answers 2 and is red whatever
# CLIP_PREFLIGHT_SKIP_OK says (F-HARNESS-104), because the cage it would have
# started aborts and posts a crash card on the owner's desktop.
clip_log=$CHECK_TMP/clip-scenario.log
"$ROOT/scripts/dev-harness/clip-scenario.sh" check-tree >"$clip_log" 2>&1; clip_rc=$?
if (( clip_rc == 0 )); then
  clip_n=$(grep -c '^PASS' "$clip_log" || true)
  if (( clip_n < CLIP_PREFLIGHT_MIN )); then cat "$clip_log"; bad "clip preflight ran $clip_n checks, expected at least $CLIP_PREFLIGHT_MIN"; else ok "clip preflight ($clip_n checks)"; fi
elif (( clip_rc == 77 )); then
  clip_why=$(grep -a '^SKIP' "$clip_log" | head -1 | sed 's/^SKIP clip-scenario: //')
  if [[ ${CLIP_PREFLIGHT_SKIP_OK:-0} == 1 ]]; then
    printf 'SKIP clip preflight (CLIP_PREFLIGHT_SKIP_OK=1): %s\n' "$clip_why"
  else
    bad "clip preflight SKIPPED, which is not green: $clip_why (set CLIP_PREFLIGHT_SKIP_OK=1 to accept a gate that observed no probe)"
  fi
else
  # F-HARNESS-104: a runtime directory cage cannot make its socket in is
  # refused before cage starts, with exit 2 -- never 77, so the SKIP_OK above
  # cannot accept it -- and one REFUSING line, which the red line carries.
  clip_why=$(grep -a -m 1 '^REFUSING' "$clip_log")
  cat "$clip_log"; bad "clip preflight (exit $clip_rc)${clip_why:+: $clip_why}"
fi

step "scripts/dev-harness/open-scenario.sh check-tree (R27f, D-PERF-1)"
open_log=$CHECK_TMP/open-scenario.log
"$ROOT/scripts/dev-harness/open-scenario.sh" check-tree >"$open_log" 2>&1; open_rc=$?
if (( open_rc == 0 )); then
  open_n=$(grep -c '^PASS' "$open_log" || true)
  if (( open_n < OPEN_PREFLIGHT_MIN )); then cat "$open_log"; bad "open preflight ran $open_n checks, expected at least $OPEN_PREFLIGHT_MIN"; else ok "open preflight ($open_n checks)"; fi
elif (( open_rc == 77 )); then
  bad "open preflight SKIPPED, which is not green: $(grep -a '^SKIP' "$open_log" | head -1)"
else
  cat "$open_log"; bad "open preflight (exit $open_rc)"
fi

step "scripts/dev-harness/key-scenario.sh check-tree (D-SINK-19 R6)"
# The harness's instrument for the active source -- `hostEntry`, which
# every sources-scenario.sh check about the one-write-behind host grades
# through -- hashed the entry's playlistUrl, which D-SINK-19 takes OFF the
# entry, so it read "" on both sides of the very tree it had to grade and
# the gate could not see that (the D-SINK-19 review's harness P2). The
# function now lives in scripts/dev-harness/harness-lib.js, which shell.qml
# imports and this step drives from node with the tree's own Model.js:
# `sourceKey` first, the URL hash second, named candidates only. No
# display, no quickshell, under a second. A machine without node or
# python3 answers 77, RED here unless KEY_PREFLIGHT_SKIP_OK=1 is set, for
# the same reason as the two steps above.
key_log=$CHECK_TMP/key-scenario.log
"$ROOT/scripts/dev-harness/key-scenario.sh" check-tree >"$key_log" 2>&1; key_rc=$?
if (( key_rc == 0 )); then
  key_n=$(grep -c '^PASS' "$key_log" || true)
  if (( key_n < KEY_PREFLIGHT_MIN )); then cat "$key_log"; bad "key preflight ran $key_n checks, expected at least $KEY_PREFLIGHT_MIN"; else ok "key preflight ($key_n checks)"; fi
elif (( key_rc == 77 )); then
  key_why=$(grep -a '^SKIP' "$key_log" | head -1 | sed 's/^SKIP key-scenario: //')
  if [[ ${KEY_PREFLIGHT_SKIP_OK:-0} == 1 ]]; then
    printf 'SKIP key preflight (KEY_PREFLIGHT_SKIP_OK=1): %s\n' "$key_why"
  else
    bad "key preflight SKIPPED, which is not green: $key_why (set KEY_PREFLIGHT_SKIP_OK=1 to accept a gate that drove no instrument)"
  fi
else
  cat "$key_log"; bad "key preflight (exit $key_rc)"
fi

step "scripts/dev-harness/relay-scenario.sh check-tree (D-SINK-102)"
# The player's destination checks judged the address the HELPER saw, and the
# player then followed a redirect, opened an HLS or DASH part on another
# host, or looked a name up again itself (the maintainer's finding on
# omacom/omarchy-plugin-marketplace#14290 against 0.19.1). The fix is a
# relay the helper runs as the player's parent and pins as its HTTP proxy,
# which judges every connection against the address it reaches. This step
# observes that at the sinks, on every commit: the shipping helper and a
# real mpv with --vo=null --ao=null and no display or session bus, inside a
# private network namespace of its own (`unshare -rn`, a dummy interface
# carrying 11.0.0.1 and 10.0.0.1, every address a literal, nothing looked
# up by name), its socket in a scratch runtime directory, never the
# owner's. A redirect, a variant, a segment, a key, an init section, a
# subtitle rendition and a DASH BaseURL into this machine or the LAN must
# reach a logging server that logs nothing, the controls on 11.0.0.1 must
# play, and the crash journal must not move. About two and a half minutes
# (2 min 24 s on 2026-12-11, with R26).
#
# A machine without python3, mpv, ffmpeg, ffprobe, openssl, unshare, ip or
# journalctl, or one that cannot make a network namespace with a dummy
# interface, answers 77 with the reason: RED here unless
# RELAY_SCENARIO_SKIP_OK=1 is set, printing the reason either way, for the
# logo step's reason -- a gate that measured nothing has proved nothing.
relay_log=$CHECK_TMP/relay-scenario.log
"$ROOT/scripts/dev-harness/relay-scenario.sh" check-tree >"$relay_log" 2>&1; relay_rc=$?
if (( relay_rc == 0 )); then
  relay_n=$(grep -c '^PASS' "$relay_log" || true)
  if (( relay_n < RELAY_SCENARIO_MIN )); then cat "$relay_log"; bad "relay scenario ran $relay_n checks, expected at least $RELAY_SCENARIO_MIN"; else ok "relay scenario ($relay_n checks)"; fi
elif (( relay_rc == 77 )); then
  relay_why=$(grep -a '^SKIP' "$relay_log" | head -1 | sed 's/^SKIP relay-scenario: //')
  if [[ ${RELAY_SCENARIO_SKIP_OK:-0} == 1 ]]; then
    printf 'SKIP relay scenario (RELAY_SCENARIO_SKIP_OK=1): %s\n' "$relay_why"
  else
    bad "relay scenario SKIPPED, which is not green: $relay_why (set RELAY_SCENARIO_SKIP_OK=1 to accept a gate that observed no relay)"
  fi
else
  cat "$relay_log"; bad "relay scenario (exit $relay_rc)"
fi

step "scripts/dev-harness/record-scenario.sh check-tree (M2-06)"
# The recording rig (docs/ARCHITECTURE-RECORDING.md 10.5) observes the
# keeper, the start and stop verbs and the player at the real mpv and at
# the stub, in a private namespace and a bwrap root; its live rows run
# for hours and are a lane's or the lead's. This preflight proves only that
# the rig can run here: every row has its function, the tools and encoders
# are present, and the namespace and root can be built. A machine that
# cannot answers 77 with the reason: RED here unless
# RECORD_PREFLIGHT_SKIP_OK=1 is set, for the logo step's reason -- a skipped
# rig is red unless the machine cannot run it (10.5).
record_log=$CHECK_TMP/record-scenario.log
"$ROOT/scripts/dev-harness/record-scenario.sh" check-tree >"$record_log" 2>&1; record_rc=$?
if (( record_rc == 0 )); then
  record_n=$(grep -c '^PASS' "$record_log" || true)
  if (( record_n < RECORD_PREFLIGHT_MIN )); then cat "$record_log"; bad "record preflight ran $record_n checks, expected at least $RECORD_PREFLIGHT_MIN"; else ok "record preflight ($record_n checks)"; fi
elif (( record_rc == 77 )); then
  record_why=$(grep -a '^SKIP' "$record_log" | head -1 | sed 's/^SKIP record-scenario: //')
  # CR-13 (J1110): a part of the rig that is missing is red whatever
  # RECORD_PREFLIGHT_SKIP_OK says; only a machine that lacks a tool skips.
  record_missing=""
  for record_part in tests/record_rig.py scripts/qa-stub-mpv.py bin/omarchy-iptv; do
    [[ -f $ROOT/$record_part ]] || record_missing+=" $record_part"
  done
  if [[ -n $record_missing ]]; then
    bad "record preflight SKIPPED with a part of the rig missing:$record_missing"
  elif [[ ${RECORD_PREFLIGHT_SKIP_OK:-0} == 1 ]]; then
    printf 'SKIP record preflight (RECORD_PREFLIGHT_SKIP_OK=1): %s\n' "$record_why"
  else
    bad "record preflight SKIPPED, which is not green: $record_why (set RECORD_PREFLIGHT_SKIP_OK=1 to accept a gate that built no rig)"
  fi
else
  cat "$record_log"; bad "record preflight (exit $record_rc)"
fi

step "ascii check (code files)"
gate_ascii_scan

step "control-byte check (source files, .qml included)"
# M2-03 integration. A raw NUL in tests/Model.test.js and tests/Model.spec.qml
# made grep treat both as BINARY and skip them silently: `grep -c chno
# tests/Model.test.js` answered 0 for a file with 34 of them. The whole
# integration criterion for this milestone is "a grep for the stand-in markers
# returns nothing", and that proof was unsound while a tracked source file was
# invisible to grep. Escapes carry the same bytes into the string and stay
# greppable.
#
# This is NOT the ASCII check and does not overlap it: it covers .qml too
# (where rule 8 deliberately allows non-ASCII glyphs) and it looks only for C0
# controls other than tab/newline/CR, plus DEL.
gate_control_scan

step "a11y fidelity guard (scripts under tests/a11y)"
# These 32 cases landed and the gate could not see them: `unittest discover -s
# tests` does not recurse into tests/a11y because it is not a package, so the
# suite count stayed at exactly what it was before they existed. A test nobody
# runs is the same as no test, and this project has now hit that four times.
#
# PO ruling: the FIDELITY half goes in the gate, the AT-SPI half does not.
# Decision 9 kept the harness out of check.sh for two stated reasons, a
# deliberately red baseline and a first hard dependency on a live graphical
# session. Neither reaches this file: it is pure text, needs no display, no
# D-Bus and no Qt, runs in about 7 seconds and is green on shipping code. The
# guard's own proof must not be allowed to rot unnoticed.
a11y_log=$CHECK_TMP/a11y.log
if (cd "$ROOT" && python3 -m unittest discover -s tests/a11y) >"$a11y_log" 2>&1; then
  a11y_tests=$(grep -oP '^Ran \K[0-9]+' "$a11y_log" | tail -1)
  if [[ -z $a11y_tests ]]; then
    bad "a11y fidelity printed no test count at all"
  elif (( a11y_tests < A11Y_TESTS_MIN )); then
    bad "a11y fidelity ran $a11y_tests tests, expected at least $A11Y_TESTS_MIN"
  else
    ok "a11y fidelity ($a11y_tests tests)"
  fi
else
  cat "$a11y_log"; bad "a11y fidelity"
fi

step "defect ledger (every filed defect has a row on the board)"
# Defects are filed in prose by whichever lane found them, and docs/STATUS.md
# carries the table that is supposed to be the single view of what is
# outstanding. Nothing joined the two, so ids drifted off the board and the
# board looked clean -- CLAUDE.md's named pattern, two things joined by a NAME
# rather than by a call. A QA lane filed F-CHNO-4 against exactly this once
# already; 32 more ids went missing afterwards, including a P2 that had been a
# release gate. This makes the join a call.
ledger_log=$CHECK_TMP/ledger.log
if python3 "$ROOT/scripts/check-defect-ledger.py" >"$ledger_log" 2>&1; then
  ok "$(head -1 "$ledger_log")"
else
  cat "$ledger_log"; bad "defect ledger"
fi

step "board staleness (no row says open where a commit of ours says closed)"
# The ledger step above proves the board and the write-ups agree that an id
# EXISTS. It does not prove they agree about anything else, and on 2026-10-03
# five of the nine rows reading `open` were already fixed in the code
# (F-BOARD-1) -- one of them for a day after the commit whose own subject is
# "Close F-SINK-10 at the sink", three for a week after the commit that says
# "the D-SAVE-6 repair" in its own body. The gate was green throughout.
#
# This step never decides whether a defect is fixed. It refuses a tree in
# which a commit message of ours and a board row contradict each other, and
# either half can be made true. Measured over all 523 commits to 64fa114: 47
# red commits of the 486 that carry a board (9.7%), five ids ever flagged,
# four of them truly stale and one a repair in flight for four commits. A row
# whose state cell says anything more than the bare word `open` is exempt, so
# a repair that is mid-wave is recorded rather than refused. The --report mode
# adds document prose and the board's own cross-row claims, which reach the
# fifth stale row of 2026-10-03 at the cost of four more false alarms, and is
# deliberately not in the gate.
staleness_log=$CHECK_TMP/board-staleness.log
if python3 "$ROOT/scripts/check-board-staleness.py" >"$staleness_log" 2>&1; then
  ok "$(head -1 "$staleness_log")"
else
  cat "$staleness_log"; bad "board staleness"
fi

step "marketplace capability scan (developer messages stay messages)"
# The Omarchy marketplace runs a deterministic security scan over every
# submitted commit and rescans on listing updates. It parses this
# repository's shell-like files into command sequences and cannot tell a
# quoted message from an executed line. Two message strings in developer
# tooling -- one in THIS file, one in scripts/qa-player-scenarios.sh -- were
# therefore reported as capabilities this plugin does not have, and any
# capability at all moves the listing from passed to review-required.
#
# Both sites were reworded in f2d1dbf and both carry a comment saying why the
# phrasing is load-bearing. A comment is a NAME, not a call (CLAUDE.md rule
# 13), and nothing verified it: the next edit that writes an install line or
# an elevation verb into a log message would drop the listing back to manual
# review on the following scan, with nobody connecting the two. This is the
# call. It respects the real scan surface, so the docs/ prose that discusses
# these subjects on purpose stays out of it.
marketplace_log=$CHECK_TMP/marketplace.log
if python3 "$ROOT/scripts/check-marketplace-capabilities.py" \
     --root "$ROOT" --min-files "$MARKETPLACE_FILES_MIN" >"$marketplace_log" 2>&1; then
  ok "$(head -1 "$marketplace_log")"
else
  cat "$marketplace_log"; bad "marketplace capability scan"
fi

printf '\n'
step "release allowlist (what main ships is exactly what is needed)"
# main is the install artifact, exported from dev by scripts/release.py from
# an explicit allowlist. This proves the list is whole before anything is cut:
# every runtime import and manifest entry point is on it, the README names
# nothing off it, and no agent-instruction file is on it. Found the hard way:
# CLAUDE.md shipped into every user's plugin directory (marketplace #7374).
release_log=$CHECK_TMP/release.log
if python3 "$ROOT/scripts/release.py" check >"$release_log" 2>&1; then
  ok "$(head -1 "$release_log")"
else
  cat "$release_log"; bad "release allowlist"
fi

step "text format guard (every shipped Text says how it renders)"
# D-TEXT-1, found by a marketplace reviewer against shipped 2d3cee3: the
# logo-wall caption bound a provider's channel name to a Text with no
# textFormat, so Qt's AutoText default rendered the name as markup, and an
# <img src="http://..."> in a name made the shell process fetch it at
# creation, visible or not. PlainText is the only stop (measured; StyledText
# and RichText fetch too). The acceptance row for this was graded by a grep
# for StyledText|RichText, which cannot see a line nobody wrote (F-TEXT-2),
# so this is the call that replaces it: every Text block in every shipped
# .qml, found by a brace-aware scan, must declare Text.PlainText -- or
# Text.StyledText with a "// MARKUP-EXCEPTION: <reason>" comment directly
# above it, which today is the footer hint line and nothing else. The file
# list comes from the release allowlist, so a new shipped .qml is covered the
# day it ships.
textfmt_log=$CHECK_TMP/text-format.log
if python3 "$ROOT/scripts/check-text-format.py" >"$textfmt_log" 2>&1; then
  textfmt_n=$(grep -oE '^text format guard: [0-9]+ Text block' "$textfmt_log" | head -1 | grep -oE '[0-9]+')
  if [[ -z $textfmt_n ]]; then
    cat "$textfmt_log"; bad "text format guard printed no Text block count at all"
  elif (( textfmt_n < TEXT_BLOCKS_MIN )); then
    cat "$textfmt_log"; bad "text format guard checked $textfmt_n Text block(s), expected at least $TEXT_BLOCKS_MIN"
  else
    ok "text format guard ($textfmt_n Text blocks checked)"
  fi
else
  cat "$textfmt_log"; bad "text format guard"
fi

step "theme name guard (no shipped QML names a host-kit name a Qt module shadows)"
# D-HOST-9 (2026-11-01): Qt 6.12's QtQuick exports a C++ singleton `Color`,
# and the engine searches imported C++ types before the host's composite
# singletons whatever the import order (QTBUG-151278), so the guide drew the
# theme only because Omarchy's quickshell rewrites a plugin's `import QtQuick`
# to 6.11 behind a pragma its packager calls temporary. qmllint resolves the
# name the other way and never said so. This reads every shipped .qml as
# source and refuses an unqualified qs.Commons / qs.Ui name that any module
# the file imports also exports, from the installed qmltypes and qmldir
# files, so a Qt or Quickshell update that adds one is red at once.
themenames_log=$CHECK_TMP/theme-names.log
if python3 "$ROOT/scripts/check-theme-names.py" --root "$ROOT" --host "$SHELL_DIR" --qml-dir "$QML_IMPORTS" >"$themenames_log" 2>&1; then
  themenames_n=$(grep -oE '^theme name guard: [0-9]+ unqualified' "$themenames_log" | head -1 | grep -oE '[0-9]+')
  if [[ -z $themenames_n ]]; then
    cat "$themenames_log"; bad "theme name guard printed no use count at all"
  elif (( themenames_n < THEME_NAME_USES_MIN )); then
    cat "$themenames_log"; bad "theme name guard judged $themenames_n use(s), expected at least $THEME_NAME_USES_MIN"
  else
    ok "theme name guard ($themenames_n unqualified host-kit uses, none shadowed)"
  fi
else
  cat "$themenames_log"; bad "theme name guard"
fi

# F-HARNESS-89 (2026-11-14): the dev harness's own root is not shipped, so the
# run above never read it, and its bare `Color` handed the plugin's bar no
# theme colour on Qt 6.12. Judged by name, by the same guard.
harnessnames_log=$CHECK_TMP/theme-names-harness.log
if python3 "$ROOT/scripts/check-theme-names.py" --root "$ROOT" --host "$SHELL_DIR" --qml-dir "$QML_IMPORTS" \
     "$ROOT/scripts/dev-harness/shell.qml" >"$harnessnames_log" 2>&1 \
   && grep -qE '^theme name guard: [1-9][0-9]* unqualified host-kit use\(s\) in 1 file\(s\)' "$harnessnames_log"; then
  ok "theme name guard, the dev harness root (none shadowed)"
else
  cat "$harnessnames_log"; bad "theme name guard, the dev harness root"
fi

step "colour literal guard (no shipped QML writes a colour as a literal without saying why)"
# F-GATE-17 (2026-11-16): constraint 1's other half. A hex colour, "white",
# "black", an SVG colour name where the code says colour, or a Qt.rgba of
# numbers needs a CONVENTION-EXCEPTION comment; until this step the rule was
# graded by a grep in docs/QA.md that nobody ran. "transparent" is counted
# and allowed (no paint is not a colour a theme supplies), and the count is
# the floor: a scanner that stopped seeing literals would pass anything.
colourlit_log=$CHECK_TMP/colour-literals.log
if python3 "$ROOT/scripts/check-color-literals.py" --root "$ROOT" >"$colourlit_log" 2>&1; then
  colourlit_n=$(grep -oE '^colour literal guard: [0-9]+ colour literal' "$colourlit_log" | head -1 | grep -oE '[0-9]+')
  if [[ -z $colourlit_n ]]; then
    cat "$colourlit_log"; bad "colour literal guard printed no count at all"
  elif (( colourlit_n < COLOUR_LITERALS_MIN )); then
    cat "$colourlit_log"; bad "colour literal guard read $colourlit_n literal(s), expected at least $COLOUR_LITERALS_MIN"
  else
    ok "colour literal guard ($colourlit_n colour literals read, none unexcused)"
  fi
else
  cat "$colourlit_log"; bad "colour literal guard"
fi

step "qt revision guard (no shipped QML uses a type or member the host's load patch hides)"
# D-HOST-10 (2026-11-19): Omarchy's quickshell rewrites a plugin's
# `import QtQuick` to 6.11 while qmllint, the dev harness, the a11y trees and
# every plain qml run here load the same file at the installed Qt's newest,
# so a type or member Qt added in between loads in every check above and
# fails to load on the host (`Item { mutabilityGroup: 0 }`, measured by
# rc-host9). This reads the rewrite out of the installed quickshell and the
# difference out of the installed type files, and refuses a use. A
# quickshell with no rewrite is green and says so: the host then loads what
# the gate loads.
qtrev_log=$CHECK_TMP/qt-revisions.log
if python3 "$ROOT/scripts/check-qt-revisions.py" --root "$ROOT" --qml-dir "$QML_IMPORTS" >"$qtrev_log" 2>&1; then
  if grep -qE '^qt revision guard: [1-9][0-9]* file\(s\), [1-9][0-9]* read as the host.s rewrite pins them' "$qtrev_log"; then
    ok "qt revision guard ($(sed -n 's/^qt revision guard: //p' "$qtrev_log" | head -1))"
  elif grep -qE '^qt revision guard: .* carries no QtQuick import rewrite' "$qtrev_log"; then
    ok "qt revision guard (the installed quickshell carries no import rewrite: nothing to judge)"
  else
    cat "$qtrev_log"; bad "qt revision guard printed neither of its two summaries"
  fi
else
  cat "$qtrev_log"; bad "qt revision guard"
fi

step "metric literal guard (no shipped QML binds a metric to a number without saying why)"
# F-GATE-24 (2026-11-19): constraint 1's last half. A pixel size, a corner
# radius, a gap, a margin or a border width bound to a number -- alone, or
# added to the theme's value -- needs a CONVENTION-EXCEPTION comment; until
# this step nothing looked. A number inside a `Style.` call, a factor, one
# side of a comparison and zero are not metrics. The count is the floor: a
# scanner that stopped seeing bindings would pass anything.
metriclit_log=$CHECK_TMP/metric-literals.log
if python3 "$ROOT/scripts/check-metric-literals.py" --root "$ROOT" >"$metriclit_log" 2>&1; then
  metriclit_n=$(grep -oE '^metric literal guard: [0-9]+ metric binding' "$metriclit_log" | head -1 | grep -oE '[0-9]+')
  if [[ -z $metriclit_n ]]; then
    cat "$metriclit_log"; bad "metric literal guard printed no count at all"
  elif (( metriclit_n < METRIC_BINDINGS_MIN )); then
    cat "$metriclit_log"; bad "metric literal guard read $metriclit_n binding(s), expected at least $METRIC_BINDINGS_MIN"
  else
    ok "metric literal guard ($metriclit_n metric bindings read, none hardcoded without a reason)"
  fi
else
  cat "$metriclit_log"; bad "metric literal guard"
fi

step "helper regex guard (every helper regex has a reviewed cost)"
# R30g, D-EPG-8 (2026-10-21): a pattern quadratic in a whitespace run read
# guide display-names nobody capped, a month after F-SINK-11 fixed the same
# shape in the URL redactor only. A review one pattern at a time is the one
# rule 15 forbids, so the review is a table the gate holds every pattern to:
# a new or changed pattern is unreviewed and red; an `open` verdict is
# printed on every run and is the board's business, not the gate's.
regex_log=$CHECK_TMP/helper-regex.log
if python3 "$ROOT/scripts/check-helper-regex.py" >"$regex_log" 2>&1; then
  regex_n=$(grep -oE '^helper regex guard: [0-9]+ regex call' "$regex_log" | head -1 | grep -oE '[0-9]+')
  if [[ -z $regex_n ]]; then
    cat "$regex_log"; bad "helper regex guard printed no call count at all"
  elif (( regex_n < HELPER_REGEX_SITES_MIN )); then
    cat "$regex_log"; bad "helper regex guard found $regex_n regex call(s), expected at least $HELPER_REGEX_SITES_MIN"
  else
    grep -E '^helper regex guard: OPEN' "$regex_log" || true
    ok "helper regex guard ($regex_n regex calls reviewed)"
  fi
else
  cat "$regex_log"; bad "helper regex guard"
fi

step "trim shape guard (no quadratic trailing trim, no trimEnd)"
# D-PERF-3, ruling R30g: `/\s+$/` and `/^\s+|\s+$/g` were the model's trims of
# provider text -- the whole channels.json, every name, every group on every
# browse pass -- and an unanchored `\s+$` is quadratic in a whitespace run.
# Their replacements are trim() and Model.trimEndSpace / trimEdgeSpace, never
# trimEnd or trimStart, which Qt 6.11.2's V4 does not have (node does). A
# guard against those two known-bad shapes, not an acceptance criterion: the
# equivalences and the V4 probe (tests/test_proto_v4.py) are what show it.
trim_log=$CHECK_TMP/trim-shapes.log
if python3 "$ROOT/scripts/check-trim-shapes.py" >"$trim_log" 2>&1; then
  trim_n=$(grep -oE '^trim shape guard: [0-9]+ file' "$trim_log" | head -1 | grep -oE '[0-9]+')
  if [[ -z $trim_n ]]; then
    cat "$trim_log"; bad "trim shape guard printed no file count at all"
  elif (( trim_n < TRIM_GUARD_FILES_MIN )); then
    cat "$trim_log"; bad "trim shape guard read $trim_n file(s), expected at least $TRIM_GUARD_FILES_MIN"
  else
    ok "$(tail -1 "$trim_log")"
  fi
else
  cat "$trim_log"; bad "trim shape guard"
fi

step "model regex guard (no two adjacent unbounded runs over overlapping classes)"
# D-PERF-11, R32a'' round 5 (2026-10-22): maskUrl's `([^\/?#]*)([^?#]*)` was
# two adjacent unbounded runs over overlapping classes, quadratic when the
# tail failed, and two hand reviews of every regex in model/** cleared it;
# lane H2's helper guard grades that shape by structure, and this is the same
# grader (imported, not copied) over the model and the shipped QML. A guard
# against one known-bad shape, not an acceptance criterion.
model_regex_log=$CHECK_TMP/model-regex.log
if python3 "$ROOT/scripts/check-model-regex.py" >"$model_regex_log" 2>&1; then
  model_regex_n=$(grep -oE '^model regex guard: [0-9]+ file\(s\), [0-9]+ regex literal' "$model_regex_log" | head -1 | grep -oE '[0-9]+ regex' | grep -oE '[0-9]+')
  if [[ -z $model_regex_n ]]; then
    cat "$model_regex_log"; bad "model regex guard printed no literal count at all"
  elif (( model_regex_n < MODEL_REGEX_LITERALS_MIN )); then
    cat "$model_regex_log"; bad "model regex guard read $model_regex_n regex literal(s), expected at least $MODEL_REGEX_LITERALS_MIN"
  else
    ok "$(tail -1 "$model_regex_log")"
  fi
else
  cat "$model_regex_log"; bad "model regex guard"
fi

step "README notice join (every quoted notice is a shipped string)"
# F-HARNESS-35 (2026-10-24). README.md quotes the plugin's notices in
# backticks and nothing joined a quotation to the model, the QML or the
# helper that composes it, so a copy change left the README quoting text the
# plugin no longer shows with nothing red (rule 13's shape). Every quote is
# a shipped literal, a named composer's output with the real constants
# (Model.sourceErrorMessage through node, so `(50)` is MAX_SOURCES), or an
# elided prefix of one; key chords and commands are skipped BY NAME on the
# log. Seen red on a9d20f9: README.md:767 and :776 quoted the two warning
# prefixes without the ellipsis the plugin always completes them with.
notices_log=$CHECK_TMP/readme-notices.log
if python3 "$ROOT/scripts/check-readme-notices.py" >"$notices_log" 2>&1; then
  notices_n=$(grep -oE '^readme notices: [0-9]+ quote\(s\) in [0-9]+ file\(s\), [0-9]+ joined' "$notices_log" | head -1 | grep -oE '[0-9]+ joined' | grep -oE '[0-9]+')
  if [[ -z $notices_n ]]; then
    cat "$notices_log"; bad "README notice join printed no joined count at all"
  elif (( notices_n < README_NOTICES_MIN )); then
    cat "$notices_log"; bad "README notice join joined $notices_n notice(s), expected at least $README_NOTICES_MIN"
  else
    ok "$(tail -1 "$notices_log")"
  fi
else
  cat "$notices_log"; bad "README notice join"
fi

step "SR ruling register (every cited SRn has a row, every row is cited)"
# F-M3-20 (2026-10-24). The Sources rulings are `| SRn |` rows in
# docs/ARCHITECTURE-SOURCES.md and the tracked files cite them by id, a
# join made by a name and verified by nobody -- one register along from
# the defect ids the ledger check pins. A cited id with no row, a row
# cited nowhere outside the register's table and an id with two rows are
# red; a row whose text says overturned/withdrawn/superseded is printed
# with its citation count, because an overturned ruling stays cited as
# history on purpose. Seen red on a9d20f9: the rows at
# ARCHITECTURE-SOURCES.md:1761, :1763 and :1776 were cited nowhere outside
# the register. Their ids are deliberately not written here: this file is
# in the corpus the checker scans, and the first version of this comment
# wrote them, which made the comment the citation that kept its own red
# proof green (P23 recheck). The rule is exactly as narrow as the checker's
# docstring states it: THIS step's comment, scripts/check-sr-register.py and
# tests/test_check_sr_register.py write no register id (the test composes
# its ids; this comment names line numbers), and that test pins those three
# files and no others. Every other tracked file's literal id is a citation
# the checker counts and verifies -- a scenario or a test that cites a
# ruling IS the join it exists to check (88 of the 388 citations on the
# P23 tree live under scripts/ and tests/).
sr_log=$CHECK_TMP/sr-register.log
if python3 "$ROOT/scripts/check-sr-register.py" >"$sr_log" 2>&1; then
  sr_n=$(grep -oE '^sr register: [0-9]+ rows' "$sr_log" | head -1 | grep -oE '[0-9]+')
  if [[ -z $sr_n ]]; then
    cat "$sr_log"; bad "SR ruling register printed no row count at all"
  elif (( sr_n < SR_REGISTER_ROWS_MIN )); then
    cat "$sr_log"; bad "SR ruling register read $sr_n row(s), expected at least $SR_REGISTER_ROWS_MIN"
  else
    ok "$(tail -1 "$sr_log")"
  fi
else
  cat "$sr_log"; bad "SR ruling register"
fi

step "double-encoding guard (no UTF-8 read as one byte per character and written again)"
# D-DOC-28 (2026-10-28). docs/UX.md held every Nerd Font glyph as the UTF-8
# of its four bytes read as Latin-1 -- four characters, two of them
# invisible C1 controls -- from one commit on 2026-09-13 (acd1723), and the
# damage spread by copy: a new row copies its neighbour's glyph cell, so 57
# sequences became 64 on 50 lines with every gate green, because no gate
# read for it. The guard walks every run of characters that a Latin-1 or a
# Windows-1252 reading gives one byte each for a strict UTF-8 sequence, and
# flags one of three or four bytes, or of two with an A-circumflex or
# A-tilde lead, a C1 control in it, a Windows-1252 character that ends no
# word, or another two-byte sequence right beside it. What a word's end
# looks like is legitimate text and is counted as rejected, never flagged
# (F-GATE-13, 2026-11-19): a Latin-1 letter alone before a symbol, a
# no-break space or a closing mark, and a lower-case accented letter before
# two closing marks. `--repair FILE` undoes a flagged sequence and nothing else, and
# refuses to write unless the reverse at the same places is the original.
# Seen red on da0000d: 64 problems, all docs/UX.md, on 50 lines.
dbl_log=$CHECK_TMP/double-encoding.log
if python3 -I "$ROOT/scripts/check-double-encoding.py" --root "$ROOT" >"$dbl_log" 2>&1; then
  dbl_n=$(grep -oE '^double-encoding guard: [0-9]+ file\(s\) read' "$dbl_log" | head -1 | grep -oE '[0-9]+')
  if [[ -z $dbl_n ]]; then
    cat "$dbl_log"; bad "double-encoding guard printed no file count at all"
  elif (( dbl_n < DOUBLE_ENCODING_FILES_MIN )); then
    cat "$dbl_log"; bad "double-encoding guard read $dbl_n file(s), expected at least $DOUBLE_ENCODING_FILES_MIN"
  else
    ok "$(tail -1 "$dbl_log")"
  fi
else
  cat "$dbl_log"; bad "double-encoding guard"
fi

step "mpv option guard (every mpv option, every FFmpeg TLS key and every key a demuxer map reaches is a decision)"
# D-SINK-43..46 (owner, 2026-10-29: pin + classify, not a strict allowlist).
# The reserved list was a list of the options someone had thought about, and
# the 2026-10-29 review found eight it had not (demuxer-lavf-o for HLS,
# input-commands, an alias of a reserved name, the watch history, unsafe
# playlists, the auto-profiles, two OSD messages, the select menu). Every
# option the installed mpv offers is now classified in one fixture that both
# mirrors' reserved set and the trailing pin block are pinned to by the unit
# tests; this step holds that fixture against the mpv and the FFmpeg that are
# actually installed, so an option nobody classified is red. mpv runs
# windowless with --no-config in a temporary HOME. No mpv answers 77, which is
# RED unless MPV_OPTIONS_SKIP_OK=1 (the LOGO_PREFLIGHT_SKIP_OK shape).
# Seen red on a fixture with --load-select deleted, with FFmpeg's verifyhost
# deleted, and with the --watch-later-directory alias classified allowed.
# F-GATE-37 (2026-12-11, the lead's call E1): it also reads `ffmpeg -h full`'s
# format, I/O and URL contexts, `-h protocol=X` for every protocol on the
# helper's lists and `-h demuxer=X` for every format on its format list, and
# is red on a key the fixture does not classify, a key it classifies that the
# listing no longer prints, a refused key no word of the token filter
# catches, and a removed key the read-back does not remove.
mpvopt_log=$CHECK_TMP/mpv-options.log
python3 -I "$ROOT/scripts/check-mpv-options.py" >"$mpvopt_log" 2>&1; mpvopt_rc=$?
if (( mpvopt_rc == 0 )); then
  mpvopt_n=$(grep -oE '^mpv option guard: [0-9]+ options classified' "$mpvopt_log" | head -1 | grep -oE '[0-9]+')
  if [[ -z $mpvopt_n ]]; then
    cat "$mpvopt_log"; bad "mpv option guard printed no option count at all"
  elif (( mpvopt_n < MPV_OPTIONS_MIN )); then
    cat "$mpvopt_log"; bad "mpv option guard classified $mpvopt_n option(s), expected at least $MPV_OPTIONS_MIN"
  elif ! grep -q 'ffmpeg not installed' "$mpvopt_log" \
      && ! (( $(grep -oE '[0-9]+ FFmpeg keys a demuxer map reaches' "$mpvopt_log" | head -1 | grep -oE '^[0-9]+' || echo 0) >= FFMPEG_KEYS_MIN )); then
    cat "$mpvopt_log"; bad "mpv option guard counted fewer FFmpeg keys a demuxer map reaches than $FFMPEG_KEYS_MIN, or printed no count"
  else
    grep -E '^NOTE' "$mpvopt_log" || true
    ok "$(tail -1 "$mpvopt_log")"
  fi
elif (( mpvopt_rc == 77 )); then
  if [[ ${MPV_OPTIONS_SKIP_OK:-0} == 1 ]]; then
    printf 'SKIP mpv option guard (MPV_OPTIONS_SKIP_OK=1): no mpv on PATH\n'
  else
    bad "mpv option guard SKIPPED, which is not green: no mpv on PATH (set MPV_OPTIONS_SKIP_OK=1 to accept a gate that classified nothing)"
  fi
else
  cat "$mpvopt_log"; bad "mpv option guard"
fi

step "delimiter look-alike guard (the letters and the symbols drawn as a delimiter are what the system ICU says)"
# D-SINK-142 and D-SINK-140 (2026-12-20, the look-alike round; the lead's call
# J250 under the owner's standing authority of 2026-11-09). Which code point
# looks like `/`, `?` or `:` is UTS #39's confusables skeleton, data neither
# the shell's engine nor the helper's runtime carries, so both mirrors hold
# literal tables (the host rule's and the label fold's) and the slash list,
# and the unit tests hold both to tests/fixtures/delimiter-alikes.json. This step
# sweeps every code point through the system ICU (in a child, under gdb, so a
# fault there posts no crash card) and is red when a table it derives differs
# from the fixture, when a letter's skeleton holds a host delimiter beside
# other text (`near`), or when the skeletons it reads differ from
# tests/fixtures/icu-skeletons.json: a re-measure request, printed in the
# fixture's form. A new ICU that changes nothing is a NOTE. No gdb, no
# timeout or no ICU answers 77, which is RED unless
# DELIMITER_ALIKES_SKIP_OK=1 (the MPV_OPTIONS_SKIP_OK shape). Seen red on a
# fixture less U+4E3F, with a class letter whose skeleton is `/x`, and with a
# changed label entry (tests/test_delimiter_alikes_guard.py); and, since J262
# (2026-12-20), through a stand-in gdb on a sweep that faulted after writing
# its file, one that left no file, a truncated one or one not marked
# complete, and a line of the child's own that holds gdb's phrase, and on a
# copied fixture with labelNear, a left-out reason, a delimiter set or the
# interest set changed.
alikes_log=$CHECK_TMP/delimiter-alikes.log
python3 -I "$ROOT/scripts/check-delimiter-alikes.py" >"$alikes_log" 2>&1; alikes_rc=$?
if (( alikes_rc == 0 )); then
  if ! grep -qE '^delimiter look-alike guard: [0-9]+ host, ' "$alikes_log"; then
    cat "$alikes_log"; bad "delimiter look-alike guard printed no table counts at all"
  else
    grep -E '^NOTE' "$alikes_log" || true
    ok "$(tail -1 "$alikes_log")"
  fi
elif (( alikes_rc == 77 )); then
  if [[ ${DELIMITER_ALIKES_SKIP_OK:-0} == 1 ]]; then
    printf 'SKIP delimiter look-alike guard (DELIMITER_ALIKES_SKIP_OK=1): %s\n' "$(tail -1 "$alikes_log")"
  else
    cat "$alikes_log"
    bad "delimiter look-alike guard SKIPPED, which is not green (set DELIMITER_ALIKES_SKIP_OK=1 to accept a gate that checked no table)"
  fi
else
  cat "$alikes_log"; bad "delimiter look-alike guard"
fi

if (( fail )); then echo "check.sh: FAILED"; exit 1; fi
echo "check.sh: all green"
