# Omarchy IPTV

A native Omarchy shell plugin: a keyboard-first live TV guide with EPG,
favorites, source management, and mpv playback. One plugin id,
`io.github.rmcdavid.iptv`, with three kinds: `bar-widget`, `overlay`,
`service`. It runs inside the single long-running `omarchy-shell`
Quickshell process. Released through v0.23.0 (2026-12-26: a login whose colon, at sign
or slashes are written as an escape or as a look-alike character is withheld wherever a
channel name, a group, a guide title or a message is shown (the free-text round, D-SINK-137),
a host name holds, beyond ASCII, only letters, marks and digits (D-SINK-136), the guide's
opening `Your saved source needs repair` form fixes the saved source in place (D-SRC-87), and
the logo consent dialog no longer stalls the guide while it counts (D-LOGO-28); `main`
5b66fa52, the GitHub Release marked Latest, `[Verify]` #19824 filed the same day, on the
owner's word).
Before it, v0.22.1 (2026-12-13: D-SRC-78, the marketplace
maintainer's finding on #18100 against 0.22.0 -- a saved source, or a saved EPG address,
that a validator refuses is kept for repair or explicit removal, never fetched,
where 0.22.0 erased it at the next save, and every network refusal stands -- with the
keep18100 round's fixed rows and D-SINK-126, a loopback playlist's port held with its
transport; `main` bd048cd9, the GitHub Release marked Latest, `[Verify]` #18219 filed the
same day, and a reply on #18100 naming it, on the owner's word).
Before it, v0.22.0 (2026-12-12: the host round for Omarchy
4.6.0, Qt 6.12.1, mpv 0.42.0 and FFmpeg n9.1 -- D-SINK-120 to -125, D-HOST-19 and
D-HOST-20, and `rtp://` playing again on mpv 0.42, D-HOST-23 and D-HOST-24 -- with
D-SINK-129, D-PLY-48's footer line for an ignored `mpvArgs` option, the look round's
Stop and restart orders (D-PLY-86, -88, -92 to -94, -96 and -97) and the hidden views
of D-A11Y-13, -16 and -17; `main` 10d78e8, the GitHub Release marked Latest and `[Verify]` #18100 filed the
same day, on the owner's word).
Before it, v0.21.0 (2026-12-02: D-REL-16's build stamps, which
say `Updated` or `Loaded mid-update`, the service's code-behinds (D-REL-14), and the
restart races D-PLY-28, D-PLY-80 and its follow-ons, D5 met; `main` ba9306b, the GitHub
Release marked Latest, `[Verify]` #16628 filed the same day, and a reply on #15671 naming
it, on the owner's word).
Before it, v0.20.0 (2026-11-22: D-SINK-102 and D-SINK-103, the
marketplace maintainer's two findings on #14290, #13611 and #12636 against 0.19.1 -- the
player's http, https and rtmps connections go through the plugin's relay, and state.json is
made private before every save; `main` 1321aff, the GitHub Release marked Latest,
`[Verify]` #15671 filed the same day, and replies on #14290, #13611 and #12636 naming it,
on the owner's word). Before it, v0.19.1 (2026-11-13:
D-SINK-101, the marketplace maintainer's finding on #14817 against 0.19.0 -- a channel's stream host name is looked up
at play time and every answer judged by the literal rule, the playlist's own host
included; `main` 9e006be, the GitHub Release marked Latest, `[Verify]` #14874 filed the
same day, and a reply on #14817 on the owner's word). Before it, v0.19.0 (2026-11-12:
the security review's rounds 3 and 4 with the host-name rounds D-SINK-86 to -94; `main`
34fac24, `[Verify]` #14817). **[2026-12-12, F-M3-29: the marketplace's verified snapshot is 0.21.0 (`main` ba9306b) since 2026-12-03T21:55:22Z (`verificationCheckedAt`); #16628 closed `approved-and-verified` by the marketplace's publication at 21:57Z. #14874 had closed the same way on 2026-11-23T04:41Z, re-pointed to 1321aff, so 0.20.0 was the snapshot between. Read in `site/catalog.json` on 2026-12-12 (`verificationCoverage` `snapshot-verified`, `repositoryRelease` v0.21.0). #15671, #14817, #14290, #13611 and #12636 stay open, as filed.]** **[2026-12-26, F-M3-30: the verified snapshot is 0.22.1 (`main` bd048cd9) since 2026-12-15T02:09:42Z (`verificationCheckedAt`); #18219 closed `approved-and-verified` at 02:10:55Z. Read in `site/catalog.json` on 2026-12-27T02:10Z (`verificationCoverage` `snapshot-verified`, `repositoryRelease` v0.22.1). It stays 0.22.1 until a maintainer approves a request that targets our HEAD; #19824, 0.23.0's, is the only one that does.]** The sentence this replaces said the marketplace's verified snapshot was still 0.17.0 (`main` 787a33b,
2026-11-02: restart on adoption), since 2026-11-03T01:31:53Z through #13709. Four of the last releases were cut for a finding
the marketplace maintainer raised -- D-SINK-8, D-TEXT-1, D-SINK-13, and then
D-SINK-16 against the release that fixed D-SINK-13, on the verification
request for that very commit; until
2026-10-22 the verified snapshot was STILL v0.12.0 (f89f748, approved
2026-10-04), five releases behind, and that is worth knowing rather than assuming: the catalog
read on 2026-10-09 gives `verificationCommit f89f748`,
`verificationCheckedAt 2026-10-04T17:51:07Z`, beside `version 0.13.1`, so the
two fields do not mean the same thing. The requests for 0.12.1, 0.13.0,
0.13.1 and 0.13.2 were all CLOSED by the maintainer carrying `validated` and
`plugin-update` but NOT `approved-and-verified`, i.e. superseded rather than
approved, while he raised a finding on each, and so were 0.13.3's and
0.13.4's after his findings D-LOGO-11 and D-CLIP-1. 0.13.5's (#11114) was
stopped by the marketplace's automated security baseline, not by him: its
scanner refuses any non-executable file over 512 KiB and `Model.js` had
crossed it (D-REL-5, found 2026-10-12, the catalog read that day still
giving `verificationCommit f89f748`). 0.13.6 is the split that fixes it.
What the verified snapshot does and does not decide, because this file said
the wrong thing for a week: it decides the marketplace's "Verified" label
and nothing else. `omarchy plugin add` is a plain `git clone` of the
repository's current HEAD (`/usr/share/omarchy/bin/omarchy-plugin-add`; the
catalog's own `installNote` says "Omarchy clones the current upstream
repository"; nothing under `/usr/share/omarchy` reads `verificationCommit`),
and `omarchy-plugin-update` is `git merge --ff-only` of the same HEAD. So a
fresh install gets current `main`, verified or not. This file and the
lead's memory said a fresh install got the verified 0.12.0 until the 0.13.6
pre-cut review measured otherwise on 2026-10-12, and 0.13.6's first draft
of release notes repeated it. Re-read the catalog before repeating any of this;
the twelve days it sat on v0.7.1 are explained in the decisions log.

**From 2026-11-03T01:31:53Z (19:31 CST on 2026-11-02) until 2026-11-23T04:41Z the
verified snapshot was 0.17.0 (787a33b)** [2026-12-12: 0.20.0 (1321aff) then, through
#14874, and 0.21.0 (ba9306b) since 2026-12-03, F-M3-29]: the maintainer labelled #13709 `approved-and-verified`
at 01:31:22Z, and the marketplace's automated publication (its commit
1d5c4370) promoted 787a33b and closed #13709 at 01:36:21Z. The catalog that
publication wrote reads `verificationCoverage` `snapshot-verified` and
`repositoryRelease` v0.17.0, the first Release it has shown since v0.7.0
(F-M3-27). Before it the snapshot was 0.15.0 (e710341), from
2026-10-26T02:15:38Z, and this file said 0.14.3 for a week after that move
(F-M3-26). 0.14.3 (205ee12)
was verified on 2026-10-22, when #12474 closed `approved-and-verified` by the
marketplace's automated publication, the first approval since 0.12.0. On
2026-10-25 at 17:56Z the maintainer edited our stale 0.14.2 request #11935,
changing its Target commit to e710341, which was then our `main`, and
approved it at 01:42Z on the 26th (20:42 CDT on the 25th). The publication
promoted e710341 and closed #11935 with "Updated and verified IPTV", which
names no commit, and it left #12636, 0.15.0's own request, open and never
actioned. So read the marketplace's files, not its issues: `registry.json` on
its `main`, the entry under `sources` whose `repo` is ours, for
`listingValidatedCommit`, `listingValidatedAt` and
`automatedSecurityBaseline`; and `site/catalog.json`, the entry whose `id` is
ours, which carries the `verificationCommit` and `verificationCheckedAt`
cited above (read 2026-11-03T02:40Z: 787a33b and 2026-11-03T01:31:53Z) and, beside them,
`verificationCoverage`, which reads `update-unverified` while the commit the
catalog last observed on our `main` (`upstreamObservedCommit`) is not the
snapshot, with `verificationStatus` then `unverified` beside
`verificationSnapshotStatus` `verified`, so quote the snapshot field. The marketplace's code, read at its 5e0908ce (the approval
scripts unchanged since 2026-10-01), publishes a request only while its
Target commit equals our live default-branch HEAD, checked at validation and
again at approval. It never re-points a request itself, it refuses one whose
target is already the listing, and publication closes only the issue that
was labelled. 0.16.0 (`main` 103fa68, 2026-11-01) and 0.17.0 (`main`
787a33b, 2026-11-02) were cut on the owner's word, and their requests were
filed on the owner's word: #13611 and #13709, each validated with its
baseline passed. #13709 is the one approved. #13611 and #12636 stay open, and
we close none (F-M3-4). **[2026-11-07: 0.18.0 (`main` dc402e7) was cut on the
owner's word and its request filed on it as #14290; #13611 and #12636 stay
open beside it, as filed.]** **[2026-11-12: 0.19.0 (`main` 34fac24) was cut on
the owner's word and its request filed on it as #14817; #14290 (re-pointed to
ce68db5 on 2026-11-09), #13611 and #12636 stay open beside it, as filed.]**
**[2026-11-13: the maintainer raised D-SINK-101 on #14817; 0.19.1 (`main`
9e006be) was cut on the owner's word, its request filed as #14874, and a
reply posted on #14817 naming it; #14817, #14290, #13611 and #12636 stay
open, as filed.]** **[2026-11-16: the maintainer re-pointed #13611 and
#12636 to 9e006be; by gh at about 12:50Z #12636, #13611, #14290 and #14874
target 9e006be and #14817 34fac24, all five open, labelled `validated` and
`plugin-update`; the owner holds `main` at 0.19.1 until #13611 is actioned
(below).]** **[2026-11-22: the maintainer had already blocked 9e006be on
#13611 (2026-11-16T10:51Z) and #12636 (11:56Z) with #14290's two findings,
D-SINK-102 and D-SINK-103 -- the 12:50Z read above took the labels and the
targets, not the comments, and the hold read as pending for six days
(F-M3-28). 0.20.0 (`main` 1321aff) was cut on the owner's word with both
fixed and its request filed as #15671; #15671, #14874, #14817, #14290,
#13611 and #12636 stay open, as filed. Only #15671 targets our HEAD.]**
**[2026-12-02: the owner lifted the hold for #15671, which had no finding
on it, and 0.21.0 (`main` ba9306b) was cut on the owner's word, its
request filed as #16628 and a reply posted on #15671 naming it; #16628,
#15671, #14874, #14817, #14290, #13611 and #12636 stay open, as filed.
Only #16628 targets our HEAD, and no hold follows it: `main` moves on the
owner's word.]**
**[2026-12-12, F-M3-29: #14874 was not open on 2026-12-02; re-pointed to 1321aff,
it had closed `approved-and-verified` on 2026-11-23T04:41Z, and #16628 closed the
same way on 2026-12-03. #15671, #14817, #14290, #13611 and #12636 stay open, as
filed.]**
**[2026-12-12: 0.22.0 (`main` 10d78e8) was cut on the owner's word and its
request filed as #18100, validated with its security baseline passed the
same day; no reply was posted on an older request. #18100, #15671, #14817,
#14290, #13611 and #12636 stay open, as filed. Only #18100 targets our
HEAD, no hold follows it, and the verified snapshot stays 0.21.0 until a
maintainer approves a request that targets our HEAD.]**
**[2026-12-13, D-SRC-78: the maintainer blocked 10d78e8 on #18100
(2026-12-12T23:24Z) with one finding: upgrading could erase a saved source
a newer address rule refuses, URL and credentials included, at the next
ordinary save; "Keep the network refusal and preserve affected saved
entries for repair or explicit removal." The fix is released in 0.22.1
(the keep18100 round, the lead's calls J45 to J65 under the owner's
standing authority of 2026-11-09). Cutting 0.22.1, its request and the
reply on #18100 waited for the owner's word; the reply's facts are in
docs/QA-RESULTS.md, "The review of keep18100, settled (2026-12-13)".]**
**[2026-12-13: the owner gave that word ("yes, cut 0.22.1 and reply on
#18100 when green"). The cut waited only for the lead's green gate, and
was made on it: 0.22.1 is `main` bd048cd9, its request is #18219, and the
reply on #18100 names both (the bracket below, from the post-cut sweep,
which also moved this file's opening to v0.22.1).]**
**[2026-12-13: 0.22.1 (`main` bd048cd9) was cut on the owner's word and its
request filed as #18219, validated with its security baseline passed the
same day (20:33Z); a reply on #18100 names `main` bd048cd9 and #18219
(20:34Z). We closed none: #18219, #18100, #15671, #14817, #14290, #13611
and #12636 stay open, as filed. Only #18219 targets our HEAD, no hold
follows it, and the verified snapshot stays 0.21.0 until a maintainer
approves a request that targets our HEAD: `site/catalog.json`, read at
20:37Z, gives `version` 0.22.0, `verificationCommit` ba9306b,
`verificationCoverage` `update-unverified`, `verificationStatus`
`unverified`, `upstreamObservedCommit` 10d78e8 (the new `main` not yet
observed) and `repositoryRelease` v0.21.0.]**
**[2026-12-26, F-M3-30: the bracket above was overtaken two days after it
was written. #18219 closed `approved-and-verified` on 2026-12-15T02:10Z, so
the verified snapshot has been 0.22.1 (`main` bd048cd9) since then
(`site/catalog.json`, read 2026-12-27T00:28Z: `version` 0.22.1,
`verificationCommit` bd048cd9, `verificationCheckedAt`
2026-12-15T02:09:42Z, `verificationCoverage` `snapshot-verified`,
`repositoryRelease` v0.22.1); this file said 0.21.0 for eleven days.
#18100, #15671, #14817, #14290, #13611 and #12636 stay open, as filed.]**
**[2026-12-26: the owner gave the word for 0.23.0 ("Cut 0.23.0 and file its
marketplace ver."). The cut waited only for the lead's conditions (the line
budget merged, the wide review of the release tree settled, a green gate
and the caged runs on the release tree), and was made on them: 0.23.0 is
`main` 5b66fa52 and its request is #19824 (the bracket below, from the
post-cut sweep, which also moved this file's opening to v0.23.0).]**
**[2026-12-26: 0.23.0 (`main` 5b66fa52) was cut on the owner's word and its
request filed as #19824, validated with its security baseline passed at
2026-12-27T02:08Z (20:08 CST on the 26th); no reply was posted on an older
request. We closed none: #19824, #18100, #15671, #14817, #14290, #13611
and #12636 stay open, as filed. Only #19824 targets our HEAD, no hold
follows it, and the verified snapshot stays 0.22.1 until a maintainer
approves a request that targets our HEAD: `site/catalog.json`, read at
02:10Z, gives `version` 0.22.1, `verificationCommit` bd048cd9,
`verificationCheckedAt` 2026-12-15T02:09:42Z, `verificationCoverage`
`snapshot-verified`, `verificationStatus` `verified`,
`upstreamObservedCommit` bd048cd9 (the new `main` not yet observed) and
`repositoryRelease` v0.22.1.]**
Neither can be approved as filed: neither Target
commit is our HEAD, and one edited to 787a33b would be refused as already
the listing. Once `main` moves, either could be approved only if its Target
commit were edited to the HEAD of that day, by a maintainer, as he edited
#11935, or by us. **[2026-11-16: no longer so. Both now target 9e006be,
our `main` HEAD, so either can be approved as filed while `main` stays
there, which is why the owner holds it.]**

## Branches: `dev` is the tree, `main` is the artifact

You are on `dev`. Everything is here. `main` holds ONLY the install artifact:
the files in `ALLOWLIST` in `scripts/release.py` (50 since the recording
build added `bin/helper/13-record.py`, `model/record.mjs` and
`Service-record.js`, 2026-12-29, unreleased; 47 since
D-REL-14's C4 added `Service-player.js` and `Service-pip.js`, 2026-11-24,
released in 0.21.0; 45 since its C3 moved code into `Service-rewind.js` and
`Service-sources.js`, 2026-11-23; 43 since D-SINK-102 added
the relay's part, `bin/helper/12-relay.py`; 42 after D-REL-5 split the
model into `Model.mjs` and `model/` and D-REL-7 split the helper into
`bin/omarchy-iptv` and `bin/helper/`), exported from a
clean, green `dev` by `scripts/release.py build`, committed onto `main` with
its previous tip as parent, and tagged. Nobody commits to `main` by hand, and
nothing is ever pushed to `main` except the output of that script.

Why. `omarchy plugin add` is a whole-repository `git clone`, and the
marketplace validates default-branch HEAD. So for the life of this project
every file on `main` landed in every user's plugin directory -- including this
one, a root-level agent instruction file that any coding agent opened inside
`~/.config/omarchy/plugins/io.github.rmcdavid.iptv/` would obey as its own.
A marketplace reviewer found that on 2026-09-20 (issue #7374) and was right.
The fix is structural, not a rename: what ships is an explicit allowlist, and
`release.py check` runs in the gate to prove the list is whole -- every
runtime import resolves inside it, every manifest entry point is on it, the
README names nothing outside it, and no agent-instruction filename is on it.

Consequences you must respect:
- This file never ships. Neither does `docs/`, `tests/`, `scripts/`, or
  `.claude/`. Do not reference them from README.md by path; link the `dev`
  branch by URL. The gate rejects a bare `docs/...` in the README.
- Adding a file the plugin needs at runtime means adding it to `ALLOWLIST`,
  or the release ships broken. The gate catches an import it cannot find.
  A new helper part goes into the stub's `HELPER_PARTS` as
  `("12-x.py", 1, 0x00000000),` and into `ALLOWLIST` together, then
  `scripts/split-helper.py --seal` fills in its length and CRC-32:
  `release.py check` refuses a part the stub loads that does not ship, and
  one that ships that the stub does not load (D-REL-7).
  A file Qt loads -- a QML file, a code-behind, a model part -- also
  carries its build stamp in its kind's form, at the last cut's version,
  and a row in model/build.mjs's `BUILD_FILES` (docs/ARCHITECTURE.md
  section 9, "Build stamps"); the gate's build stamp guard is red without
  both, and a new code-behind's stamp is read by Service.qml's
  `ownBuildStamps()` (docs/SERVICE-SPLIT.md, "What the build stamps tell").
- `main` must stay linear: `omarchy-plugin-update` is `git merge --ff-only`,
  so a force-push to `main` strands every install. Never rewrite it. A GitHub
  ruleset (`main-is-the-artifact`, #23743896) enforces this on the remote --
  no force-push, no merge commits, no deletion, no bypass for anyone -- so a
  by-hand `git push origin X:main` that is not a fast-forward is refused
  there, not only by convention here.
- A release is: bump `manifest.json` (and `Model.PLUGIN_VERSION` with it,
  D-HOST-1), then `git fetch origin main:main` and
  `python3 -I scripts/build_stamps.py --cut` (against `refs/heads/main` by
  default), which gives every runtime file whose blob differs from main's
  the version being cut, sets back any file that differs from main only in
  its stamp, and rewrites model/build.mjs's `BUILD_FILES` (D-REL-16:
  `release.py build` refuses a changed file that does not carry the version,
  `stale`, and one that differs from main only in its stamp, `needless`;
  `build_stamps.py --strict` shows both by hand; the first stamped cut,
  0.21.0, restamped all 26 runtime files, because `main` at 0.20.0 had
  none), date
  the top `CHANGELOG.md` heading for the day of the cut,
  re-level the test floors in `scripts/check.sh` to the counts on the tree,
  green gate, run `scripts/dev-harness/key-scenario.sh live` (on the tree
  since D-SINK-19 landed, `efde249`, 2026-10-14) under the
  nested headless cage on a private D-Bus (`scripts/dev-harness/private-bus.sh`,
  rule 6b) and record its count in `docs/QA-RESULTS.md` (the
  live arm is the only observer of the start-up window that D-SRC-15 lives
  in; `check.sh` runs just its 11-check preflight, and a README that
  promises the live run is only true while this step is run); a cut that
  changes a recording file (helper part 13, `model/record.mjs`,
  `Service-record.js`, the stub player's dump answers) or follows a host
  round also runs `RECORD_SCENARIO_LIMIT=16000
  scripts/dev-harness/record-scenario.sh live ... --modes real,stub all`
  once (the scenario's own bound is 5,400 s, under the run's length), about
  3 h 10 min, and records its count there, and
  any other cut runs only the gate's `check-tree` of it (the lead's call
  J1084 under the owner's standing authority of 2026-11-09), then
  `scripts/release.py build --gate-already-green` (which refuses while
  origin's `main` holds a commit the local `main` lacks, while the local
  `main` holds a merge commit origin's lacks, or while origin already has
  the tag, D-REL-13, 2026-11-09, after the owner's web commit moved origin's
  `main`, so run `git fetch origin main:main` first, and settle a diverged `main` by
  setting it to origin's as the refusal says, never by a merge), then push
  `dev`, `main` and the tag in one `git push --atomic origin dev main vX.Y.Z` (a plain push
  sends what it can: `dev` and the tag when `main` is refused, `dev` and
  `main` when the tag is), then create the
  GitHub Release for that tag
  (`gh release create vX.Y.Z --verify-tag --latest --title "Omarchy IPTV
  X.Y.Z" --notes-file <that version's CHANGELOG section>`): the marketplace's "Last known release" is
  GitHub's latest Release object, not the newest tag, and it read v0.7.0 for
  six weeks because the Releases stopped there (backfilled 2026-10-31; the
  catalog re-reads it only when a request of ours is published or our
  repository is migrated, so it read v0.7.0 until #13709's publication
  wrote v0.17.0 on 2026-11-03, F-M3-27).
  `build` refuses a heading that names another
  version or carries another day's date, which is how 0.8.0 came to ship
  release notes dated the day before it existed (D-REL-4).
- **A pending marketplace verification request does not hold `main`.** This
  said the opposite until 2026-09-26: "while a marketplace review is open,
  `main` moves only when the reviewer asks for a new commit", written on
  2026-09-20 during the #7374 listing freeze and never revisited, while two
  product-owner decisions had already overtaken it -- 2026-09-21, "the review
  freeze on `main` is over; the branch model stands", and 2026-09-25, a
  pending request blocks nothing because `VERIFICATION.md` says the verified
  snapshot is unchanged while an update is pending. A moved `main` simply
  reads as `Update unverified` until a maintainer actions the request.
  What DOES matter is the opposite discipline, and it is the reason the
  marketplace never served anything past v0.7.1: four update requests were
  closed BY US as superseded, each at about a third of the maintainers' only
  demonstrated turnaround of 3.5 days. So a release files a NEW verification
  request and never closes an older one. Settled by the product owner on
  2026-09-26 (F-M3-4).
- **Exception, decided by the product owner on 2026-10-13: `main` is HELD at
  0.13.6 until a maintainer actions #11315** (approves it or raises a
  finding on it). Why this request and not the rule: the marketplace's update
  validation checks the requested commit against the repository's CURRENT
  default-branch HEAD (`plugin-update.mjs`: "The repository HEAD no longer
  matches the requested update commit"), so a moved `main` makes a pending
  request stale; every request since 0.12.1 was superseded or answered with a
  finding before it could be approved, and #11315 is the first since 0.13.3
  whose automated baseline passed. `dev` moves freely; nothing runs
  `release.py build` or pushes `main` until #11315 is actioned. F-M3-4's
  half that says never close our own request stands unchanged.
  **The hold ended on 2026-10-13**, when the maintainer raised a finding on
  #11315 (D-LOGO-13); the rule above applies again, and a release still
  waits for the owner's word.
- **The same exception again, decided by the owner on 2026-10-20: `main` is
  HELD at 0.14.2 until a maintainer actions #11935** (approves it or raises
  a finding on it), for the same reason: a moved `main` makes the pending
  request stale. `dev` moves freely -- the helper split (D-REL-7) waits on
  it, unreleased. If the maintainer raises a finding, its fix ships at once
  in a new release, which then carries what `dev` holds. **This hold ended
  at 2026-10-20T18:47Z**, when the maintainer raised D-M3U-1 on #11935.
- **And a third time, decided by the owner on 2026-10-21: `main` is HELD at
  0.14.3 until a maintainer actions #12474** (approves it or raises a
  finding on it), for the same reason. `dev` moves freely -- the P3 sweep
  (`f55a32f`) and the bounds sweep wait on it, unreleased. A finding on
  #12474 is fixed and released at once, carrying what `dev` holds.
  **This hold ended at 2026-10-22T03:45:56Z**, when #12474 closed
  `approved-and-verified`; the standing rule applies again, and a release
  still waits for the owner's word.
- **A fourth time, decided by the owner on 2026-10-25: `main` is HELD at
  0.15.0 (e710341) until a maintainer actions #12636** (approves it or
  raises a finding on it), for the same reason: a moved `main` makes the
  pending request stale, and #12636 passed its validation and baseline on
  2026-10-22. `dev` moves freely -- the P2/P3 sweep (51 rows, 3421d57) waits
  on it, unreleased, as the next release's contents. A finding on #12636 is
  fixed and released at once, carrying what `dev` holds.
  **This hold ended on 2026-11-01**, when the owner lifted it to cut 0.16.0
  with #12636 still pending: moving `main` makes #12636 stale, we do not
  close it (F-M3-4), and 0.16.0 files its own request on the owner's word.
  **[Its purpose was met on 2026-10-26** (UTC), unseen until 2026-11-02:
  the maintainer re-pointed #11935 to e710341 and approved it, so 0.15.0
  was the verified snapshot and #12636, though never actioned, could no
  longer be approved as filed (F-M3-26).]
- **No release while the D-A11Y-1 exception stands (product owner,
  2026-10-31).** The system update of that day fired the accessibility
  premise tripwire, and the installed Quickshell carries 916a0dd, so D-A11Y-1
  is treated as LIVE. The owner let unrelated work land on `dev` under a
  dated `exception` in `tests/fixtures/a11y-premise.json`, which the premise
  test honours only on quickshell 0.3.2.r7.g2b4501a-1, qt6-base 6.12.0-3 and
  at-spi2-core 2.62.1-1 and only while D-A11Y-1's row reads open, and
  `scripts/release.py build` refuses to cut while it is present -- so the
  next release waits for the D-A11Y-1 fix, the exception's removal and a
  re-measure per `onRed`, whatever else `dev` holds. This conflicts with the
  paragraph above, which ships a fix for a finding on #12636 at once; until
  the owner decides that case, it is an open decision request, and
  `release.py build` refuses either way.
  **This ended on 2026-11-01.** D-A11Y-1's fix (75cc827) merged, the
  exception was removed and the premise re-measured per `onRed`, so
  `release.py build` no longer refuses on it (`premise_exception_problems`
  returns []) and the decision request above is moot. A release still waits for the owner's word; the #12636 hold
  above stood until the owner lifted it later the same day.
- **A fifth time, decided by the owner on 2026-11-16: `main` is HELD at
  0.19.1 (9e006be) until a maintainer actions #13611** (approves it or
  raises a finding on it), for the same reason: a moved `main` makes the
  pending request stale. The maintainer re-pointed #13611 (0.16.0's
  request) to 9e006be that day and #12636 (0.15.0's) the same day; the
  automated validation and baseline re-ran and passed at 9e006be on both,
  and his manual review was recorded here as pending. His review of 9e006be on #14290 on
  2026-11-14 raised D-SINK-102 and D-SINK-103, so the next release (the
  relay and the private save) waits on this hold. `dev` moves freely.
  **[2026-11-18: the owner kept the hold with D-LOGO-29 known -- the
  released 0.19.1 stalls on long bracketed logo addresses, fixed on `dev`
  only -- in their own words, "Keep holding main for now".]**
  **This hold had met its condition on 2026-11-16 at 10:51Z, unseen until
  2026-11-22 (F-M3-28):** the maintainer blocked 9e006be on #13611 that
  morning, and on #12636 at 11:56Z, with the two findings of #14290. The
  owner cut 0.20.0 on 2026-11-22 ("let's cut a release and make sure
  omarchy plugin page has the latest release listed - whatever that
  takes"), and the standing rule applies again: a release waits for the
  owner's word, and we close none of our requests. A hold that waits on a
  maintainer is re-read by its COMMENTS, not its labels, every time it is
  reported.
- **A sixth time, decided by the owner on 2026-11-22: `main` is HELD at
  0.20.0 (1321aff) until a maintainer actions #15671** (approves it or
  raises a finding on it), for the same reason: a moved `main` makes the
  pending request stale, and #15671 is the only request that targets our
  HEAD (its validation and security baseline passed at 1321aff that
  evening). Asked whether to hold, the owner answered "Yes". `dev` moves
  freely -- D-REL-14's split goes on there. A finding on #15671 is fixed
  and released at once, on the owner's word, carrying what `dev` holds.
  Read #15671's comments, not its labels, whenever this hold is reported
  (F-M3-28).
  **[Its purpose was met on 2026-11-23** (UTC), unseen until 2026-12-12: the
  maintainer re-pointed #14874 to 1321aff and it closed `approved-and-verified`,
  so 0.20.0 was the verified snapshot nine days before the owner lifted the
  hold; #15671 itself was never actioned (F-M3-29).]
  **This hold ended on 2026-12-02**, when the owner lifted it ("Start D5
  and after that let's go ahead and move forward to cut a release. No
  reason to keep waiting on the maintainer."): 0.21.0 (`main` ba9306b)
  filed its own request, #16628, a reply on #15671 names it, we close
  none, and no hold follows.

## Standing authority (product owner, 2026-11-09)

The owner asked to have the lead "just take your recommendations", and
approved the scope below the same day. So the LEAD, never a lane, settles a
question it would otherwise raise by taking its own recommendation, and
pushes `dev` once `check.sh` is green on the tree it pushes and a scan of the
push range finds no private id. A call taken this way is recorded where the
decision lives as "the lead's call under the owner's standing authority of
2026-11-09", never as the owner's decision, so the owner can find and
overturn it. These still wait for the owner's word: cutting a release or
moving `main` or a tag; anything posted outside this repository (marketplace
issues, upstream reports, other repositories); anything on the owner's
running desktop, live install or player; and deleting anything that cannot
be recovered.

A daily run, the desktop app's scheduled task `iptv-daily-improve` at 03:00
local, works the board under this authority within a usage budget it polices
itself: it reads the plan's weekly meter between steps and stops once the
meter has risen 10 points in the run or the week passes 85%, so it never
reaches extra usage. The meter is read between steps in whole points, so a
run can pass the line by one step; it keeps its steps small. Since
2026-11-11 (the owner's word) a run takes more than one item: one at a
time, each merged and pushed before the next starts, and it starts no new
item after 4 hours (2 hours for a run that starts outside 01:00-06:00
local), after 8 items, or after two in a row that ended without a push.

## Where the truth lives

Read these before changing anything; they outrank your instincts.

| Document | Authority |
|---|---|
| `docs/PRODUCT.md` | Vision, locked decisions, user stories, quality bar, M2 scope |
| `docs/ARCHITECTURE.md` | Data, processes, security. Section 12 and 12.1 are product-owner rulings and override the text above them |
| `docs/UX.md` | Interaction and visuals for the guide and bar |
| `docs/UX-SOURCES.md`, `docs/ARCHITECTURE-SOURCES.md` | The Sources feature. The rulings SR1-SR32 at the end of the architecture file override everything earlier |
| `docs/PLAN-M2.md` | Current milestone plan, lane splits, risks, process rules |
| `docs/ARCHITECTURE-PLAYER.md` | The detached player (M2-02). Section 12 is my rulings, section 13 is a binding amendment that withdraws part of section 9 |
| `docs/ARCHITECTURE-RECORDING.md` | Recording the current channel (M2-06). The design the build works from, kept level with it: settled by the lead's calls J961 to J1130 and measured on 2026-12-27 and by the rig. Built through the service (the helper, the rig, the model, `Service-record.js`); the guide, the bar and O8's pin not built. Its lifecycle table and its bounds outrank the paper plan; O7 and O8 in its section 9 are the owner's decisions of 2026-12-28, O8 not built |
| `docs/SPIKE-QUICKSHELL-SOCKET.md` | Proof of how Quickshell's socket type really behaves. Read before writing socket code; a failed connect is permanent |
| `docs/M2-03-CHANNEL-NUMBERS.md` | Channel numbers and numeric zap. Section 13 is my rulings CN1-CN14 |
| `docs/ACCESSIBILITY-INVESTIGATION.md` | Why nothing the guide declares reaches a screen reader. Section 6 settles the cause with measurements; section 8 is what we change regardless; section 9 holds the upstream drafts; section 11 is why the bus shows a hidden item view's delegates (D-A11Y-13), read first when the bus shows something the guide does not |
| `docs/STATUS.md` | Living board, defects, decisions log |
| `docs/QA.md`, `docs/QA-SOURCES.md`, `docs/QA-RESULTS.md` | Test plans and evidence |
| `docs/OMARCHY-PLUGIN-CONTRACT.md` | Verified facts about the Omarchy plugin API on this machine |
| `docs/SERVICE-SPLIT.md` | The service's code-behinds (D-REL-14): layout, rules, the guard's refusals, how to move a function or add a code-behind, and what an update does to a running shell |

When two documents disagree: product-owner rulings win, then UX for
interaction and visuals, then architecture for data and process. Do not
resolve a conflict silently. Collect conflicts as numbered decision
requests and raise the batch.

## Engineering constraints, non-negotiable

1. Theme tokens only. Every color comes from the theme's `Commons.Color.*`,
   reached through `import qs.Commons as Commons` beside `import qs.Commons`,
   which is the host's own form. Never write a bare `Color`: Qt 6.12's
   QtQuick exports a C++ `Color` that wins in any import order (D-HOST-9).
   Every metric comes from `Style.*`. `scripts/check-theme-names.py` refuses,
   in every shipped QML file, any unqualified host-kit name that a Qt or Quickshell module the file
   imports also exports, read from the installed qmltypes and qmldir files:
   versioned or not, and as a type, a member or a spread.
   A literal needs a `CONVENTION-EXCEPTION` comment saying why, on its line
   or in the `//` comment directly above: `scripts/check-color-literals.py`
   refuses, in every shipped QML file, a hex colour, `"white"`, `"black"`, a
   named colour where the code says colour, and a `Qt.rgba` of numbers
   without one (F-GATE-17, 2026-11-16). `"transparent"` needs none.
   `scripts/check-metric-literals.py` refuses the same way a pixel size, a
   radius, a gap, a margin or a border width bound to a number, alone or
   added to the theme's value (F-GATE-24, 2026-11-19); a number inside a
   `Style.` call, a factor, one side of a comparison and zero are not
   metrics, and a plain `width:` or `height:` is not judged.
2. argv-only process launching. Never `bash -c`, never string interpolation
   into a command, never `shell=True`. Playlist-derived data reaches mpv or
   curl as argv items, never as shell text.
3. The helper `bin/omarchy-iptv` is Python 3 stdlib only. No third-party
   imports, no new runtime dependency.
4. No sudo, ever. No writes inside the plugin directory at runtime.
   `tests/test_plugin_dir_untouched.py` runs the shipped helper's verbs from
   a copy and reads the plugin folder after each (F-GATE-33, 2026-12-02); it
   starts no player and sees nothing the QML writes.
5. URLs are redacted to scheme and host at every sink: notifications,
   tooltips, guide text, console, IPC output, helper stdout and stderr, **and
   the accessibility bus**. Playlist URLs carry provider credentials.
   `Model.redactUrls` exists; use it.
   **[2026-11-16, round 2 of the security review (D-SINK-104 to -111): the
   helper's stdout, status files and stderr have ONE boundary. Every reply
   and both status files print provider and typed text as the guide shows
   it -- the fields `REPLY_READINGS` lists (bin/helper/03-io-playlist.py),
   read through the readings it names (`shown_text`, the label reading, the
   scope and id readings) by `emit` and both status writers, an old `t:` id
   holding a credential as `[id withheld]` except in the replies
   D-SINK-111's row lists (the shell matches, restores or compares those ids;
   both state readers delete one on load since the owner's decision of
   2026-11-16, and since D-SINK-151 (the owner's decision of 2026-12-22 on
   the lead's recommendation) one whose tvg-id the free-text fold reads as
   a credential or a URL) -- and
   write DEL, C1, U+2028/9 and the text-direction controls as escapes, as
   `Model.ipcJson` does; `log()` and the traceback read the same way; a
   line naming a source's host withholds it where the Sources form does
   (since round 5 the play-time local-address refusal, the destination
   rules' sentences and the guide-hint refusal name no host, D-SINK-113,
   and the player status reply prints no `pathHost`, D-SINK-114); a
   usage error names options, never values; no journal line names a
   channel id. A new reply field that can carry such text goes in the
   table, or it prints raw.]**
   **[2026-12-30, the recording (docs/ARCHITECTURE-RECORDING.md): a third
   status file, the record file `mpv.sock.rec.json`, the last record file
   `mpv.sock.rec.last.json` (the one ended record the helper last replaced
   or acknowledged itself, kept until the shell's acknowledgement names its
   token, printed as `lastRecord`, D-REC-20), and the intent files
   `mpv.sock.rec.intent.<token>` join them. The record's `file`, `folder`
   and channel name print through their `REPLY_READINGS` readings, the last
   record's as `lastRecord.*`; it holds
   no id of the channel, raw or read, only a SHA-256 over the recording's
   token and the id (J1015); an intent holds the token and one fixed word.]**
   The accessibility bus was missing from
   this list for the life of the project and D-A11Y-1 is the result. Two things
   publish there and both were missed:
   - The accessible **Value**, and the rule is narrower than it first looks.
     Measured on Qt 6.11.2 with a purpose-built probe on the real bus:
     `Accessible.EditableText` publishes the element's own `text` (a text-input
     control publishes its `displayText`); `Accessible.StaticText` publishes
     its `Accessible.name`, and its `text` property never reaches the bus at
     all; `Accessible.Button` exposes no text interface. So **the exposure is
     confined to elements declared editable** -- both the form fields and the
     search line in Guide.qml (line 3404 on 2026-12-03; 2088 when this was
     written), a plain `Text` carrying
     `Accessible.role: Accessible.EditableText`. Masking
     `Accessible.description` protects none of them. An earlier version of this
     rule said any annotated item publishes its `text`; that was wrong, and an
     over-broad security rule gets ignored rather than followed.
   - The **text-change event payload**. Assigning a whole new string to `text`
     raises `TextUpdated` carrying the full plaintext in both its inserted and
     its removed halves. It fires on every mask and every reveal, on a field
     whose Value reads as bullets, and on an `Accessible.ignored` field, so the
     states that look safe leak on the way into themselves.
     **[2026-10-31, D-A11Y-1 fixed: Quickshell 0.3.2 carries the upstream fix
     (916a0dd), so its windows publish, and the Sources form's fields were
     LIVE. Read in the Qt 6.12.0 sources, and again in 6.12.1's on
     2026-12-11, the same (D-HOST-21): an EditableText `TextInput`
     publishes `displayText` as its Value AND its text interface, and every
     text change raises the old and new RAW `text` (the password's too,
     whatever its bullets read) to the nearest object whose role is
     EditableText, walking up its PARENTS -- `ignored` does not stop that walk,
     the role does. So a form field's drawn control is `Accessible.StaticText`,
     `ignored`, with no EditableText ancestor, and a SIBLING `Item` (not a
     TextInput, so Qt reads its Value from a plain `text` property) is the
     field on the bus, publishing `Model.fieldAccessibleValue`: for an
     address field (the playlist, the EPG, the Xtream server) its scheme and
     host -- `scheme://[****@]host[:port]` and an ellipsis -- or one `*` per
     character, a local path included, revealed or not, with no
     Description (D-SINK-97); for the label, the label as
     `Model.labelSinkText` reads it -- the hosts its address-shaped tokens
     name, or `[host withheld]` -- or one `*` per character once the field
     has held a credential's delimiter, encoded ones included (D-SINK-98);
     one `*` per character for everything else. Observed by
     `scripts/a11y-probe.sh` in a headless nested cage: L2-XT-05/06 pass,
     the undamaged pair L2-XT-08/09 stays green, and since 2026-11-12
     L2-SRC-01..79 too (333 checks, 0 failures then; 337 from L2-BAR-08
     on, and 380 since the probe's window is shown, 2026-12-03)
     [2026-12-13, D-SRC-78 (released in 0.22.1): 460 checks, 0 failures,
     430 ids since the repair scenes (L2-REPAIR-01 to -23), observed by
     the keep18100 round's lane C and again by its settle's verifier]
     [2026-12-25, D-LOGO-28 (released in 0.23.0): 491 checks, 0 failures,
     461 ids with the consent scenes (L2-CONSENT-01 to -06), observed on
     761e8f49 by the round's settle lane, its output kept]. The text-event half is
     read, not measured: the probe walks the tree and observes no events.]**
     **[2026-11-12, round 4 of the security review (D-SINK-97..99,
     D-A11Y-12), three lessons. A hidden Item stays in Qt's accessibility
     tree, and `Accessible.ignored` on a container RE-PARENTS its accessible
     descendants to the nearest accessible ancestor rather than removing
     them (measured in a nested cage), so an Item a delegate makes inside a
     hidden view stays on the bus unless it is ignored itself: the hidden
     channel wall's tiles sat beside the list's rows as D-A11Y-10's
     duplicates, and every named node the guide may hide now carries
     `Accessible.ignored: !visible` (D-A11Y-12; the group column defeats
     even that, D-A11Y-13). A delimiter can arrive encoded -- `%3A%2F%2F`,
     `&#64;`, `&colon;` -- so a shape test asks the text as a reader would
     decode it, once: 35 of 35 encoded credential URLs were heard whole
     until the label's fold decoded them. And a reading that names nothing
     must not hand another reading its answer: a decoded head that is an
     authority names no host of its own, and letting the raw reading answer
     for it named the segment after a `//`, a password, as the host
     (783e96f).]**
     **[2026-12-03, D-A11Y-13, D-A11Y-16, F-HARNESS-143: `Accessible.ignored`
     does not hold on an item view's delegate ROOT, which corrects the
     2026-11-12 bracket above: there "an Item a delegate makes ... stays on
     the bus unless it is ignored itself" and "every named node the guide
     may hide now carries `Accessible.ignored: !visible`" fail for the
     delegate root, and its D-A11Y-10 duplicates were read through a probe
     window that was never shown. Qt 6.12's
     `QQuickItemViewFxItem::setVisible` writes a ListView or GridView
     delegate root's accessibility bit from its geometry at every full
     layout of the view (a window polish, or positionViewAt* with pending
     changes) and emits nothing -- measured in a nested cage: a hardware
     watchpoint names that one store, and with it removed the hidden
     delegates leave the bus. So a hidden item view holds no delegate at all
     (its model bound to its own `populated`, which follows its visibility;
     the delegate roots' own `ignored` lines are gone, since they could not
     hold) and comes back where it stood (Guide.qml `viewVisibility`,
     `Model.viewMark`), and a shown view's delegates keep the culled state of
     its last full layout until the next one (D-A11Y-18, open). The probe
     missed most of this because its window was never shown, so Qt never
     polished it. It is shown now (380 checks, 0 failures, an empty
     baseline [2026-12-13, D-SRC-78: 460 checks, 0 failures, with the
     repair scenes] [2026-12-25, D-LOGO-28: 491 checks, 0 failures, with
     the consent scenes]), and `scripts/a11y-probe.sh` refuses, before it starts
     anything, a target one of its questions SHOWS to be the desk's: the
     socket `WAYLAND_DISPLAY` names, made absolute and asked of
     `qa_target_nested` with the wlroots variables unset, under the
     caller's runtime folder, the real one (`id -u`, never `$UID`) with
     each Hyprland instance folder there, and the folder the resolved
     target sits in, which asks no uid, with globbing put back first. It
     also refuses `WAYLAND_SOCKET` set, realpath, sed or id missing, an
     `id` that names no uid, and a display Qt could not connect to (no
     socket at the target, an empty name, or a name with no absolute
     XDG_RUNTIME_DIR); tests/a11y/walk.py asks the same, under `bash -p`
     and without BASH_SOURCE so that an inherited shell cannot skip or
     replace it, before every qml it starts. It fails OPEN where the predicate cannot tell -- a hard link or
     bind mount of the desk's socket, a desk compositor that is not
     Hyprland, and the rest the script's header lists -- so a run still
     belongs inside a nested cage. [2026-12-05, F-HARNESS-145: those
     questions, and every refusal but the no-socket one, are
     `qa_desk_verdict` in `scripts/qa-lib.sh` now, asked the same way. The
     probe's guard calls it and keeps its own no-socket refusal, and every
     other judge of the desk in the harness asks it too: the lock guard, the
     key SKIP, run.sh's harness_env, key guard and `shot`, text-, player- and
     rewind-scenario, id-rotate-scenario's headless-only guard and the
     ply28-p13 spike. Each had asked `qa_target_nested` once and read the
     four mistaken calls as nested; id-rotate's guard had known the desk
     only by the name wayland-1. A caller acts as off the desk only on the
     answer 0. harness_env refuses a 2 outright, because its desk branch is
     the permissive one. The open side is stated in the function's header,
     for every caller.] Observed
     in a shown plain window over a fake service; UNVERIFIED on the
     production PanelWindow, with the real Service.qml, and with a real
     screen reader. The lesson: a harness that never shows its window grades
     a layout no screen makes; ask what the platform does to a SHOWN item
     before trusting a check of a hidden one.]**
   - **Process argv**, which was missing from this list while the list itself
     said to add sinks to it (D-SINK-3). The helper used to be handed the
     composed playlist URL as an argument, so it sat in `/proc/<pid>/cmdline`
     -- which is world-readable, unlike `/proc/<pid>/environ` -- for as long
     as the fetch ran. That was recorded as a KNOWINGLY ACCEPTED residual in
     `docs/ARCHITECTURE.md` section 6, transient and reasoned about, with the
     fix named in the same paragraph and deferred "if this is ever
     revisited". It was revisited from outside: a marketplace reviewer raised
     it against the shipped 0.9.1 and the transient exposure was CLOSED on
     2026-10-01 (D-SINK-8). The URL travels in the environment variable
     `OMARCHY_IPTV_URL`, set by the service on the helper process at the
     three spawns that carry one (the playlist fetch, the EPG fetch, the
     source probe) and read by the helper's `playlist` and `epg` verbs when
     `--url` is absent; `--url` stays for a human in their own shell.
     `environ` is mode 0400, but the kernel's open check is a ptrace-read
     check that EVERY process running as the same uid passes while the
     target is dumpable -- "your own account" meant every program the user
     runs -- so the fetch verbs make themselves non-dumpable first
     (`shield_environment`, D-SINK-9): the same-uid reader then gets EACCES,
     only root reads it, and a crash writes no core (a dumpable crash hands
     its whole environment to systemd-coredump, durably, in the journal).
     Measured both ways on 2026-10-01. What remains is the window between
     exec and the shield, which sits before every import but `sys`: the
     interpreter starting and compiling the stub, which is compiled whole
     before its first statement runs, so its size is in the window. It is
     CPU-bound, so it scales with load. With the whole helper in one file it
     was 98-113 ms idle at sub-millisecond resolution, median 105 over twelve
     runs (about 125 ms when the shield sat below the stdlib imports, which
     is where the first version put it while calling it the first
     statement), 264-634 ms with the cores oversubscribed twice over. Since
     D-REL-7 the helper is a 9 KB stub that shields and only then reads,
     checks and compiles the parts, and the window is 22.9-40.1 ms (medians
     27.0 and 27.1, measured on the 6,502-byte stub; the checking loader
     adds about 0.6 ms of compile at load 3.9)
     against 136.8-164.0 ms (medians 148.4 and 148.2) for 0.14.2's one-file
     helper, 12 interleaved runs each, twice, under a load average of 3.1-3.7
     (2026-10-17, QA-RESULTS "D-REL-7: the helper split, rebuilt on today's
     dev"). An earlier version of this rule said
     nothing a child does can shorten it; that was false by about five times.
     **[2026-10-31, D-SINK-50: the helper now starts as `python3 -I`
     (`Model.helperArgv`, every builder held by a node check), so a
     sitecustomize or `ctypes.py` on PYTHONPATH, and user-site `.pth` files,
     no longer run inside the window -- the first two were measured running
     before the shield without `-I`. Re-measured with
     `-I` by rc-p2a, 12 interleaved runs per arm, twice, at load 2.2-3.0:
     medians 24.95 and 23.10 ms, range 21.2-39.8 ms.]**
     Readable in that window by same-uid processes only. State it as a
     bounded, measured window under a stated load, never as zero. The fetch verbs start no child process,
     so nothing inherits the variable -- the helper forks mpv only in
     `player start`, on a Process the service never hands this environment;
     keep BOTH halves that way. **[2026-10-31, D-SINK-47 and -48: the
     player's Process IS now handed an environment, `OMARCHY_IPTV_ARGS`, a
     JSON list of the private arguments (mpvArgs tokens, cache directory,
     ids, scopes, keys -- never the source URL), and the helper removes it from its
     own environment on every run before anything forks, so neither mpv nor
     wl-paste inherits it; the kept tokens reach mpv in a 0600 `--include`
     file removed once the player answers. Every helper spawn that carries
     a private value goes through `Service.runHelper`, which assigns
     `Model.helperSpawn`'s command and environment and then running; the
     six kinds that bypass it carry nothing private, held by a node check.
     **[2026-11-06, D-PLY-64: five now. The sixth, the orphan check, carries
     the Service object's owner token (`--owner-token`) on its argv, where
     helperSpawn moves it on probe, start and restart. That is on purpose:
     `Quickshell.execDetached` starts only a command list -- its
     `{ command, environment }` form throws a TypeError and starts nothing,
     measured -- and the token is no secret. It authorizes nothing, and
     anything that reaches the 0600 socket reads the claim.]**
     mpvArgs tokens, source keys, `u:` ids and scopes are on no argv of a
     process this release starts (an older player adopted after the
     upgrade keeps its own until it is replaced: since 0.17.0
     (2026-11-02) it is fed no channel and is replaced at the first
     reattach or channel change, or later where its channel cannot be put
     back), and new sources get random keys.]**
     **[2026-11-01, D-SINK-69: one argv the shell starts still carried a key --
     the Settings merged notice put a source's key on
     `omarchy-notification-send`'s command line -- on `dev` from 2026-10-24
     (D-SRC-33, after 0.15.0) until 0.16.0's cut, so no release carried it;
     `Model.notifyArgv` now names no key and scrubs every string it puts on
     that argv, held by a node sweep that calls it for every event with a
     private value in every parameter.]**
     **[2026-11-02, restart on adoption: the launch argv also carries
     `--script-opts-append=omarchy_iptv-build=<version>+<crc>`, one token
     naming the build that launched the player. It holds the version and the
     CRC-32 of the helper's part table, nothing private: the version already
     reaches every provider in the User-Agent.]**
     In QML, assign
     `<proc>.environment = Model.fetchEnvironment(<url>)` immediately before
     every `running = true`, `{}` included on a run that carries no URL:
     re-assignment REPLACES the previous value, and that is what keeps a
     stale URL out of a later run on the same Process object.
     What is NOT accepted, and what the rule missed, is the DURABLE form: the
     README used to instruct the user to set a credentialed URL with
     `omarchy bar set`, which writes it into their shell history permanently.
     A transient exposure reasoned about is not a licence for a durable one
     nobody costed. Prefer the in-app form, which reaches neither.
     The lesson this episode adds: an accepted residual is invisible to a
     review process that only checks consistency with the documented
     decision, and it took someone outside the project to ask why it was
     accepted.
   - The **MPRIS session bus**, via a script this project does not ship and
     did not know was loaded (D-SINK-4). mpv autoloads every script in its
     system directory; on this distribution that includes `mpv-mpris`, which
     publishes `xesam:url` -- the stream URL, credentials and all -- to every
     process on the session bus for as long as a channel plays. Measured on
     the real bus with a synthetic credential, not reasoned about.
     `--force-media-title` guards the TITLE, and the title is a name, never
     a URL: the launch argv's `IPTV` holds only while the player is idle,
     and the helper's `apply_channel` sets `title` (`$>`-prefixed, so mpv
     expands nothing in it, S-01) and `force-media-title` to the channel name
     on every zap, by design (ARCHITECTURE-PLAYER 4.11 and hard requirements
     2 and 3). An earlier version of this item said the title "reads
     `IPTV`", which is true until the first play (D-DOC-4). The URL has no
     equivalent option and mpv-mpris has no configuration surface, so the
     only lever is `--load-scripts=no`. It is RESERVED as well as defaulted,
     because user `mpvArgs` are concatenated after the base argv and a
     pasted `--load-scripts=yes` would silently reopen it.
     The lesson generalises past this one option: **a sink can be opened by
     software you did not write and did not choose to run.** The sink list had
     only ever been audited over code in this repository.
     And `--load-scripts=no` stops only the scripts mpv finds in its
     directories, not the ones built into it (D-SINK-46, 2026-10-29): the
     built-in select menu forked `ffmpeg -i <the credentialed URL>` on a
     default key binding, and auto_profiles.lua, the console and the
     on-screen controller each reached the URL or undid a pin their own way.
     Most built-ins have a `--load-*` switch (the controller's is `--osc`,
     yt-dlp's hook `--ytdl`). The pin block turns select, the console and
     auto-profiles off and pins the controller's title click; the rest stay
     on by the owner's decision (see "The player's configuration surface"
     below).
   - **Qt text layout** (D-TEXT-1). A `Text` whose `textFormat` is left at
     the default, `Text.AutoText`, is a NETWORK sink for whatever string it
     renders: Qt reads the string for markup, and an `<img src="http://...">`
     in it is fetched. Measured on Qt 6.11.2 offscreen against a logging
     server, one `Text` per case (QA-RESULTS "Marketplace finding at
     2d3cee3, 2026-10-02"): AutoText resolves to StyledText and GETs the
     `src` with `User-Agent: Mozilla/5.0`, silently, whether the tag is
     first, last or 300 characters in, elided or not, and whether or not the
     element is visible, sized, on screen or parented into a scene at all --
     the fetch happens at text layout on creation. An https `src` draws a
     TCP SYN to port 443 from the QML process (the handshake beyond it was
     not checked). `Text.StyledText` and `Text.RichText` fetch too. The first
     measurement saw Qt log a failed transfer's FULL URL to stderr and
     filed it against RichText; re-measured case by case, the line appears
     only while the scene also holds an https `<img>` toward a
     non-routable host, never for a RichText 404 alone -- a console sink
     that exists under that condition, which the kept spike does not
     reproduce on purpose. `Text.PlainText` is the only stop: no request
     in four runs, the tag drawn as glyphs. Two things that look like
     closures are not: entity escaping (AutoText decodes `&lt;img ...&gt;`
     back into a tag, so escaping is a rendering change, not a sink closure)
     and URL redaction (the helper's `redact_urls` turns
     `<img src="http://h/x.png">` into `<img src="http://h">`, still a
     well-formed, fetchable tag). The element that carried this was the
     channel-wall caption, the `Text` with `text: tile.name` inside
     `channelWall`, which declared no format while 42 other `Text`s declared
     PlainText; and the exposure was every guide open, not the wall:
     `channelWall` had `visible: root.wallView` over a live
     `model: root.rowCount`, and a GridView realises delegates by geometry,
     so the first page of captions was laid out whether or not the user had
     ever pressed the wall key. [Since 2026-12-03 (D-A11Y-16) a hidden wall
     holds no tile -- its model is `channelWall.populated ? root.rowCount :
     0` -- so no caption is laid out until the wall is shown; text-scenario
     T2 asserts the hidden wall holds none while the list holds its page
     (7 passed, 0 failed on e79675c, in a nested cage's floating window).
     The rule below is unchanged, and T4 holds the shown wall's captions to
     it.] Found by the marketplace maintainer on
     omacom/omarchy-plugin-marketplace#9628 against the shipped 0.9.2.
     The rule, as the gate enforces it: EVERY shipped `Text` (and `Label`,
     a Text subclass with the same default) declares `textFormat`, and
     declares `Text.PlainText` -- the plugin's own glyph Texts included,
     because a rule with "unless it looks harmless" in it is the rule the
     next caption gets written under. `Text.StyledText` is allowed only for
     the plugin's own strings, with a `// MARKUP-EXCEPTION: <reason>`
     comment on the line directly above the `textFormat` line and a test
     that what it renders composes from literals (`footerHints` renders
     `Model.footerHints` through `Model.footerHintMarkup`, tested in
     `tests/Model.test.js` under "F-TEXT-2"). The fix is at the SINK and
     not in the parsers the reviewer named (`clean_name`, `displayName`):
     a name must display its literal characters, a tag stripper can
     manufacture a tag out of two halves (the host's own notification code
     documents that case), and EPG titles never pass through the name
     cleaner at all. Two surfaces stay outside the guard and are recorded
     rather than fixed: the QtQuick Controls `TextField` placeholder in the
     Sources form is AutoText with no plugin lever and renders only strings
     the user typed; and the strings the plugin hands to the HOST --
     section headers, the confirm dialog, the bar tooltip, the active-window
     title, and a failure toast's body -- are rendered by host files under
     `/usr/share/omarchy/shell`, PlainText except the toast body, which is
     StyledText behind the host's own image-tag stripper.
     **[2026-11-06, D-SINK-85: on Omarchy 4.5.0 the toast body is
     StyledText behind the host's own markup READER, `Markup.render`. It
     decodes entities first, up to three passes, then escapes, then puts back
     b/i/u/s/em/strong/br and an anchor `Security.safeExternalUrl` accepts,
     links a bare http(s) URL, and opens a link on a click. So 0.17.0's single
     escape was undone by the first pass: a channel name holding `&#58;` drew
     a live link in the plugin's own Stream failed card. `Model.markupEscape`
     now puts U+034F COMBINING GRAPHEME JOINER after every `&` and `<` before
     it escapes, so no entity, tag or anchor that reader knows can start
     there. The owner chose U+034F over U+2060, which Liberation Sans lacks
     and which made a line 4 px taller. Both hosts' readers run in node over
     byte copies pinned by sha256 (`tests/fixtures/notify-hosts/`), and the
     QML spec measures the layout: exactly the text's.]**
     Those five files
     are recorded in `docs/OMARCHY-PLUGIN-CONTRACT.md` and pinned by
     `tests/test_host_text_format.py`, which goes red on this machine when
     a host update changes or removes the declaration on one of those
     elements; a moved line stays green, so the line numbers in the
     contract's table are for the reader, not the test.
     **[2026-12-07, D-DOC-33 (on dev): no longer so.
     `tests/test_host_citations.py` pins each line number in that table to
     the declaration its row names, on the installed host, and each of
     those pins goes red when its file moves by one line either way, so a
     moved line turns the gate red as a re-measurement request;
     `tests/test_host_text_format.py` still judges the declaration
     wherever it sits.]**
     `scripts/check-text-format.py`, run by `scripts/check.sh` under the
     banner "text format guard", enforces the declaration;
     `scripts/dev-harness/text-scenario.sh` observes the sink itself, checks
     T1..T6 over a playlist whose names carry `<img src>` probes and a
     logging server, with `--baseline <ref>` to show the red run against
     the code before the fix; the measurement is re-runnable from
     `scripts/dev-harness/spikes/text-autotext-img/`.
     The lesson (F-TEXT-2): the rule "`Text.PlainText` for any user-supplied
     string" has been in `docs/ARCHITECTURE.md` since the scaffold
     (42015dc, 2026-09-12), the caption landed without it (ddbc6d6,
     2026-09-25), and the rule's acceptance row SRC-SEC-13 was graded by
     `grep -n 'StyledText\|RichText' Guide.qml`, which cannot see a MISSING
     line on an element whose default is the unsafe one. That is rule 14's
     shape exactly -- written down in this file, and still committed,
     because the grep was never re-graded after rule 14 existed. A check
     that cannot go red for the failure it guards is not a check.
   - **The player's on-screen display**, through the `show-text` command
     (M5-01, owner decision D9, joining this list the day the feature
     ships). `show-text` PROPERTY-EXPANDS its argument -- a `${path}` in it
     is drawn on the picture and into any screenshot -- which is the whole
     reason `--osd-msg1..3` are reserved. So the rule is "nothing
     provider-controlled goes through it", not "no OSD": the one line the
     plugin draws after a seek is numbers only, composed by
     `Model.rewindOsdText` (one argument, the seek reply) and mirrored by
     `rewind_osd_text` in the helper, with ONE shared fixture,
     `tests/fixtures/rewind-osd.json`, that both run, asserting equal output
     and that no output contains `$` anywhere. The helper's seek reply is
     numbers and booleans alone and never echoes `path`; the status reply
     names nothing of it either since D-SINK-114 (2026-11-16; it emitted
     `pathHost` until then), and this one emits nothing of the kind.
     The user's own `--osd-level=0` turns the line off. On the same day
     `--demuxer-cache-unlink-files` joins `MPV_RESERVED` in both mirrors
     (D3; design 2.6): the privacy-relevant switch is not whether mpv
     caches on disk but whether the file OUTLIVES the process. mpv unlinks
     its cache file at creation, so by default the bytes die with the
     player; with that option set to `whendone` or `no` a copy of the stream
     survives at a path the plugin never listed, which is `--stream-record`'s
     class, and that option is already reserved. `--cache-on-disk` itself is
     a user choosing their own disk, the PO-5 shape, and gets the PO-10
     footer warning rather than a refusal. Nothing else moves: the four
     standing facts about mpv's directories and handoffs -- the shader and
     ICC caches contained in the runtime directory but NOT reserved (CL2),
     `--screenshot-dir` deliberately unreserved, `--watch-later-dir`
     reserved, and the `--ytdl*` handoffs warned rather than refused
     (PO-10) -- stay exactly as they are. Rewind inside the default window
     adds no other sink: the seek crosses the private 0600 socket with no
     address in it, nothing forks, nothing is written, nothing reaches a
     bus. Enlarging the window, in RAM or on disk, is refused this round
     (D2), and the README names the `mpvArgs` lever with its RAM cost
     rather than pretending the lever does not exist.
   - **The TLS peer** (D-SINK-13), which is the sink that is not a place the
     plugin writes but a party it talks to. mpv's `--tls-verify` defaults to
     `no`, so mpv hands `tls_verify=0` to FFmpeg and the base argv never said
     otherwise: measured on mpv 0.41.0 against a local server with a
     self-signed certificate, today's shipped argv exits 0 and PLAYS the
     stream, where `--tls-verify=yes` exits 2 on `tls: Peer certificate failed
     verification`. So an on-path attacker could present any certificate,
     receive the credentials in the stream URL and in the headers
     `apply_channel` sets before the loadfile, and serve back whatever media
     it liked. Raised by the marketplace maintainer against the shipped
     0.12.1, the third such finding in three weeks.
     The scope was one sink, measured rather than assumed: the helper's own
     playlist fetch already refuses a self-signed certificate, because urllib
     verifies by default and nothing disables it. The plugin verified TLS
     everywhere except the one place it handed the stream to mpv.
     **The fix is five layers on the launch argv and two more over IPC, and NONE
     of them is redundant.** Layers one to four are below; the fifth is
     `--stream-lavf-o`, two paragraphs down, which the trailing token cannot
     reach. The two over IPC are D-SINK-16: the launch argv is the wrong
     place entirely for a player this shell ADOPTS rather than starts, and
     the maintainer raised that against the release that fixed the launch
     path. See the D-SINK-16 entry after this one. mpv applies
     command-line options in order and a LATER token beats an earlier one, so
     `--tls-verify=yes` followed by a user `--tls-verify=no`, by
     `--no-tls-verify`, or by a `--profile` naming a profile that sets it off,
     all PLAYED the self-signed stream -- the last being the one no reserved
     list can catch, because a profile carries arbitrary options. So: the
     option is in the base argv where a reader looks; it is RE-ASSERTED as the
     final element after the user's `mpvArgs`, which is the layer that
     actually binds and closes all three; `--tls-verify` is RESERVED in both
     its `=no` and `--no-` forms so a direct attempt is refused loudly rather
     than silently overridden; and `--tls-ca-file` is deliberately NOT
     reserved, because it is the targeted escape for a provider with a
     self-signed or private certificate and it is measured working behind the
     trailing re-assertion. `--profile` is not reserved either: the last token
     makes it harmless.
     **The trailing token does NOT cover everything, and the first version of
     this entry said it did.** `--stream-lavf-o` hands `key=value` straight to
     libavformat for the stream, and FFmpeg's own AVOption is `tls_verify` --
     a different knob from mpv's `--tls-verify`, reaching the same place -- so
     our last word is not the last word. Measured with BOTH tls-verify tokens
     in place: `--stream-lavf-o=tls_verify=0` played the attacker's stream,
     and so did its `-add`, `-append` and `-set` forms, with the GET in the
     attacker's log each time. It is reserved, which is the only thing that
     closes it, and `mpvOptionBase` strips the list suffixes so one entry
     covers all six spellings. This entry used to say `--demuxer-lavf-o` was
     "measured NOT to bypass" and stayed unreserved; that was measured on a
     DIRECT stream, and it is false for HLS (measured) and, by reading, DASH,
     whose demuxer reopens
     the playlist and every segment with the demuxer's options
     (D-SINK-43, 2026-10-29: `tls_verify=0` there played the attacker's
     segment with both tls-verify tokens in place). It is now pinned:
     `tls_verify=1` appended after the user's tokens, any token naming a TLS
     key refused, and the parsed map read back before every load.
     **[2026-12-11, D-SINK-122 and D-SINK-123 (released in 0.22.0): and
     judged by the key's ASCII fold. A `TLS_VERIFY` written after the pin
     takes its entry's place in FFmpeg's dictionary, where no option reads
     that spelling, so FFmpeg's own default applies (it verifies, n9.1
     READ); a `PROTOCOL_WHITELIST` or `FORMAT_WHITELIST` there leaves no
     list at all (measured); and the map still reads as pinned. So a case
     shadow of a pinned key is counted and removed whatever it holds.]**
     The lesson, and it is the one worth carrying: an option that forwards
     arbitrary options to a LIBRARY is not covered by winning an argument with
     the program. Ask what the library is configured with, not only what the
     program was told. **[2026-12-11, D-SINK-122: and ask how the library
     READS a key. FFmpeg's dictionary compares keys ignoring ASCII case
     while its options match them exactly, so a key in capitals removed
     the relay's proxy, or a pinned list, rather than setting its own.]**
     Three independent reviewers found this against a fix
     that had already been measured working. Do not "tidy away" the duplicate token -- removing
     either occurrence is a security change, and the one that matters is the
     last.
     A user's own `mpv.conf` does NOT beat the command line for a PLAIN
     option line (measured). This entry said that settled it -- "a
     pre-existing configuration cannot undo this" -- and on 2026-10-29 the
     security review measured two ways it can and rc-mpvpin's recheck a
     third (D-SINK-44): a `[protocol.*]` profile (an `[extension.*]` one
     takes the same path, read) replaces, per file and after
     the D-SINK-16 read-back, any option NOT set on the command line; a
     `profile-cond` auto-profile runs `apply-profile`, which beats the
     command line too; and `player-operation-mode=pseudo-gui` applies a
     profile after the whole command line, which undid every pin on the
     launch argv at once (the IPC read-back still held the TLS peer). So the
     pin block now sets on the command line every option the pinned layers
     depend on (`--load-auto-profiles=no` and the operation mode among
     them; a reserved option that is not pinned still applies from the
     user's own mpv.conf, by the owner's decision)
     **[2026-12-29, O8 (the owner's decision of 2026-12-28, on the lead's
     recommendation; built in round og, merged on the branch reci): except
     `stream-record`, which is now pinned: `--stream-record=` (empty)
     stands in the pin block after `--log-file=`, stays refused as a
     token, and the helper clears the property and reads it back before
     every load and at the probe (the seventh reading of `unpinned`), so
     a player that holds a path is not fed and a pre-pin player whose
     per-file profile names it is stopped. The cost, told to the owner: a
     user's own `stream-record` line no longer applies in the plugin's
     player. Observed at the sink by the relay rig's R31. Between loads
     another client of the socket, or a key binding in the user's own
     input.conf, can still set it until the next load or probe clears it
     (D-REC-28, accepted by the lead's call J1136).]**
     **[2026-12-30, J1137 (the lead's call under the owner's standing
     authority of 2026-11-09, extending the owner's O8, so the owner can
     overturn it; built in round fin): and `demuxer-cache-unlink-files`,
     pinned to `immediate` (mpv's default) after `--stream-record=`, still
     refused as a token, set back and read back over IPC before every load
     and at the probe (the eighth reading of `unpinned`; mpv answers `no` as
     false). With `cache-on-disk` any other value keeps the disk cache file,
     a copy of the stream, silently; mpv reads it as it makes a file's cache
     and a runtime set beats the launch pin for the next file (measured on
     mpv 0.42.0), so the IPC hold is not optional. The cost, told to the
     owner: a user's own line keeping those files no longer applies.
     Observed at the sink by the relay rig's R32.]**, and an adopted older
     player whose per-file profile touches any
     pinned option is stopped rather than fed. A bare `--` would make
     everything after it a filename, which would defeat a trailing token, but
     `MPV_ARG_RE` is `^--[a-z0-9][a-z0-9-]*(=.*)?$` and the shipping
     `filter_mpv_args` rejects a bare `--`; that is measured by calling it,
     and it is load-bearing for layer two.
     The lesson this one adds: a defaulted option and a reserved option were
     enough for every earlier sink, and they are not enough when the program
     being configured lets a later argument rewrite an earlier one. Ask what
     the LAST word is, not what the setting is.
   - **The player we did not start** (D-SINK-16), which is the TLS peer entry's
     other half and was raised by the maintainer against the release that fixed
     the first half, on the verification request for that very commit. Every
     layer above lives on the LAUNCH argv, and an adopted player has no launch
     argv left to change: the detached player survives a shell restart by
     design, so after an upgrade the shell reattaches to a process started by
     the old code, and `apply_channel` then sends it new provider headers and
     new credentialed URLs. A live feed into an unauthenticated process, not
     stale state a user can restart away. We had recorded it ourselves as
     D-PLY-25 and described it too kindly, which is the lesson worth carrying:
     a residual in our own words can be the same defect, softened.
     Measured 2026-10-07 over a real IPC socket: a player launched the old way
     reads `tls-verify` False and fetches from a server nobody authenticated;
     `set_property tls-verify True` succeeds, reads back True, and the next
     load of the same URL fetches NOTHING -- attacker GETs 1 before and 0
     after, on the same process, with a plain-http control proving the migrated
     player still plays. A stale `stream-lavf-o` clears the same way.
     So: `apply_channel` asserts both properties before EVERY load, reads them
     BACK, and REFUSES to load when they are not safe -- and that last part is
     what separates it from the `pause`, `aid` and `sid` assertions beside it,
     which are best effort. Loading IS the act of handing over the credential,
     so a player that cannot be secured gets neither the URL nor the headers.
     Adoption migrates, reads back, and then RE-ESTABLISHES the current
     channel, because whether a stream already open picks the change up for its
     ongoing fetches is UNMEASURED and this must not depend on the answer; a
     player that cannot be made safe is stopped rather than fed. Cost: one
     visible rebuffer, once, on the first reattach after an upgrade.
     `player probe` is therefore no longer purely a read, and that is
     deliberate: a probe that found the exposure and walked past it would be
     worse than the side effect.
     **[2026-11-02, restart on adoption (the owner, 2026-10-31 and
     2026-11-01; docs/ARCHITECTURE-PLAYER.md 4.5.2): a player ANOTHER build
     of this plugin launched is replaced, never fed.** Another build means
     another release or another helper build. It is read off the player's
     own command line by `launch_verdict`, on the process the connection
     actually reaches (SO_PEERCRED).
     - `apply_channel`'s build gate refuses such a player before any
       command. `play` answers `not_running` with `outdated`, which every
       shell since v0.14.3 routes to `player start`.
     - That start lowers the old player's core limit, reads its volume,
       mute, fullscreen and pause, ladders it down, and spawns this build's
       player on the channel asked for: the same one for the automatic
       restart, the new one for a channel change.
     - The fresh spawn is vouched for and never re-judged. Its listener
       passes as the launched pid, as a descendant of it (a user's `mpv`
       wrapper that runs the player as its child, D-PLY-55), or as a
       process whose own command line reads as this build's.
     - Migration stays for the hold before that restart, for a player whose
       restart is deferred and which plays on, and for a player of THIS
       build changed at runtime by another client.
     - The migration fact lives on the player (D-SINK-72, 2026-11-02). The
       probe that migrates a player leaves the fixed word `migrated` in
       `user-data/omarchy-iptv-tls`, and every later probe answers
       `migrated` until a load of this build clears it. So a shell
       restart before the replacement, or before this build's reload, does
       not lose it. A player started through the user's own `mpv` wrapper
       that appends options after this build's whole launch argv reads as
       this build's (D-PLY-61), unless what it appends includes a second
       socket option.
     - D-SINK-70, which shipped in 0.16.0, was the keepLoaded old Service
       feeding an older player through `play` after an update, with none of
       the adoption pins. The gate closes it whichever QML runs.
     - The identity has one gap (D-PLY-59).
       - Measured: mpv 0.41's IPC listener is not close-on-exec, and children
         that mpv starts hold it.
       - Read in unix(7): the credentials are those in effect at listen(2),
         so SO_PEERCRED names the process that listened, even if a child
         accepted (an inference from the page).
       - Reasoned, not measured: none of mpv's own children accepts.
     - Feeding means sending a channel: a channel's title or headers, a
       stash or a load. The probe's neutral header values are not a channel.
       `pause`, `seek` and `tracks` are not gated, and still reach an older
       player.]
   - **The image decoder** (D-LOGO-11), which is the sink that is not a
     place a string goes but a place a NUMBER goes: a provider's logo is
     decoded inside the long-running shell, and the decoder's cost is
     quadratic in the dimensions the file's HEADER declares, which the bytes
     do not have to honour. A 304-byte progressive JPEG whose header says
     20000x20000 took a Qt `Image` declared exactly as the row slot is to
     840 MB; 555 bytes with three components, 1,239 MB; the 65500x65500 pair
     were refused by the allocator at a 2.5 GB address-space limit (and
     killed outright under a 1.5 GB memory scope). Measured on Qt 6.11.2,
     offscreen, with the cap around the Qt process only: the scope figures
     on 2026-10-09, the rlimit figures on 2026-10-11. Raised
     by the marketplace maintainer against the shipped 0.13.3.
     Qt's own allocation limit is NOT a bound here, and that is arithmetic:
     it is compared against `ceil(dim/8)^2 * 4`, the image already divided
     by libjpeg's largest scale denominator, and at the format's own maximum
     that is 8192 * 8192 * 4 = exactly the 256 MiB default. No JPEG the
     format can express can exceed it on this path, and it is unreachable
     BECAUSE `sourceSize` is set -- the option added to keep the decode cheap
     is the option that disarms the only bound Qt has. PNG, GIF and WEBP are
     refused by that same limit because their handlers decode full size and
     hand it the real number; JPEG is the one of the four the decoder can
     scale, which is the whole reason it is the one exposed -- and the bound
     covers all four anyway, because that asymmetry is upstream behaviour a
     dependency bump could end in silence.
     The bound lives in the HELPER (`write_logo`, `MAX_LOGO_SIDE = 4096`,
     `MAX_LOGO_PIXELS = 4194304`, `logo_dimensions` for all four types),
     refuses unless it can PROVE the file is within it, and the cached-file
     branch of `logos --fetch` proves a header before announcing a name,
     because the guide points an `Image` only at a name the helper announced
     -- FOR THE DIRECTORY IT ANNOUNCED IT FOR. That qualifier is the review's
     finding: `logoHave` used to be a bare set of names that survived a
     source switch while the directory under it changed, so the set is
     tagged with its directory (`Model.logoHaveSet(names, dir)`), derived
     through `Model.logoDirFor` at BOTH the binding and the tag (the first
     repair tagged with the cache directory and compared with the logos
     directory, and every slot was blank with 1,910 node checks green), and
     `Model.logoSlot` refuses a set for another directory. A byte cap
     (`MAX_LOGO_BYTES`) bounds the download and nothing the decoder does;
     the README used to present it as the protection.
     The gate observes the sink: `scripts/dev-harness/logo-scenario.sh
     check-tree` runs the shipping helper over a generated corpus and a QML
     `Image` probe under an address-space rlimit on the qml process alone
     (never a service-manager scope: the marketplace capability scanner
     reads that command's name as a capability, and a harness commit once
     turned the gate red with it while its own gate run, taken before `git
     add`, read clean). A skipped scenario is RED unless
     `LOGO_PREFLIGHT_SKIP_OK=1` says the machine cannot run it.
     The lesson (rule 15's shape, found by the parser lane): `MAX_LOGO_FILES`
     has the same property the byte cap had -- it bounds fetches per run, not
     the cache -- and is filed open as D-LOGO-12. A number that cannot fail
     for the thing it looks like it guards is the defect, whatever the number.
     **The same sink's other axis is what a PNG carries BESIDE its pixels**
     (D-LOGO-13, the maintainer's seventh finding, against 0.13.6 on #11315;
     fixed on `dev` 2026-10-15). zTXt, iTXt and iCCP are compressed, libpng
     inflates them while it reads the header whatever `sourceSize` says, and
     Qt keeps the text (`png_get_text` after `png_read_info` AND after
     `png_read_end`) and the profile. libpng 1.6.58's only ceiling is its
     compiled default, 8,000,000 bytes per chunk and 1,000 stored chunks per
     info struct, and Qt sets neither (read in the 6.11.2 and 1.6.58 sources
     and import tables, NOT measured, on purpose: the fix is judged by what it
     keeps and drops). So the helper caches a PNG only in a CANONICAL form,
     `canonical_png`: IHDR, PLTE, IDAT, IEND, and tRNS, gAMA, cHRM, sRGB at
     their spec lengths; everything else dropped; walked without inflating
     anything, every CRC checked, the IDAT bytes copied untouched, so the
     pixels are the provider's (observed: Qt draws both files identically).
     A file it cannot walk is refused (`logo_chunks`), and the cached-file
     branch announces a PNG only once it is canonical: rewritten in place
     (0600, atomically) or swept. JPEG, GIF and WEBP are left as they come:
     Qt reads no compressed metadata from any of them, so what it keeps is
     bounded by the file's own bytes. A picture already decoded by a running
     shell has paid; the restart is what clears it.
     **And a declared size is not the only number the decoder sizes from**
     (D-LOGO-14, the eighth finding, against 0.14.1 on #11892; fixed on
     `dev` 2026-10-16). Qt's GIF handler builds a ZERO logical screen from
     the first frame's left+width and top+height before it allocates, and
     the reader took each frame's size and ignored its offsets, so a 1x1
     frame at 8190,8190 under a 0x0 screen read as 1x1 and is an 8191x8191
     canvas, inside Qt's own limits. `_gif_dimensions` now returns the
     largest of the screen and every frame's right and bottom edge, and a
     zero screen or zero frame is unreadable, so refused. Rule 15 over the
     other three types, read in their sources and not run: none sizes from a
     field the reader does not read.
     **And the decoder's TIME has an axis of its own** (D-LOGO-25, the
     review's critic's question, measured by lane-p2b and fixed on `dev`
     2026-10-31): a progressive JPEG is decoded scan by scan and nothing but
     the byte cap bounded the scan count, at about 4.1 ms of CPU a refinement scan on
     the shell's image reader thread, which every asynchronous image in the
     shell waits behind. A JPEG with more than `MAX_JPEG_SCANS` = 64 scans,
     counted over the whole file, is refused at the gate and swept from the
     cache; the encoders measured write 6 to 10.
   - **The clipboard, as an INPUT that blocks** (D-CLIP-1). Every editable
     QtQuick `TextInput` subscribes to `QClipboard::dataChanged` at
     construction, and on the RELEASED Qt 6.11.2 that slot calls
     `QMimeData::text()`: on Wayland that is a synchronous read of the
     whole offer on the shell's main thread through a pipe with a 1 s
     per-read timeout, NO total byte limit and NO overall deadline, cached
     until the next offer. Any application's clipboard change is the
     trigger; no user action is needed. Measured 2026-10-11 on this machine
     with a throwaway client under the user's own compositor: one editable
     `TextField` grew by 238 MB within 600 ms of a foreign 100 MB
     `text/plain` offer; the same field `readOnly: true` grew by nothing; a
     window with no field created no pipe after the offer. Attributed by a gdb
     catchpoint on `pipe2`: `q_canPasteChanged -> QMimeData::text() ->
     QInternalMimeData::retrieveData`. Upstream added that read on
     2026-02-18 (`c82ef988`, in 6.11.2) and removed it on 2026-09-15
     (`7d0a433a`, after the cut; 6.12.1 carries the same change as
     `bcbfae67`, READ 2026-12-11), so the marketplace maintainer's "6.12
     path" had the versions inverted and the mechanism right. Raised on
     the verification request for 0.13.4, the sixth finding in five
     calendar days.
     `readOnly` is the one switch on the slot in every version, so the
     rule is: **while the plugin's form is open, no editable `TextInput`
     exists in the shell.** **[2026-11-06, D-DOC-36: on Omarchy 4.5.0 that
     half is no longer the plugin's to keep. The host's own keepLoaded menu
     mounts an editable `Ui/FilterInput` from shell start, so the shell reads
     every foreign clipboard offer whether or not this plugin is installed
     (the contract's D-CLIP-1 section; read in the host and in the Qt 6.12.0
     source, not measured on 6.12.0). The plugin's half stands unchanged:
     its own fields are never editable.]** **[2026-12-11, D-HOST-21: on Qt
     6.12.1, which carries upstream's removal (READ), an editable field no
     longer reads an offer by itself (measured, D-HOST-19 below), so the
     host's field reads one only when something is pasted into it.]** The
     form's fields are `readOnly: true`
     unconditionally; the plugin does the editing itself in
     `handleFormKey` over the model value (`Model.editInsert` and
     `Model.editDelete`, node-tested), and paste is the out-of-process path
     only: the helper's `clipboard` verb runs `wl-paste` as argv, reads at
     most 32 KiB (`MAX_CLIPBOARD_BYTES`, 8,192 characters at four bytes
     each) under a 5 s deadline, reaps the child even when the shell's
     watchdog SIGTERMs it, and prints one bounded reply, so the shell never
     holds more than that (the first version collected `wl-paste` whole in
     the shell and a user Ctrl+V over a 100 MB offer cost +298 MB, kept;
     measured, then closed). `readOnly` also closes the middle-click
     Selection paste, a second unbounded read on the same object (READ
     again at 6.12.1 on 2026-12-11; never measured). What it
     does NOT close, recorded rather than fixed: a left-button selection in
     a REVEALED URL field writes the raw URL to the PRIMARY selection
     (`mouseReleaseEvent` copies on every left release, no `readOnly`
     gate) -- user-initiated, pre-existing, and the password field is
     exempt because `copy()` is a no-op for `echoMode` Password. The
     stated loss: input-method composition (dead keys, CJK) does not reach
     a read-only field, so accents cannot be TYPED into the name field;
     ASCII typing and any paste are unaffected.
     **[2026-12-09, D-HOST-19 (its rig on dev; 0.22.0's notes say it): on Qt 6.12.1
     an editable field no longer reads a foreign offer by itself -- measured
     in clip-scenario's cage, +4 and +5 MB on a 25 MB offer where 6.12.0
     read all of it, which is what upstream's removal would give (checked
     in 6.12.1's source on 2026-12-11, D-HOST-21: it carries the removal as
     `bcbfae67`). The rule does not change: the plugin's
     fields stay read-only on every Qt, because older Qt is in the field and
     a paste still reads the whole offer in the process that asks (the
     rig's new control, a field that pastes as soon as it may: +72 and +78
     MB). The rig pins what the installed Qt does (P7), so a Qt that reads
     again is red.]**
     The lesson, which is D-LOGO-11's again one layer up: the host kit's
     `qs.Ui.TextField` is exposed in every host form too, and a Qt
     subscription made at construction is a sink opened by an object's
     mere existence, not by anything it is asked to do. Reported upstream
     to Omarchy and Qt with the measurements.
   - **The helper's XML parser** (D-EPG-6, the ninth finding, against 0.14.1
     on #11892; fixed on `dev` 2026-10-16), which is D-LOGO-11's shape in
     the helper: a parser that EXPANDS is a decoder, and its cost is not its
     input. ElementTree expands the entities a document declares in its
     internal subset, `MAX_SOURCE_BYTES` bounds the bytes in and not the
     text out, and an element is released only once it is complete. XMLTV
     declares no entity (the common `<!DOCTYPE tv SYSTEM "xmltv.dtd">` has no
     subset and passes), so `EntityRefusingReader` reads the prolog with its
     own expat parser, refuses any entity declaration, general or parameter,
     as `bad_xml` (one sentence, no URL), and hands ElementTree nothing until
     that parser has reached the root's start tag; no external DTD is read.
     It is the helper's only markup parser; the search is in QA-RESULTS.
     **[2026-10-31, D-EPG-15: entities were not the only expansion. expat
     copies an ATTLIST default onto every element that omits the
     attribute, so a small internal subset multiplied the document all the
     same; the reader now refuses ANY internal subset at the DOCTYPE's
     start, before a declaration in it is read, and keeps the entity
     refusal behind it.]**
   - **The core dump** (D-SINK-39, found by the lead reading F-HARNESS-45's
     evidence on 2026-10-25; fixed on `dev` 2026-10-26), which is the sink
     that opens when a child DIES rather than while it runs: the kernel hands
     the whole process image to systemd-coredump, which stores it under
     `/var/lib/systemd/coredump/` as `root:root 0640` with an ACL
     `user:<uid>:r--`, for two weeks by default (`/usr/lib/tmpfiles.d/
     systemd.conf` ages the directory at `2w`, applied daily by
     `systemd-tmpfiles-clean.timer`; this entry first said "no retention
     time", D-DOC-26), and the host's `omarchy-crash-watch` then posts a card whose click points an AI
     agent at it (`omarchy-agent-crash` -> the `diagnose-crash` skill:
     `coredumpctl dump` to a tempfile, `gdb ... bt`, "read the whole core,
     not just frame 0"). That reader class is the one D-SINK-9 closed
     `/proc/<pid>/environ` against by making the helper non-dumpable -- and
     the kernel sets dumpable back to 1 on every exec, so the shield reaches
     no child. Measured 2026-10-25, three runs, on a headless player started
     through `player start` and loaded through `apply_channel` with a
     synthetic userinfo credential and three header values, dumped by gdb's
     `gcore` while `time-pos` moved (no crash, no journal entry, no card):
     argv 0, environ 0, and the core held the URL's userinfo about a dozen
     times (12, 13 and 10 -- the playlist entry in the main heap, which is
     what `path` reads; the helper's own `loadfile` command text twice as
     received over IPC; the rest talloc'd and FFmpeg copies in the thread
     arenas) and every header value 3 to 8 times, among them the
     `set_property http-header-fields` command text and FFmpeg's `headers`
     string as sent. The counts are run-dependent, never a constant. No
     `Authorization: Basic` form, because FFmpeg builds it only after a 401
     challenge (read, not measured). Yama's `ptrace_scope` is 1 here, so
     reading a child the helper has double-forked away needs an ANCESTOR:
     the rig makes itself a child subreaper and execs gdb in place
     (QA-RESULTS "D-SINK-39").
     The lever is RLIMIT_CORE, the one setting that inherits across fork AND
     exec: `spawn_detached`'s grandchild sets it to (0, 0) as its last act
     before `execvp` (`disable_core_dumps`) [2026-11-14, D-SINK-102:
     `spawn_player` now, in the player it forks and in the relay it execs,
     which sets it again at its own start], and `read_clipboard`'s wl-paste
     -- the helper's only other child, holding the clipboard the form's
     paste path carries a provider URL through -- gets the same as a
     `preexec_fn`. Both halves, because anything in the child's own address
     space may raise the soft limit back up to the hard one and only
     CAP_SYS_RESOURCE raises the hard one; a `ulimit -c unlimited` in the
     session is what the child inherits, and (0, 0) replaces it. **The
     exec-time lever reaches only a player THIS helper starts**, and the
     detached player survives a shell restart by design, so after an
     upgrade the shell reattaches to an mpv the old code forked with the
     limit unlimited -- D-SINK-16's shape, missed by a rule-15 sweep that
     grepped for forks and found by the recheck. `resource.prlimit(pid,
     RLIMIT_CORE, (0, 0))` on a same-uid process works without ptrace
     (Yama does not apply), reads back (0, 0), and raising it again is
     refused with EPERM, so `limit_core_of` runs in `player probe` beside
     `migrate_tls` and in `adopt_or_spawn`'s adopt branch. With it
     systemd-coredump journals the crash and stores nothing (measured both
     with a probe and with one deliberate SIGSEGV of the fixed helper's
     playing mpv: `COREDUMP_RLIMIT 0`, no `COREDUMP_FILENAME`, the coredump
     directory unchanged -- and the card still posted, which is right: the
     user's player did crash). The tests ask the kernel, not the code:
     `/proc/<pid>/limits` of the stub player after the shipping verb, the
     stub wl-paste's own limits returned as the clipboard text, and a
     hand-started sleeper's limits before and after the adoption path.
     What remains, stated exactly: the journal entry (`COREDUMP_CMDLINE` is
     the launch argv, URL-free by S-03 and, since D-SINK-47 (2026-10-31),
     free of the user's mpvArgs tokens, which mpv reads from a file -- a
     player started before that keeps them until it is replaced, which on
     0.17.0 (2026-11-02) is the first reattach or channel
     change, or later where its channel cannot be put back; `COREDUMP_ENVIRON` is the shell's
     whole environment, never handed a URL on the player's Process;
     `COREDUMP_OPEN_FDS` is sockets and pipes by inode, so a `file://`
     channel would show its path; `COREDUMP_PACKAGE_JSON` present); the
     card and the agent, which then find no core; the cost, accepted by the
     owner on 2026-10-26, that a crashed player leaves no core for the
     user's own diagnosis either and no `mpvArgs` lever can restore it
     [a `play` into a never-probed pre-upgrade player is closed since
     0.17.0: D-SINK-70, 2026-11-02; the build gate refuses it and the
     start that follows lowers its core limit before its ladder]; the helper's own pre-shield
     window, a dump window of the same 22.9-40.1 ms; and the SHELL, which
     holds every source URL in its heap, is host-owned and dumpable, and is
     the same sink one layer up -- not ours to fix, reported upstream on the
     owner's word. The lesson, stated as the recheck corrected it: D-SINK-9's
     own docstring already knew a dumpable crash hands the environment to
     systemd-coredump, so the HELPER half was known; what nobody asked is
     that the shield dies at exec, so the CHILD half -- the one process that
     holds the credential longest -- was never covered. An enumeration over
     what a running process WRITES cannot see what a dying one hands over.
   - **Where provider data sends this machine** (D-SINK-40, -41, -42, -54,
     -57, -58; found by the whole-codebase security review of 2026-10-29
     and, for -54, -57 and -58, by the recheck of its fix; fixed on `dev`
     the same day). Every check before then was on the
     SCHEME of a URL, none on where it goes: a playlist's guide hint was
     fetched from any host with no click (its userinfo sent as a Basic
     login), every redirect was followed into loopback and the LAN, a
     channel could name a LAN device with an Authorization header, and
     `udp://0.0.0.0`, srt listener mode or a `localport` parameter made the
     player LISTEN on every interface. The rule now: a URL the user typed
     may reach any address on its first hop; a destination the PROVIDER
     chose (a hint, a redirect, a logo, a channel) may be non-global only on
     the playlist's own host -- on this machine its own host AND port -- and
     a logo never; except that a playlist which is itself local may list
     channels on the LAN, with a loopback relay's channels on this machine
     held to its own port. The helper checks the address each hop actually connects
     to (`DestinationPolicy` in `bounded_create_connection`), so rebinding
     cannot slip between check and use (through a proxy the target is
     checked by name, which is check-then-use, stated); provenance rides in the fetch
     environment beside `OMARCHY_IPTV_URL` (`Model.fetchEnvironmentFor`);
     stream URLs are gated at parse AND at play time; and a control
     character in a channel URL is refused, because a NUL made the gate and
     mpv read different hosts (D-SINK-54). What stays open is stated in
     docs/ARCHITECTURE-PLAYER.md 19.2 (a NAME that resolves into the LAN --
     mpv resolves it, not the helper -- an FFmpeg redirect, HLS segment
     hosts) and docs/ARCHITECTURE.md section 6 (a LAN device with a global
     IPv6 address counts as global). **[2026-11-05, D-SINK-82 and
     D-SINK-83: a guide hint that is a comma-joined list is read as its
     first entry in the shell, refused whole by the helper's fetch, and
     stored as its first entry alone; a hint or a logo whose value ran past
     where every earlier release ended it is stored only as its own piece,
     the text before that end, where 0.17.0 stored it (a trailing comma
     alone, or a hint's list opening there), and otherwise not at all; and
     one that holds a raw `"` or a `,` opening an attribute that holds a URL
     is never fetched, because a URL value kept whole to its run's end
     absorbs what follows it (the review's F1, its recheck and the final
     check, 2026-11-06); and a host
     of ONE DNS label the provider chose for a hint or a logo is refused
     before any lookup, on every hop, the hint's own playlist host
     excepted -- the username of a URL a space cut (D-SINK-34's class) is
     such a host, and the resolver is where it would go.]**
     **[2026-11-08, D-SINK-86, -87 and -88: what a host NAME may hold,
     asked before any lookup. A name holding `@`, `%`, `;`, `=`, `&`, a
     second `:`, whitespace or a Unicode Cf character is refused by both
     source validators and by the helper's connection layer on every hop
     (`host_name_refused`, judged as the request object holds the host,
     which urllib has percent-decoded), so a userinfo the provider spelled
     wrong never reaches the resolver; both state readers drop a stored
     source whose host holds one, and clear a kept source's guide URL whose
     host holds one, with no log line -- the owner accepted the drop for
     D-SINK-86's set, and on 2026-11-09 the fold's wider set, the
     guide-URL clear, which no cost sentence named until the review of
     3ba4044, and the six bracket and backslash folds D-SINK-92 added.
     [2026-12-13, D-SRC-78 (released in 0.22.1; the lead's call J45 under
     the owner's standing authority of 2026-11-09, which replaces these
     acceptances of the drop, so the owner can overturn it): no longer so.
     Both state readers keep such a source for repair, apart from the
     usable ones: nothing fetches, probes or plays it, Sources lists it as
     `Saved source` needing repair, and every save writes its address back
     unchanged; a refused guide URL is kept beside its source, which gets
     no guide until it is fixed or emptied. docs/ARCHITECTURE-SOURCES.md,
     "Sources kept for repair (D-SRC-78)".]
     A channel's stream address meets the same predicate before the
     player is handed it, at the parse and at play, in every reading the
     player could take: the authority's host[:port] in SR15's form (a
     bracket only as a leading IPv6 literal's pair, a port of digits; a `[`
     in the userinfo makes urlsplit read `v1.evil]x` as a host), mpv's
     percent-escaped copy for http, https, mms and mmsh, and every entry of
     udp's and rtp's `sources` and `block`, which FFmpeg resolves by name
     (rtp at both its decodes), under every name FFmpeg reads as one of
     them: it reads a query name up to a decoded NUL, so `sources%00x` is
     `sources` -- the same reading had let `mode%00=listener` and
     `localport%00=` past D-SINK-42's listening rule since 0.16.0 -- and a
     decoded list holding a quote or a backslash (av_get_token's quoting),
     a bracket (an entry reaches the resolver as it is, so a bracketed
     literal is a name) or a NUL (where FFmpeg's C string ends the list) is
     refused whole (the review of 3ba4044). So a stream host's FORM is judged before mpv
     looks it up; where a well-formed name resolves -- the LAN or not --
     stays open as above, and so do names a stream server's answer chooses.
     And the platform rewrites a name between the check and the lookup:
     CPython's socket encodes a str host with the idna codec, whose
     nameprep (B.1 removal, B.2 case folding, NFKC under Unicode 3.2) made
     `user<U+FF1B>sid.test` the lookup of `user;sid.test`, so a name that is
     not ASCII is judged again in its NFKD form. Not NFKC, which the first
     fix used: composition only ever removes a refused character, and B.2's
     letter for the combining mark U+0345 kept a `=` that NFKC alone
     composed into U+2260 (the review of that fix). The suite holds the
     decomposed form's sufficiency over every code point instead of
     assuming it. FFmpeg hands the resolver a stream name's own bytes (read
     in n9.0.2's tcp.c and ip.c: no AI_IDN; the same in n9.1's, read
     2026-12-11), so this fold is the helper's
     own lookups' and the validators'. And since 2026-11-09 a channel from
     a playlist that is not local is refused at the parse and, cached, at
     play when a host it names -- its authority's, or a udp or rtp source
     entry -- is one label, as a hint or a logo is (D-SINK-89; the
     playlist's own host excepted, a typed `--url` never asked), and a
     bracket in a name is refused on every hop and by both validators,
     written or folded, because http.client keeps `[::1]x.test` whole,
     from a request for `%5B::1%5Dx.test`, and the resolver would be handed
     it (D-SINK-92), and so is a backslash, which systemd-resolved reads as
     an escape (`a\058b.test` is the label `a:b`, `user\.x` one label).
     Their lesson: a codec the platform
     applies on the way to the resolver is a reader too, a fold that
     composes can hide what one that decomposes keeps, and a library that
     decodes a name into a C string reads it only up to its first NUL.]**
     **[2026-11-13, D-SINK-101, raised by the marketplace maintainer on
     #14817 against 0.19.0: "where a well-formed name resolves stays open"
     was the defect. A remote playlist named a dotted host of its own whose
     DNS answered 127.0.0.1 or the LAN, and the player sent its requests
     there, no rebinding needed. Now the helper looks a cached channel's
     host name up itself before the player is handed it (`player_target`,
     last, `stream_lookup_refusal` through `resolve_within` under 3 s) and
     judges every address the answer holds as it judges a literal -- the
     playlist's own host is asked too, and held to the class its fetch
     connected to, because one record set on the provider's own name, a
     loopback address beside a public one, let the fetch fall through to
     the public address while the player tried loopback first (the review
     of the first fix); one
     refused address refuses the channel, and a name it cannot look up in
     time is refused too (`unchecked_address`), or a slow answer to the
     helper and a fast one to the player would be a free pass. It asks
     the name as the player asks it, a name that is not ASCII as its UTF-8
     bytes with no idna codec. What stays open: the player resolves the name
     again, and a name that answers it differently a moment later (DNS
     rebinding) is not caught, because the helper cannot pin the address
     without breaking an https stream's certificate check; an HTTP redirect
     the stream server sends, and HLS and DASH segment hosts, which FFmpeg
     follows itself; and a proxy, which resolves the name on its own side.
     The lesson: a check on what a string SAYS is not a check on where it
     GOES, and a residual stated about the second question is the next
     finding about it.]**
     **[2026-11-14, D-SINK-102, raised by the marketplace maintainer on
     #14290 against 0.19.1: the open items above -- a name that answers
     the player differently a moment later, an HTTP redirect the stream
     server sends, HLS and DASH segment hosts -- are closed for a playlist
     that is not local by the relay the player is pinned to, which judges
     every connection against the address it connects to; see "The
     relay" below. What stays open of them is the user's own proxy, which
     resolves a target on its own side.]**
     **[2026-11-16, round 5 of the security review (D-SINK-112 to -119):
     what an address may HOLD, read once. Both validators read an http(s)
     authority with one reader per mirror (`read_authority`,
     `Model.readAuthority`) and refuse what the helper's URL library
     cannot read -- a character whose compatibility form is `/`, `?`, `#`,
     `@` or `:` anywhere in it, a `[` or `]` in the user information
     unless the host is a bracketed literal, a bracketed host that is no
     IPv6 address -- where every fetch of one had ended as an internal
     error quoting the authority, user information included (D-SINK-115).
     A host name holds, in ASCII, letters, digits, `-`, `.` and `_` and
     nothing else, as written and in its NFKD fold, no invisible character
     (Cf, Unicode's default-ignorables, stringprep's B.1) and no code point
     whose NFKC form is another (a look-alike of the name it folds to), and,
     by the owner's decision of 2026-11-17, no code point the idna codec's
     case folding writes as another name -- the sharp s, the final sigma,
     U+0345, the Greek letters with a subscript iota, 67 in all
     (`HOST_CASE_FOLD_RANGES`, which the suite recomputes from nameprep):
     `stra<U+00DF>e.test` was shown in Sources and fetched as
     `strasse.test`; a stored source holding one is dropped on load, as
     the decision of 2026-11-16 drops the other shapes; a port at the
     connection is one to five ASCII digits
     up to 65535, after a name or a bracketed literal, on every hop before
     any lookup (D-SINK-116, -117, -119). The first hop of the playlist,
     guide and probe fetches sends the host's A-label -- the name CPython's
     socket already hands the resolver, so no new name reaches it -- and a
     host the codec refuses is refused before any lookup; a later hop whose
     host is not ASCII (a redirect's, which urllib percent-decodes) is
     refused at the connection (D-SINK-119). [2026-12-13, D-SRC-78
     (released in 0.22.1; the lead's call J45 under the owner's standing
     authority of 2026-11-09, which replaces the owner's decision of
     2026-11-17 to drop): a stored source holding a case-fold code point is
     no longer dropped on load; it is kept for repair, as every refused
     shape is.] A
     refusal of a destination the provider chose (a redirect hop, a guide
     hint's hop, a proxied target, a cached channel's literal) names no
     host, and the player's status reply names none of the playing address
     (D-SINK-113, -114). The logo survey, its slot and its fetch read a
     logo's address one way (D-SINK-112), and every host is lowered with
     the capital sigma folded first, because the shell's engine applies no
     final-sigma rule (D-SINK-118). A stored source holding a newly refused
     shape is dropped on load, as D-SINK-86's were: the owner's own
     decision of 2026-11-16 (the look-alikes the lead's call beside it).
     [2026-12-13, D-SRC-78 (released in 0.22.1; the lead's call J45 under
     the owner's standing authority of 2026-11-09, which replaces that
     decision and the look-alike call, so the owner can overturn it): no
     longer so. The marketplace maintainer found on #18100 against 0.22.0
     that the drop on load was an erasure at the next save, URL and
     credentials included. Such a source is kept for repair and its guide
     URL kept beside it; still dropped on load are only an entry that is
     not an object, has no usable key or no address text, is longer than
     4,096 units, repeats a kept key or an earlier usable address, or is
     past the fiftieth. The lesson: a refusal at a READER of the user's own
     file is an erasure at the next writer; keep what is refused, fetch
     none of it, and ask what the writer writes.]
     The lesson: a validator that accepts what the next reader cannot read
     is a second grammar, and that reader's refusal sentence is a sink.]**
     **[2026-12-18, D-SINK-133 (released in 0.23.0; the lead's calls J139
     to J185 and J188 to J191 under the owner's standing authority of 2026-11-09): a reader
     that names a host of a source address for display asks the source
     validator itself and names none from text it refuses -- a host reader
     answers "", a source label `unknown source`, a derived label ""
     (`source` once unique) -- whoever calls it, and the validator's kind,
     never the caller's, picks its branch; so a failure reply names none on
     any code, a typed address over 2,048 characters included (D-SINK-135).
     A free-text redactor withholds a run whose host and port, as written
     after the user information and cut at a slash look-alike, the
     authority reader refuses. D-SINK-34 is narrowed, not closed: a digits
     or empty password head still prints the user name, and the tail after
     the delimiter. Open beside it: D-SINK-136, D-SINK-137, D-SINK-139,
     D-SRC-94, D-SRC-95. [2026-12-22: D-SINK-137 and D-SINK-139 fixed on
     dev (the free-text round; the lead's calls J271 to J320), released in 0.23.0.]
     The lesson: a reader its caller must
     remember to guard is a sink waiting for its next caller; let the
     reader ask the question the fetch asks.]**
     **[2026-12-12, D-SINK-129 (released in 0.22.0; the lead's calls DL1
     to DL3 under the owner's standing authority of 2026-11-09): an IPv4
     literal followed by one dot (`239.255.0.2.`, `127.0.0.1.`) is refused
     as a host by both validators, the connection layer, the relay's
     target reader and the stream gate. `host_class` drops the dot and
     reads the address; glibc reads a name to look up. The stream gate's
     two fast accepts took the shape as plain characters and were found
     only by the new stream rows: a shortcut in front of a predicate is a
     second copy of it, so a new refusal is shown red through the
     shortcut too.]** **[2026-12-13, D-SRC-78 (released in 0.22.1; the
     lead's call J45 under the owner's standing authority of 2026-11-09,
     which replaces DL1 to DL3's drop on load): the refusal stands; a
     stored source or guide URL of the shape is no longer dropped on load
     but kept for repair, never fetched. 0.22.0 erased it at the first
     save, and the maintainer blocked 0.22.0 on #18100 for it.]**
     **[2026-12-12, D-SINK-126 (released in 0.22.1; the lead's calls J29
     to J44 under the owner's standing authority of 2026-11-09): a
     loopback playlist's port is held with its transport. A port number is
     two services, one per transport, so `srt://127.0.0.1:<the relay's TCP
     port>` was the playlist's own port to the gate and the player sent
     SRT handshakes to whatever listens on UDP there. Every stream scheme
     has its transport in one table (`STREAM_SCHEME_TRANSPORTS`), and a
     loopback source's channel on this machine passes only at its port
     over TCP: at the parse, at play from a cache (the scheme read in
     lower case, however it is written), and for an address a name answers
     at the helper's play-time lookup. The relay rig's R29 watches the
     literal at a UDP socket; the name's answer is held by call. Not held:
     a local loopback relay's rtmp, rtsp or srt channel named by a NAME is
     handed to the player with the name, unpinned, so a name that answers
     the player differently a moment later is past the port and the
     transport both -- a local playlist's existing residual
     (docs/ARCHITECTURE-PLAYER.md 19.2 (a) and 20.9), not widened; by call
     and by reading, no name was looked up. The lesson: where a number
     stands for a service, say which transport, and ask it at every place
     the number admits. Open beside it: D-SINK-130, D-SINK-131.
     [2026-12-15: both fixed on dev (the daily run; the lead's calls J98
     and J99), released in 0.23.0.]]**
     **[2026-12-15, D-SINK-127 (released in 0.23.0; the lead's calls J102
     to J117 under the owner's standing authority of 2026-11-09): what a
     stream address may ask the player to HOLD. FFmpeg reads a udp
     address's `fifo_size` and an srt address's `ffs` from its query,
     after every option the player is given, so none can lower them (READ
     avio.c:432 then 454), and allocates by them: udp's ring is
     `fifo_size` x 188 bytes with no check (READ n9.1 udp.c:715-741,
     925-927), up to about 2 GiB, mapped whole at open and resident as the
     stream writes it (measured once by hand at 200,000 packets). One
     budget, `STREAM_BUFFER_BYTES`
     = 200 MiB, mpv 0.42's own default cache, bounds them at 1,115,506 and
     139,810 (x 1,500, the largest MSS; libsrt keeps about 117 bytes more
     beside each packet it holds, so srt's full buffer is about 216 MiB,
     measured); every such pair the address carries, under every spelling
     FFmpeg reads as the name and some it does not, decoded once, must be
     1 to 12 ASCII digits no larger, so `max`, `1e7`, `10M` and FFmpeg's
     other expressions are refused, and a channel past it is refused, never
     rewritten (J102). From every playlist, a file and the LAN included,
     at the parse (reason `buffer`, counted in its own sentence, asked
     last and outside the parse's memo) and at play from a cache
     (`unsupported_scheme`, which holds an older cache; `DESTINATION_RULES`
     stays 6). A typed `--url` is the user's own and is not judged (PO-5).
     An rtp channel is not judged by it: the udp address rtp builds is held
     by D-SINK-87's name rule and the listening rule, which refuse a
     `sources`, `block` or `localaddr` that would carry the option into it,
     so relaxing either rule is a change to this bound.
     srt's `rcvbuf` is bounded through `ffs` only while FFmpeg sets the
     window first and libsrt clamps to it (READ libsrt.c:354 then 364,
     socketconfig.cpp:68-70, 146). The relay rig's R30 watches the ring in
     a real player. The board row's premise that large values are common
     in real playlists was wrong (J114): the lists the round counted carry
     none; ffmpeg command lines do. The lesson: a number in an address is
     an allocation the provider makes in this machine's memory; ask what
     each number SIZES, not only where each name points. Open beside it:
     D-SINK-134.]**
     **[2026-12-19, D-SINK-136, D-SRC-95 and D-SRC-97 (released in 0.23.0;
     the lead's calls J192 to J217 under the owner's standing authority of
     2026-11-09): what a host name may hold beyond ASCII is a class, not a
     list. A name holds, beyond ASCII, only a letter, a mark or a digit --
     the General Categories both engines' Unicode data know, with RFC
     5892's exceptions, less its ignorable blocks, Old Hangul jamo and the
     overlay marks -- read into one literal table (`HOST_LETTER_RANGES`,
     held to Python's and node's data, the shell's engine held to node's
     answers) and asked of the name as
     written, never of its NFKD fold, where every Hangul syllable is jamo.
     The source validators, both state readers (a saved source or guide
     address so written is kept for repair, D-SRC-78), the stream gate at
     the parse and at play, the relay's target reader and the free-text
     withholding ask it, and the connection layer asks it on every hop as
     the second layer. A division slash (U+2215), a fraction slash
     (U+2044) or a big solidus (U+29F8) has no compatibility form, so the
     fold tables missed it, and a URL whose path was written with one made
     its user name and password part of the host: the fetch handed the
     resolver its A-label, whose ASCII letters Punycode writes first and
     in clear, and a playlist's rtmp, rtsp, srt or udp channel handed the
     play-time lookup the name's UTF-8 bytes (OBSERVED with stand-ins).
     Still accepted: letters that look like delimiters (D-SINK-142): a
     slash-shaped letter in the first `/`'s place hands the resolver the
     A-label with the user name in clear, and in the place of each `/` the
     password too (corrected 2026-12-20, J265), and a refusal now
     says to type the delimiter a look-alike stands for, because "write it
     in its xn-- form" made that A-label (J225). And a `file:` address is
     accepted only when the cli gate reads its decoded path back as
     itself: a path starting `//` was saved as text the gate refuses, and
     one ending in a space as another file; of a STORED path, only a bare
     or `~` one whose last character is an edge the gate takes names
     another file and is kept for repair, its guide too (J226). And the
     helper measured a typed address after a cut that drops a whole
     surrogate pair, so 2,050 units ending in an astral character passed as
     their first 2,048 (D-SRC-100, J227): measure before you cut. The lesson: a
     list of look-alikes is the shape of the last finding; ask what the
     next reader accepts as a name, compute that from the platform's data
     and refuse the rest, and ask a validator's output whether the next
     reader reads it as itself.]**
     **[2026-12-20, D-SINK-142 and D-SINK-140 (released in 0.23.0; the
     lead's calls J241 to J266 under the owner's standing authority of
     2026-11-09): letters that look like delimiters are no longer all
     accepted. A host letter whose Unicode confusable skeleton (UTS #39,
     nonspacing marks removed) is a string of `/ ? # @ : [ ]` -- 12 at ICU
     78.3 -- sits in a literal table in both mirrors, held to the system
     ICU at gate time by the delimiter look-alike guard, which asks ICU
     under gdb. A Restricted one (8) is refused in any host; an Allowed one
     (U+30CE, U+4E3F, U+0903, U+0A83) in a run that holds an ASCII letter or
     digit, a run ending at any ASCII character but a letter, a digit or
     `_`, asked of the name as written and as lowered (U+0130 lowers to `i`
     and a mark, J259). So
     `cdn.example.test<U+30CE>usertoken<U+30CE>passtoken` is refused before
     any lookup and `<U+4F8B>.<U+30D4><U+30A2><U+30CE>` is kept. The label
     reader folds the 85 code points whose
     skeleton is a string of the delimiters it reads, before and after its
     NFKD -- the Allowed code points of the letter class in its table (seven)
     only after it, in that context -- and asks the fold as it was before
     beside it, so the new fold only adds readings (J260). Still accepted:
     an Allowed one in a run with no ASCII letter or digit, letters and
     marks drawn like a delimiter that ICU gives no delimiter skeleton, and
     a typed xn-- A-label (D-SINK-144); RFC 5892's CONTEXTO code points
     (D-SINK-145) where D-SRC-99's codec rule does not refuse them. Open beside it: D-SINK-143, D-SINK-146, D-SINK-147.
     [2026-12-22: D-SINK-143 and D-SINK-147 fixed on dev (the free-text
     round; the lead's calls J271 to J320), released in 0.23.0.] The
     lesson: data the runtime lacks ships as a literal held to its source at
     gate time; a context rule is counted over real text before it is a
     rule; and a fold that replaces a character takes a reading away unless
     the old reading is still asked.]**
     **[2026-12-22, D-SINK-137, -139, -143, -147 and -148 (the free-text round,
     released in 0.23.0; the lead's calls J271 to J320 under the owner's
     standing authority of 2026-11-09): the free-text redactors read every text
     twice, as written and with its `/`, `:` and `@` decoded once from their
     percent, numeric-entity, backslash-u and named-entity spellings and JSON's
     escaped solidus, and folded from 31 look-alikes, a numeric entity of a
     look-alike but the slash letters decoded to it and folded by its rule. The look-alikes are the
     label table's entries whose fold holds `/` or `:` (U+2A74, whose skeleton
     is `::=`, folds to `:`, since its `=` ended a URL's mark), and the code
     points whose NFKD is one of the three, less the eleven one-slash
     look-alikes the mark reader already reads. A colon look-alike folds only
     after an ASCII letter, digit, `.`, `_` or `-` (U+0903 and U+0A83 after a
     letter or digit only) and before printable ASCII other than `@`, or before
     another colon look-alike; an at look-alike only before an ASCII letter, a
     digit or `[`; a slash letter (U+30CE, U+4E3F) only in a run holding an
     ASCII letter or digit and beside printable ASCII, since a Japanese title
     holding two of them after an ASCII word was withheld whole. The redactors
     withhold what the second reading adds, mapped back to the text's own
     offsets, and print nothing of it, so an address whose `//` is written in
     an escape the fold decodes, or as one code point drawn as two or three
     slashes, is withheld whole, host included, where the plain spelling shows
     its host; one written with two of the eleven one-slash look-alikes the
     mark reader reads, or with a colon look-alike written as itself before
     plain slashes, prints its host as the plain spelling does (the fold's own
     one-slash look-alikes doubled in their context, and a colon in an escape
     it decodes, are withheld whole).
     A printed host is the run's host only when its at-sign reading -- `@` in
     the spellings its alternation names, `%2540`, `&amp;#64;` and the
     backslash-x spelling among them -- names the same; otherwise it is
     withheld; an escape built from an encoded `&` or `%` (`&amp;commat;`,
     `%25%34%30`) or the braced backslash-x spelling still prints a user name
     after a slash look-alike, never the password. The precheck counts any
     character outside ASCII as a URL's colon, since the mark reader takes any
     stand-in for one, and any `&#` as a possible delimiter, and asks a URL
     only of a text holding an ASCII letter. Still printed (D-SINK-150): a
     look-alike outside its context, an invisible character beside it or a
     third wide colon look-alike in a row (U+FF1A, U+11DD9) included; the
     spellings the fold does not decode -- an escape inside an escape, the
     backslash-x spelling, the octal, braced and capital-U backslash
     spellings, `%u0040`, a look-alike in percent-encoded UTF-8, a named
     entity of a look-alike, a numeric entity of a slash letter -- but where a
     printed host's at reading takes them, so an address whose `:` or `//` is
     so written prints whole, path included; and one U+29F6, as its twin
     `http:/host` is. The helper's parse-time cutters and fold_space ask the
     fold's reading too, mapped back, so they keep whole what it reads, as
     they keep the text's own reading (D-SINK-34's space, D-SINK-154's inner
     quote and D-SINK-155's delimiter in a user name aside); past a cut's
     window it is asked by spelling only (D-SINK-149 and D-SINK-153, released
     in 0.23.0). On the guide's worst shape measured, a description with a
     hot character in every stretch, that costs about 10.2 s at 4 MiB against
     95c9af1a's 8.3, about 163 s at the 64 MiB cap INFERRED, beside the
     watchdog's 180 (D-SINK-152). A sink that deletes a control before it
     redacts -- a notification's name and reason, the player's title, the
     helper's messages -- reads, besides the stand-in text it redacts, the
     text as written and the text with its controls deleted, each with its
     fold, and withholds what they withhold, less an extra that only repeats
     what a URL of the stand-in text already does not print, so it can
     withhold a little more than the guide row; and a label's own input, the
     Sources form's paste and `sources add` or `sources edit --label`, writes
     `;` where a deleted control would join two digits of a numeric entity,
     unless that takes away a reading the pasted text has, while the state
     readers keep the plain deletion (D-SINK-156, D-SINK-160 and D-SINK-161,
     released in 0.23.0; D-SINK-158 and D-SINK-159 open; the corpora it was
     measured on are in docs/QA-RESULTS.md, "The D-SINK-156 round"). It costs
     up to about 11 times on a dense shape of controls, at most about 430 ms
     for 65,536 units of the worst shape measured in Qt's engine, and a label
     pasted with controls inside numeric entities at most about 100 ms at the
     clipboard's cap of 8,192 units, once per paste, against under 0.5 ms
     before; text with no control costs what it did. A `t:` id's credential
     test asks the id as written
     and as the fold writes it, and both state readers delete what it
     refuses (D-SINK-151, the owner's decision of 2026-12-22 on the lead's
     recommendation); a later change to the fold that moves the
     withheld-ids fixture's superset counts deletes stored ids, so it waits
     for the owner's word (J338). [2026-12-22, D-PERF-14 (released in
     0.23.0; the lead's calls J342 and J359 under the owner's standing
     authority of 2026-11-09): Qt's engine runs `replace()` with a function
     argument super-linearly in its matches, and an exec loop's garbage goes
     uncollected until a later, slow collection, so the fold walks a text of
     at most 4,096 code units with `replace()` and a longer one with an exec
     loop; time a JavaScript walk in V4, never in node alone.]
     And the second reading costs: a 4 MiB guide of a provider's worst
     description parsed in 8.53 s against 5.30 (separate runs, one each),
     about 136 s against 85 at the 64 MiB cap, linearly, beside the EPG
     watchdog's 180 (OBSERVED at 4 MiB only; D-SINK-152, open). The lesson: a precheck in front of a second
     reading is a second copy of that reading's grammar; hold it to the reading
     by generation, not by the shapes the design had in mind.]**
     **[2026-12-25, D-SINK-154 and D-SINK-157 (the attribute-cutter round,
     released in 0.23.0; the lead's calls J600 to J627 and, in the settle of
     its review, J650 to J672, under the owner's standing authority of
     2026-11-09): D-SINK-154's inner quote is no longer aside. A quoted
     attribute value whose closing quote stands inside a credential closes
     at the next quote, when what follows the old quote is no `,`, U+0020
     or key, the next quote ends at a `,`, whitespace or the line's end
     with no U+0020 before it, the value so closed holds the credential
     across the old quote, and a host follows its at sign; the title is
     kept where that quote is the credential's own. It need not be: a
     one-word title's last character, a second inner quote after a host,
     or the next attribute's opening quote closes the value too, each a
     row of the fixture. And the three readings the cutter asks of a bare
     value -- the narrow mark, the D-SINK-95 reading, the fold's -- are
     each asked and the furthest end taken, where they were asked in turn
     and a scheme-less mark hid the URL a later reading finds. Three, and
     not every reading a sink takes: the text with its controls deleted,
     which the deleting sinks read since D-SINK-156, is not asked, so a
     value whose first URL ends at a TAB, VT, FF or CR stays cut there
     whatever follows, bare and quoted, and at the player's title the
     stored row shows what the value uncut would not (D-SINK-173, open:
     2,880 of the bare family's 20,208 lines, 192 of the quoted family's
     18,112). Left beside it: a `,` or a key and `=` after the inner
     quote, a one-label host, a second inner quote before the at sign, a
     next quote glued to more text or no later quote on the line
     (D-SINK-170, accepted); a U+0020 between the credential's host and
     the closing quote (D-SINK-174, open); a value cut after its
     credential's at sign (D-SINK-171) and a host that a `;` follows
     (D-SINK-172), both open; and D-SINK-34's space. And where a value
     left cut is a guide hint or a logo, the piece is stored and fetched,
     for a `user:password@` login at an address whose host is the user
     name and whose port is the password's digit head (D-SINK-175, open;
     there before the round and closed for the shape the gates admit;
     held by call at the logo survey and the shell's hint verdict, no
     fetch run). None of 101,605 ordinary lines moves; 372 of 158,193
     built in the rule's own shape do. The lessons: readings asked in turn
     are a rule nobody wrote down, the order; ask each reading the cutter
     has and take the furthest, and put a precheck in front of one only
     where a test can force it open. A rule that grows a value is judged
     on the ordinary lines nearest its shape, counted, before it is judged
     on the leak. "Prints the same uncut" is a claim about ONE sink: count
     what a rule leaves sink by sink, never as a union over sinks, and
     hold it by a test that hands the uncut value to the same sink. And a
     zero from a family that cannot produce the thing is no result: before
     a census says "none at this sink", ask whether one of its lines could
     show there on any tree.]**
     The lesson of the whole entry: a
     scheme allowlist answers "what kind of thing is this", never "where
     does it go", and the second question is the one a provider abuses.
   - **What a stream server's ANSWER opens** (D-PLY-44, D-SINK-55, -62,
     -64, -66; 2026-10-29). Every layer above judges the URL the helper
     loads; the server then chooses what comes back, and both mpv and
     FFmpeg open what that answer names. A plain M3U was expanded by mpv
     (now refused: `demuxer=lavf` on every load, the owner's decision); an
     SDP body behind an http URL made FFmpeg open rtp (closed by a pinned
     `protocol_whitelist`); an IMF composition or ffconcat answer made
     FFmpeg open `tcp://...?listen=1` assets, which a protocol list cannot
     stop because http itself runs over tcp (closed by a pinned
     `format_whitelist` of the sixteen formats IPTV carries, which FFmpeg
     copies into every nested context; read again in n9.1 on 2026-12-11,
     whose new `libcurl` protocol is off the pinned protocol list; a set
     `prefer_libcurl`, the key that chooses it, was measured failing
     closed there by the relay rig's R22, and is now refused in a token
     and removed by the read-back in any letter case, D-SINK-121). Three
     keys then reached past the
     token filter from the user's side (a token, mpv.conf or an adopted
     player): hls's dictionary-typed `seg_format_options`, which could
     rewrite both lists inside a segment (D-SINK-64); rtsp's
     `listen_timeout`, which turns on the listen flag and which the read-back
     removed only as an exact `listen` key (D-SINK-66); and FFmpeg n9.1's
     `prefer_libcurl`, which failed closed only by the protocol list
     (measured, D-SINK-121). **[2026-12-11, D-SINK-122 and D-SINK-123 (released
     in 0.22.0): and any key at all in another letter case. FFmpeg's
     options dictionary compares keys ignoring ASCII case while its
     options read a key by its exact name, so an `HTTP_PROXY` key
     replaced the relay's per-file proxy and the HLS demuxer's opens went
     around the relay (measured on dev; with mpv 0.41, where FFmpeg's
     http made those opens, 0.20.0 and 0.21.0 are INFERRED reached, and
     0.21.0 with mpv 0.42 was measured not reached), and a
     `PROTOCOL_WHITELIST` or `FORMAT_WHITELIST` appended after the pins
     at runtime by another client left FFmpeg NO list at all, whatever
     it held, while the exact-spelling read-back of 0.16.0 to 0.21.0 read
     the player as pinned (measured on libavformat and on mpv; end to end
     INFERRED). The token filter and the read-back judge a key by
     FFmpeg's own ASCII fold now, never a Unicode lower-casing, and
     remove it under its own spelling.]** **[2026-12-11, D-SINK-125 (released
     in 0.22.0): mov's `enable_drefs` opened the external references
     a provider's file names through FFmpeg's own opener with NO options,
     so with no proxy, past the relay, and `use_absolute_path` let one
     name any host, this machine's port 80 included (measured, relay rig
     R25); both are refused as tokens and removed before every load and
     on adoption. An opener handed no options carries none of the pins:
     ask which opens get the map, not only what the map holds.]**
     **[2026-12-15, D-SINK-134 (P4, open; the lead's call J112 under the
     owner's standing authority of 2026-11-09): an srt server's handshake
     answer sizes a list the player allocates and writes at connect -- its
     flight window, times two, times 12 bytes (READ libsrt 1.5.7
     core.cpp:4976, 5981). A stock libsrt listener sends at most 1,458,888
     (measured in an ffprobe caller: about +34 MB); a server that is not libsrt
     can send any 32-bit number (INFERRED). Not a number in the address,
     so D-SINK-127's bound does not reach it, no gate reads a handshake,
     and no memory limit is put on the player.]**
     Most of these were
     found while building or checking an earlier fix, and that is the
     lesson: **a protocol list bounds where bytes come from,
     not what a content-sniffed demuxer decides to open** -- ask which
     formats the library will accept, and enumerate the demuxers that open
     other URLs (docs/ARCHITECTURE-PLAYER.md 4.12.2) rather than the ones a
     reviewer happened to try.
   - **The relay** (D-SINK-102, 2026-11-14, the marketplace maintainer's
     finding on #14290 against 0.19.1; built on the `dsink102` branch,
     merged into `dev` on 2026-11-16, released in 0.20.0 (2026-11-22)),
     which is both the closure of the
     last open items of "Where provider data sends this machine" and a sink
     of its own. The player's http, https and rtmps connections go out
     only through a relay the helper runs as mpv's PARENT,
     `bin/helper/12-relay.py` behind the internal `player relay` verb (the
     player asks for SIGKILL when the relay dies, and the relay is a child
     subreaper) -- all but mmsh's and rtsp's HTTP tunnel's, which take no
     proxy option and are played only from a local playlist or a typed
     `--url`. A typed `--url` is relayed only for http, https and rtmps;
     its mms, mmsh and rtsp-tunnel connections, redirects included, stay
     direct, because it is the user's own URL (the CLI's PO-5 shape).
     `--http-proxy=http://127.0.0.1:<port>` opens the pin
     block with no credential, so on its own it denies everything, and
     each load the helper makes registers a token for that load's playlist
     rule over the relay's control socket and carries it as the per-file
     `http-proxy`. The relay judges every request and every CONNECT -- the
     stream, each redirect hop, each HLS or DASH playlist, segment, key and
     init section -- through `bounded_create_connection` against the
     address it connects to: a playlist's load by `stream_answer_refusal`,
     the play-time lookup's own per-answer rule (rule 12), and a typed
     `--url`'s by `DestinationPolicy` across all of its connections, the
     first hop's freedom only for a first connection to the URL's own host
     (and, on loopback, its port). So a redirect or a changed DNS answer
     cannot reach this machine or the LAN. FFmpeg resolves no proxied
     target (read in n9.0.2, and again in n9.1), and TLS stays end to end,
     checked against the name.
     The read-back holds mpv's `http-proxy` to the pin or the current
     file's per-file token form and refuses the load otherwise;
     `--http-proxy` and a `--demuxer-lavf-o` `http_proxy` key are refused,
     the second because mpv applies the demuxer's options after the
     network options (a plain mpv.conf line sent the HLS reopen past the
     relay, measured), in any letter case **[2026-12-11, D-SINK-122 (released
     in 0.22.0): FFmpeg's dictionary compares keys ignoring ASCII
     case and its http reads the option by its exact name, so an
     `HTTP_PROXY` key removed the relay's proxy (measured on dev; 0.20.0
     and 0.21.0 with mpv 0.41 INFERRED reached, 0.21.0 with mpv 0.42
     measured not); and a `--demuxer-lavf-o` token naming `libcurl` is
     refused, with `prefer_libcurl` removed at the read-back in any
     spelling, because FFmpeg n9.1's own libcurl protocol follows
     redirects inside itself, D-SINK-121]**. mpv's environment loses
     lowercase `http_proxy` and
     `no_proxy` (FFmpeg honoured a per-hop `no_proxy` past the option,
     measured); the relay chains to the user's own proxy by FFmpeg's rules,
     where a target is judged by name (the fetches' residual). rtmp, rtsp
     and srt never ask a proxy, so `player_target` hands them the literal
     its lookup judged (rtsp forced to interleaved tcp); mms and mmsh from a
     playlist that is not local are refused at the parse and at play; rtmps
     was measured relayed, and rtsps measured not to be, and it was never a
     scheme the plugin plays. The relay holds request lines and headers --
     credentials -- in memory, writes them nowhere, answers with no host in
     any refusal, runs non-dumpable with RLIMIT_CORE (0, 0), serves only
     peers of this uid (the proxy port by /proc/net/tcp, the control socket
     by SO_PEERCRED), and exits with its player. A player of this build
     whose relay does not answer reads `older`: replaced, never fed. Open:
     a user's `mpv` wrapper that exports a lowercase `no_proxy` or
     `http_proxy` for the real player hands FFmpeg what the spawn strips,
     and the read-back, which reads mpv's properties, cannot see it (the
     wrapper is the user's own code, PO-5's shape); a user's `mpv` wrapper
     whose CHILD is the real player survives a
     SIGKILLed relay with a dead proxy until it is replaced (a SIGTERMed
     relay kills what is left of its process group once its grace is over,
     so there only a real player that left the group, under a wrapper that
     calls setsid, survives), and an account
     that binds the freed port meanwhile receives its plain-http requests,
     credentials and the load's token included; the ten-second health
     tick does not ask the relay, so with no zap that interval is
     unbounded. **[2026-11-17, D-PLY-67: the tick's `status` now says
     whether the relay answers, and a relay-less player of this build is
     probed, then replaced or stopped as at a shell start, so with no zap
     the interval is one tick and the probe, and the hold's 15 s more when
     its channel cannot be put back; held by the service harness and the
     helper's tests, not watched on a real player.]** And the rebinding half is READ in FFmpeg's source and
     measured with literal targets only, never with a name resolved live.
     docs/ARCHITECTURE-PLAYER.md section 20 is the specification. The
     lesson: a check-then-use on a name is a residual the moment someone
     else does the use; the fix is to own the use, not to check harder.
     **[2026-12-11, D-SINK-124 (released in 0.22.0): http's `method` is
     written before the request target, so a CR LF in it -- which only
     another client of the player's socket can write -- rewrote a nested
     plain-http request's line (measured, relay rig R24); it is refused as
     a token and removed before every load and on adoption. The
     header-block keys (`user_agent`, `referer`, `content_type`,
     `headers`) stay allowed: a CR LF in them cannot move the first
     request's target, and the relay sends a kept connection's later
     requests only to the host and port it judged first.]**
   - **The player's configuration surface** (D-SINK-43, -44, -45, -46, -51,
     -52, -53, -59, -60, -61, -63, D-PLY-46; 2026-10-29). The TLS entry's
     "last word" was one token; the review and the rechecks of its fixes
     found that mpv.conf profiles,
     auto-profiles, the operation mode, built-in scripts (select, console,
     the controller's click commands), prefetch, `reset-on-next-file` and
     some thirty unreserved options each undid a layer or carried the URL
     somewhere. The owner chose pin-and-classify over a strict allowlist:
     every option a layer depends on is in a trailing PIN BLOCK after the
     user's tokens (and, where mpv takes it at runtime, set again on an
     adopted player; one whose per-file profile or `reset-on-next-file`
     could undo a pin is stopped); every one of the
     installed mpv's options is classified in
     `tests/fixtures/mpv-options.json`, which both mirrors' reserved sets
     are held to; and the gate's "mpv option guard"
     (`scripts/check-mpv-options.py`) goes red on any option nobody has
     classified, so the next mpv release cannot add an OPTION silently; a
     new behaviour behind an existing option, or a new FFmpeg key outside
     the TLS list, still needs a reader (D-SINK-64 and -66 were that shape;
     D-HOST-21's read round of 2026-12-11 was the reader for n9.1's two,
     `prefer_libcurl`, D-SINK-121, and `recursion_limit`; the first is
     refused in a token and removed before every load in any letter case,
     the second was recorded unclassified in the fixture's comment and is
     classified allowed since F-GATE-37).
     **[2026-12-11, F-GATE-37 (on dev; the lead's call E1 under
     the owner's standing authority of 2026-11-09): the mpv option guard
     also holds the fixture's `ffmpegSections` to every section a
     `--demuxer-lavf-o` key reaches -- `ffmpeg -h full`'s format, I/O and
     URL contexts, `-h protocol=X` for each protocol on the helper's lists
     and `-h demuxer=X` for each format on its format list, the lists read
     from the helper by call -- red on a key nobody classified, on a
     refused class no token word catches, and on a removed key the
     read-back does not remove. Since its round 2 (G8) it also holds each
     flags or unit-typed key's printed named constants, and the printed
     range and default of every key whose class rests on one, so a new
     behaviour behind an existing key is red when FFmpeg prints it as a
     constant, or as a held range or default; a changed default on a key
     that holds none stays green by design. A key `-h` does not print --
     an export, read-only or flag-less option, or one flagged for encoding
     only in a demuxer's class -- is held by name (16 entries of 11 names
     at n9.1, from an `av_opt_next` walk run once by hand); a NEW key of
     that kind, or a NEW named constant `-h` does not print under a
     classified key, still passes (F-GATE-38, open: nothing re-runs the
     walk). `rtsp_flags` stays allowed (G10): its listen bit binds nothing
     only while `rtsp_listen` asks tcp for 1000 times the demuxer's
     `listen_timeout`, which the read-back removes, and `tcp_open` returns
     the option parser's range error -- two FFmpeg source behaviours no
     listing prints, so the guard cannot hold them and the relay rig's R26
     observes them on every gate run instead: ffprobe alone and the
     helper's own `player start`, with the flag by name and by number,
     open no LISTEN socket and end at tcp's refusal of `listen_timeout`
     -1000, and so does a start whose mpv.conf sets `listen_timeout`
     beside the flag, because the read-back removes it (G12), beside a
     control that must listen (measured on n9.1 with mpv 0.42.0). R26
     speaks only for the FFmpeg and mpv installed where the gate runs,
     and the gate needs `ffprobe` for it. The lesson: a class can rest on
     source behaviour no listing prints; say which, and observe it at the
     sink.]**
     **[2026-12-11, D-HOST-23 (P3, open): on mpv 0.42.0 an `rtp://`
     channel no longer plays. mpv hands it to FFmpeg's rtp demuxer, which
     the pinned format list refuses, so it fails closed where mpv 0.41.0
     played it through its stream layer; udp and srt still play
     (measured). Whether rtp plays again is a separate decision, taken as
     its own round (the lead's call G11).]**
     **[2026-12-11, D-HOST-23 fixed (released in 0.22.0; the lead's calls
     J1 to J8 under the owner's standing authority of 2026-11-09): an
     `rtp://` channel plays again on mpv 0.42. The helper's own loadfile
     of one carries two lists for that file alone, the format list
     `rtp,mpegts` and the protocol list `rtp,udp` (`MPV_RTP_FORMATS`,
     `MPV_RTP_PROTOCOLS`), as its loadfile of an rtsp channel carries a
     protocol list. The pinned lists are unchanged and are the map's
     again when the file ends, so another client's plain load of an rtp
     address is still refused. The relay rig's R27 holds that at the sink
     on every gate run: the channel plays, holding two UDP sockets bound
     to its group and sending nothing (a playlist's `rtcpport` adds a
     third, bound to the group too, and one RTCP BYE from any sender on
     the group ends the channel: both MEASURED by the build's recheck,
     2026-12-12); the pins are back after the file;
     a plain load is refused. It speaks for the mpv and FFmpeg installed
     where the gate runs; mpv 0.41's route was read, not run. A per-file
     list makes a demuxer reachable from the map, so three things came
     with it: the rtp demuxer's `rtp_flags` is refused in a token and
     removed before every load and on adoption (as a number it reaches
     bits that are not that demuxer's own, and 4 faulted ffprobe under
     gdb), with `rtsp_flags` judged as before; the mpv option guard reads
     `-h demuxer=rtp`, a 28th section; and the stream gate judges the
     names that demuxer's second open cuts out of a `sources` or `block`
     value, 127 bytes a word, which no reading had judged. The lesson: a
     new route into a library is a new READER of every string the old
     route handed it; ask what the new reader does with each one, its
     limits included, before the first load. Fixed on dev since
     2026-12-12, released in 0.22.0 (the lead's calls J17 to J21 under the
     owner's standing authority of 2026-11-09): D-HOST-24, where a
     `player probe` while an rtp channel played read that file's own
     lists as a changed player, so the shell reloaded the channel at
     each reattach. The probe's read-back, and only it, accepts for the
     two list keys, both together, the pins or exactly the pair the
     helper's own load of the file now playing carries, read from the
     scheme of the player's `path` and nothing else of it; before a
     load the lists must be the pins, whatever is playing. R27 holds it
     at the sink: two probes while the rtp channel plays change nothing,
     and another client's wider list is still migrated. An rtsp file's
     wider protocol list is accepted the same way, and the rig's R28
     holds that on a playing rtsp file (the settle of the recheck, J22
     to J28); the shell's reload was READ, never observed. By scheme
     alone the probe also accepts those lists where ANOTHER client of
     the socket set them for a file of that scheme; the next load
     writes the pins first. Open beside it: D-PLY-111
     (every probe writes neutral header values over the playing
     channel's own; no effect seen on an open file). D-SINK-127 is fixed
     on dev (2026-12-15, the bracket under "Where provider data sends
     this machine"), released in 0.23.0. D-SINK-128 is accepted and said in the README.]**
     The lesson is D-SINK-2's, generalised: a DENYLIST of a program's options
     rots with every release of that program; a classification the gate
     checks against the program itself does not.
   - **The player's own stdout** (D-PLY-48, 2026-12-05), which is a sink
     the plugin READS. mpv 0.41.0 writes its messages there, and they hold
     the user's `mpvArgs` values in shapes nobody can list (measured: `The
     volume option must be ...: <value>`, `Option vf-add: '<value>' isn't
     supported.`, `Unknown profile '<value>'.`, `<file>:<n>: setting option
     <name>='<value>' failed.`); a value can be a header or a proxy with
     credentials. So nothing of that stream is kept as text. The helper
     reads it for the launch window only, on a pipe of its own, never
     stderr's, whose lines ARE quoted, and keeps of mpv's own `Error parsing
     option <name> (<phrase>)` line the option's name, when one of the
     user's kept tokens carries it, and a word looked up from the phrase
     (`drain_launch_stdout`, `ignored_mpv_args`). The pipe is closed before
     a channel is loaded. Anything more from that stream, a failed start's
     reason among it, needs a line shape read the same way, never a scrub
     of the text.
   - **The shell's console, through a Process that fails to start** (the
     helper-slot round, 2026-12-25; measured by the pre-cut review).
     Quickshell prints the whole command list of ANY Process that fails to
     start (`WARN: Process failed to start, likely because the binary could
     not be found. Command: QList(...)`, 700 times in the measurement), so
     every Process argv is a console sink, and reaches the journal where the
     shell's output does. D-SINK-48's sweep keeps every helper argv free of
     private values; a new Process whose argv carried one would print it
     whenever its start failed.
   - **The TLS key log** (D-SINK-185, 2026-12-26, the wide review of the
     0.23.0 release tree; released in 0.23.0; the lead's call J947 under
     the owner's standing authority of 2026-11-09). A TLS library writes
     each connection's secrets to the file `SSLKEYLOGFILE` names, and the
     player inherited the session's environment but for four names.
     Measured by the review's disk lens and its verifier with ffprobe
     (FFmpeg n9.1 on GnuTLS 3.8.14, the libraries mpv 0.42.0 links; no
     player was run): a credentialed https fetch with the variable set left
     five secrets in the file, 0600 under the player's umask of 077 and
     0644 under 022 (the rig removed the file first, so what a file that
     already exists gets was not measured), and with them a capture of
     that connection decrypts the request (inferred from TLS 1.3, not
     decrypted). Only a session that sets the variable was affected. The
     spawn now drops `SSLKEYLOGFILE` and, unmeasured beside it (GnuTLS
     3.8.14 holds only the first name), `GNUTLS_KEYLOGFILE`, from the
     player's environment and its relay's (`PLAYER_KEYLOG_ENV`,
     `player_environment`); the helper's own fetches do not read the name
     under `python3 -I` (observed by the verifier). The test asks the
     kernel: the stub player's `/proc/<pid>/environ`, and the relay's names
     at its exec. The cost, stated: a user who set the variable to debug
     TLS gets no key log from the plugin's player. The lesson: an
     environment variable a LIBRARY reads is a file sink the program never
     opened; ask what each inherited name makes a library write.
   - **The recording** (M2-06, built through round fin, 2026-12-26 to
     2026-12-30; the lead's calls J961 to J1141 under the owner's standing
     authority of 2026-11-09, and the owner's O7 and O8). The player that
     plays the channel writes the file itself (`dump-cache`, which the
     manual calls experimental); a keeper, an exec of the stub, holds the
     connection, so its death ends the dump. What each new surface may
     carry: the state line, the bar's tooltip and the passing line fixed
     words, numbers and the folder as shown; the accessible name
     `, recording`, never the folder; the card fixed words and numbers, no
     channel, file or path; the picture `record_osd_text`'s word and counts,
     no `$`; the IPC verb numbers, booleans and fixed words; the file name a
     channel part the redactor's reading passes whole, letters, digits,
     spaces, `-` and `+`; the keeper's argv and environment nothing private
     and no `OMARCHY_IPTV_` name. The two pins, O8's and J1137's, are the
     TLS peer entry's brackets. Open or accepted: D-REC-28 (J1136), a same-account swap of
     the path between the last check and the player's open (J1052), and the
     journal's open-file list naming a crashed player's recording. The
     lessons. J1108 made "the cache's end moved" mean "passed the highest
     end seen", so jitter stopped counting, and with it every clock after a
     provider restarted its clock: the recording read `recording` for good
     until a real player showed it (J1119). A rule that ignores movement the
     wrong way must say what ends the case where the stream only goes that
     way. And J1111 to J1125: each ending is told once, by the tokens
     already told, never by a memory a refusal can clear; and a verb past
     its watchdog is judged when its helper has gone, its late reply read
     as its own.
   When you add a sink, add it here.
6. Files the plugin writes: cache under `~/.cache/omarchy-iptv/sources/<key>/`,
   state at `~/.local/state/omarchy-iptv/state.json`, socket (and, since
   D-SINK-102, the player's relay's control socket `mpv.sock.relay`) under
   `$XDG_RUNTIME_DIR/omarchy-iptv/`. Modes 0700 for directories, 0600 for files.
   **[2026-12-30, the recording: a fourth root, the recordings folder
   `<base>/omarchy-iptv/` (the base `recordDir`, default `~/Videos`, the
   only base ever created), each recording made empty 0600 with `O_EXCL`
   and `O_NOFOLLOW` through the folder's descriptor before mpv hears its
   path; and four kinds of runtime file beside the socket, the record lock
   `mpv.sock.rec`, the record file, the last record file
   `mpv.sock.rec.last.json` and the intent files. A file that holds
   a byte is never removed or moved (J1003).]**
   **[2026-11-14, D-SINK-103: a file is made private BEFORE a write that can
   carry a credential, never repaired after it. The service's FileView
   (`atomicWrites`, Qt's QSaveFile) gives the new `state.json` the mode the
   old one had when the write opens -- its temporary too, from the link to
   the rename -- and the umask's to one it creates, measured under gdb
   (`scripts/dev-harness/spikes/state-private/`). So a 0644 file put back at
   the path, or behind the supported link into a folder other accounts can
   enter, held each new credential at 0644 for the 233-272 ms until the
   after-save `state mode` (raised by the marketplace maintainer on #14290
   against 0.19.1). Every write now waits for the helper's `state private`
   (0600 through the link, created 0600 when absent, a non-regular or
   foreign target refused) and is issued only on its confirmed reply; the
   after-save repair stays as the second layer. A writer of your own creates
   its file 0600 itself (`os.open(..., 0o600)` and an fchmod, as
   `write_text_atomic` does); a writer you do not control is asked how it
   picks the mode before it is handed the text.]**
7. Performance budgets: the guide opens in under 150 ms with a 10,000 channel
   cache, typing stays responsive, and the helper parses 10,000 channels in
   under a second.
8. ASCII only in `.js`, `.mjs` and `.py` sources. Nerd Font glyphs belong in QML, by
   codepoint, verified present in the installed font. `tests/test_glyph_font.py`
   asks the font fontconfig answers for `monospace` for every glyph of
   `Model.GLYPHS` and every private-use code point a shipped file names
   (F-GATE-33, 2026-11-30); a new glyph's entry carries its
   `// U+XXXXX nf-name` comment, which that test holds the escape to.
9. Never wait for the host to echo your own write back before updating your
   own UI. The Omarchy shell publishes a plugin's `barConfig` one write
   behind, so a plugin never receives the echo of its own settings write, and
   `updateEntryInline` returning `false` means "already stored", not
   "failed". Apply your own write locally in the same turn, drop that
   override as soon as the host reports any other value so external changes
   win, and keep the echo path idempotent. See the last section of
   `docs/OMARCHY-PLUGIN-CONTRACT.md`.
   Upstream confirmed and fixed this on 2026-10-11 (omacom/omarchy#11852 ->
   #15082, awaiting review): a host carrying it ECHOES the write at once.
   The rule does not change -- the override is dropped on any value but the
   pre-write one, our own echo included, so both hosts read the same -- but
   the harness fake models only the old host until D-HOST-4 is done.
10. A test double must never be more forgiving than the real thing. When you
   change a fake to match reality, prove it with counts: the suite must fail
   against the code that shipped the bug and pass against the fix.
   **[2026-12-25, F-HARNESS-176 (its stand-in on dev, the guide's own
   change released in 0.23.0; the settle of D-LOGO-28's review): a stand-in for QML bindings refuses what the engine
   refuses. Qt updates a binding one notification at a time and refuses to
   update one that is inside its own update (its `Binding loop detected`
   warning); the refused binding keeps its value and nothing asks it again.
   The node guide stand-in read Guide.qml's bindings live, so when a change
   handler set the guide's mode back inside the update that had just set it,
   the node rows read a dialog that closed where the caged key scenario's
   stayed up, counting for good, logos off. The stand-in now refuses a
   nested update as Qt does. Two things follow. A state change that answers
   a change handler is made in a turn of its own (a zero-interval Timer, the
   settle lane's call J736), never inside the handler. And
   `scripts/dev-harness/key-scenario.sh live`, which `check.sh` does not
   run, was the only observer that caught it: a change to Guide.qml's change
   handlers wants a caged run before it is called done.]**
11. Prove every new test catches something. Run it against the code as it was
   before your change and report both counts. When the code is new and there
   is no "before", mutate the shipping function instead: break one decision
   deliberately and show the test goes red. A test written after the code,
   never seen failing, is decoration. This found a real gap here: a router
   case that survived every mutation until a missing transcript was added.
12. A test that mirrors logic instead of calling it can pass while the
   shipping path is broken. If pure logic is stranded somewhere a test cannot
   reach, such as inside a QML component, lift it into the model and call it
   for real rather than reimplementing it in the test.
13. The rule about names applies to documents too, not only to code.
   Wherever two things are joined by a NAME rather than by a call, nothing
   verifies the join and the failure is invisible. A defect filed in prose in
   `docs/QA-RESULTS.md` and a row on the board in `docs/STATUS.md` are joined
   by an id, and for a long time nothing checked it: a lane already filed
   F-CHNO-4 saying the board was stale, the board was patched by hand, and 32
   more ids drifted off it afterwards, one of them a P2 that had been a
   release gate. `scripts/check-defect-ledger.py` now makes that join a call.
   When you invent a new cross-document id -- a ruling, a scenario, a defect
   -- either point an existing check at it or write one. An id that only a
   human is expected to copy is an id that will eventually stop being copied.
   The join has a second failure mode, and it cost more: a finding with NO id
   at all. A QA plan listed ten numbered, bold-titled, severity-graded
   findings under "Contradictions and gaps found while planning" on
   2026-09-14, and because a test-plan section number is not a defect id the
   checker never saw them. Three were fixed within the hour and read as open
   for eleven days; one was half done and read as done; one recurred in two
   shipped files before anyone noticed (D-REL-3). So: **a finding gets its
   `D-` or `F-` id on the day it is written**, `F-` when it is a finding
   rather than a defect (the checker treats them alike). The checker enforces
   the part it can see: under any heading that names findings, defects,
   problems, gaps, contradictions, issues or weaknesses, every numbered item
   that opens with a bold title must carry an id. A list that is genuinely
   not findings says so ON THE HEADING -- "(not defects)" or "no defect ids"
   -- so the exemption is visible on the line a reader sees first, not
   buried in a script. Do not route around the check by dropping the bold
   title; an untitled item is a remark, and a finding written as a remark is
   the same defect with worse odds.
   **[2026-12-07, D-DOC-33 (on dev): a living document's
   citation of a line of a file under /usr/share/omarchy is such a join,
   and `tests/test_host_citations.py` makes it a call. Write it `path:N`
   (or `path:N-M`, `path:N,M`) and give it an entry in
   `tests/fixtures/host-citations.json`: `expect`, what the sentence says
   the line carries, anchored so that its file moved two lines either way
   turns it red (`broad`, with its reason, is the one exemption; a short
   range can survive a one-line move); `readOn`, the older omarchy version
   a dated sentence names; `own`, where the name is also this plugin's
   file; or `quoted`, a line copied from a dated source. A bare `:N` that
   continues a host file named earlier in its paragraph is refused: write
   it as `path:N`. A number in one of the net's eleven line shapes near a
   host file's name ("line N", "(N)" after a name, "its N", a
   `sed -n 'N,Mp'`, a table cell, a wrapped number) is refused unless the
   manifest's `prose` map says what it is, never a host line. The shapes
   the net does not read -- a number after a function name, "at N",
   "N on <version>", and the rest D-DOC-43 lists -- are unchecked, so never
   write a host line in one. Not scanned: the records the manifest lists
   with a reason each and its two excluded files. Since D-DOC-45
   (2026-12-07, on dev) every file a release ships is scanned
   too, read from `ALLOWLIST`, so a host line in a shipped comment is
   written `path:N` and given its entry.]**
14. An acceptance criterion may not be a grep for the string the
   implementation was written to contain. Verify by calling the shipping logic
   or by observing the real sink. A rule that can be verified by neither is
   marked UNVERIFIED in the document that states it, and stays marked until
   something observes it. This project wrote accessibility rules from M0 and
   graded them with `grep -n 'Accessible\.' Guide.qml`, a test that cannot go
   red, so nobody noticed for months that NOTHING the guide declares reaches a
   screen reader (D-GS-3). The 17 executable assertions that existed all tested
   the string builders, proving a name composes correctly and never that it
   becomes a node. Applied retroactively this rule would have caught that, the
   credential leak on the same sink, and the row announcement, on day one.
15. When you fix a defect, FIND ITS SIBLINGS before you close it. Not the
   file you were in: every other place that does the same job, by the shape of
   the code and not by the name of the function. This project has now paid for
   the same omission three times, and the third was found by someone outside
   it.
   - F-RWD-22 softened an assertion in R10 that was asserting chance. Its
     twin in R11, one screen below, carried a comment saying the two were the
     same pair and kept the old assertion. Found when it flaked (F-RWD-26).
   - F-HARNESS-8 gave the scenario's own sweep a barrier because a transcript
     grepped straight back after a run can be short. The predicates in the
     same repository did the same read with no barrier. Found when it
     reddened the gate (F-HARNESS-15).
   - D-SINK-1 taught that the userinfo of a URL ends at the LAST `@`, and
     `redactUrls` and `validateSourceUrl` have cut it correctly ever since,
     with the lesson in a comment beside them. `hostPortOf` sat three
     thousand lines below with `[^@/?#]*@`, which cannot cross an at-sign,
     and put the password into the Sources row's host and default label. The
     marketplace maintainer found it in a shipped release (D-SINK-17), and
     1,890 node checks and 941 python tests were green: the defect was not
     missed by a weak check, it was never reached by one.
   The search is cheap and it is a GREP OVER SHAPE, which is the one job a
   grep is good at -- not "does this string appear", which rule 14 forbids as
   a criterion, but "where else does this pattern live". For a parser, the
   pattern; for a timing assumption, the other readers of that value; for a
   wrong default, the other places the default is taken. Write what you
   searched for in the write-up, including the places you cleared, so the
   next person inherits the search instead of repeating the defect.

## Never touch

- `/usr/share/omarchy/` is package-owned. Read it freely, never write it.
- `~/.config/`, `~/.cache/`, `~/.local/state/` belong to the user. Read only,
  unless the task brief explicitly authorizes a change, and then snapshot
  first and restore after.
- The installed plugin at `~/.config/omarchy/plugins/io.github.rmcdavid.iptv`
  is the user's live install. Do not modify it as a side effect of repo work.
  **Including by reading it.** Verifying that an install carries a change by
  importing its helper -- `SourceFileLoader(...).exec_module()` -- writes
  `bin/__pycache__/` into the plugin directory, which then shows as untracked
  in the very `git status` the next update depends on. Run the installed
  helper as a SUBPROCESS, the way the plugin itself does
  (`python3 <install>/bin/omarchy-iptv <verb>`), which compiles nothing.
  Done on 2026-09-27 and noticed only because the next update's
  pre-flight check found the install dirty.
- The owner's live PLAYER. A dev-tree helper is another build whenever its
  helper parts or manifest version differ from the install's (`player_build`;
  restart on adoption, 2026-11-02), which is nearly always. Run against the default socket
  (`$XDG_RUNTIME_DIR/omarchy-iptv/mpv.sock`), its next `play` is refused and
  its `player start` REPLACES the owner's running player. Never run one
  there: give it a scratch socket, the way every harness and rig does.

## Verify before you claim

```bash
./scripts/check.sh          # validate + qmllint + node + python + qml spec
node tests/Model.test.js
python3 -m unittest discover -s tests
QT_QPA_PLATFORM=offscreen /usr/lib/qt6/bin/qmltestrunner -input tests/Model.spec.qml
omarchy plugin validate .
```

`scripts/check.sh` must be green before any commit. qmllint has a known
warning baseline: `missing-property` and unqualified access on host-injected
objects and on `Style` and `Color` children, `uncreatable-type` for
`PanelWindow`, and `signal-handler-parameters` on `Process.onExited`.
Since D-REL-5 it also carries `missing-property` for every member of
`Model`: qmllint reads no ES module exports, so each `Model.X` in QML warns.
That lost the warning a MISTYPED member used to draw, so the gate runs
`scripts/check-model-members.py`, which goes red on any member `Model.mjs`
does not export. Since 2026-10-31 it reads the QML source itself rather than
qmllint's lines: qmllint 6.12.0's text output prints only a trailing run of
its warnings, which blinded the old reading (F-GATE-15). Anything outside
that baseline is a real finding.
The host loads a shipped QML file's `import QtQuick` at the version its load
patch pins (6.11 today) while everything in the gate loads it at the
installed Qt's newest, so the gate's "qt revision guard"
(`scripts/check-qt-revisions.py`, D-HOST-10) refuses a Qt type or member
newer than the pin, read from the installed quickshell and type files; a
use that is really something else carries
`// QT-REVISION-EXCEPTION: <reason>`.

Pure logic belongs in the model so it is unit-testable from node, not only
visible on screen. Since D-REL-5 (2026-10-12) the model is ES modules:
`Model.mjs` is a GENERATED aggregator that re-exports exactly the public
names, and the code lives in parts under `model/`, split by domain. The
marketplace's security scan refuses any non-executable file over 512 KiB
(`securityFileByteLimit` in its own scripts), and the single `Model.js`
crossed it in 0.13.5, which is why. `release.py check` holds every shipped
file under 448 KiB, executables included. Edit the part a declaration
belongs in, then `node scripts/split-model.mjs --relink` rewrites the
generated import and export lines and `--check`, which the gate runs, judges
the tree; `docs/ARCHITECTURE.md` section 9 holds the model's coding rules and
how a new public name or a new part is added.
Two of those rules are
measured hazards under Quickshell that the script refuses: a part may not
read another part's declaration in a top-level initializer (it reads
`undefined`, silently, across an import cycle), and a `var` is declared
above the first function in its part that names it.
The helper went the same way for the same reason (D-REL-7, decided
2026-10-15 and cut from 0.14.2's one-file helper on 2026-10-17,
`docs/HELPER-SPLIT.md`): `bin/omarchy-iptv` is a stub that makes the process
non-dumpable and then compiles `bin/helper/NN-*.py`, in the order of its
`HELPER_PARTS`, into its OWN namespace, so the parts behave as the one file
they were cut from -- one set of globals, one module a test patches. Edit the
part a function belongs in. `scripts/split-helper.py --check`, which the gate
runs, proves that the loader is exactly what the list generates and sits
directly after the shield; that every part carries its header, compiles, and
matches its entry (the length and CRC-32 of its text with CRLF read as LF);
and that `bin/helper/` holds nothing else except names starting with `.`;
and, since F-GATE-50 (2026-12-25, on dev), that no top-level name is bound
in two of the helper's files, the stub among them, by a def, a class or an
assignment, or by one of those in one file and an import in another (two
files may import one name): the parts share one namespace, so the later
binding would replace the earlier for every part.
Each entry is a part's (name, length, crc32), so EVERY edit to a part changes
the stub: run `scripts/split-helper.py --seal` after any part edit. Until you
do, the stub refuses that part with `helper_damaged` and every helper test
goes red, not only `--check`. Two lanes that edit the same part or adjacent
parts conflict on the stub's entries; resolve that by taking either side and
running `--seal`, never by editing an entry by hand. `release.py` proves the
list and the allowlist agree. Anything that
needs the helper's FILES reads the list from the stub
(`scripts/helper_files.py`, `qa_helper_parts`); a copy of the stub alone is
a helper that cannot start.
The service is going the same way (D-REL-14; C3 merged into `dev` on
2026-11-23 and C4 on 2026-11-24, released in 0.21.0): `Service.qml` keeps a one-line forwarder for each
function moved into a code-behind, `Service-<domain>.js` imported as
`Service<Domain>` (today `Service-player.js`, `Service-pip.js`,
`Service-rewind.js`, `Service-sources.js` and, since the recording build,
`Service-record.js`), and
the body lives there. Edit a moved function in its code-behind, never its
forwarder. Move more only with `scripts/split-service.py --cut`, which
verifies the move byte for byte, never by hand; the gate's "service split
guard" (`--check`) judges the tree. qmllint given a code-behind checks its
syntax alone, so the gate also lints Service.qml's inline view and names
each finding at its own file and line (F-GATE-29).
A code-behind makes no function that may outlive its call (D-REL-15): one
called after its Service is deleted can take the QML engine down (a
SIGSEGV, measured), and whether it does turns on what the function that
made it looked up first, so a function that must outlive its call is made
in a root function of Service.qml (`persistActiveLater` is the model), and
the service split guard refuses any other but a synchronous Array method's
callback or one a `// CLOSURE-EXCEPTION: <reason>` comment excuses.
`docs/SERVICE-SPLIT.md` holds the split's layout and rules, the guard's
refusals, how to move a function or add a code-behind, and what an update
does to a running shell (call (d), measured 2026-11-24). A shell that is
running when an update lands keeps every component it has compiled, through
the host's watcher reload, a rescan and a disable and enable alike, and a
restart runs the new build. A shell that starts cold while git is still
writing an update can load a mix of the two builds, or no plugin at all, and
Qt's disk cache can keep a mix through every later restart, on either root,
until `$XDG_CACHE_HOME/quickshell/qmlcache` is removed or a later update
rewrites the file (D-REL-16, P2). The lead's call under the owner's standing
authority of 2026-11-09 (L3, built on the l3stamp branch and merged into
`dev` on 2026-11-25): every runtime file carries the version of the last
cut that changed it -- each code-behind's first function is its
`buildStamp<Domain>()`, read through its forwarder by `ownBuildStamps()`;
each model part's first declaration is its `var BUILD_STAMP_<PART>`;
Model.mjs carries one line of its own, `export var BUILD_STAMP_AGGREGATOR`,
which split-model keeps; model/build.mjs carries `BUILD_FILES`, the row
each file should hold -- and the service reads them with D-HOST-1's check
(`Model.buildVerdict`): "restart" after an update under a running shell,
which the guide's footer, the bar's tooltip and its accessible name say as
`Updated`; "cache" for files of two builds, or a build already behind the
disk at its first reading (a disable and an enable after an update among
them), which they say as `Loaded mid-update` with the QML cache's removal;
never as a notification. The IPC `build` verb reports it where `status`
throws. The first release that ships a code-behind waited for the caged
arms that show the stamps surviving Qt's cache (the lead's call on
lane-l3b's proposal, 2026-11-25); they ran and passed on 2026-11-25
(QA-RESULTS "D-REL-16: L3's caged arms (lane-l3cage, 2026-11-25)"), and
it was released as 0.21.0 on the owner's word, its notes naming the cache
removal.
A helper slot's guard reads the Process's own `running`, or a flag the
service owns, never a BINDING on `running` (D-HOST-26, closed as measured on
quickshell 0.3.2.r7.g2b4501a-15 and Qt 6.12.1 by the pre-cut review of
2026-12-25, whose tools are `scripts/dev-harness/spikes/process-exit-order/`
with a `verdict.py` to ask the engine again at a host round; the helper-slot
round, released in 0.23.0; the lead's calls J885 to J908 under the owner's
standing authority of 2026-11-09). The Process reads running in the
statement after `running = true`, but `runningChanged`, and so every binding
on it, arrives when the child has started, a turn later, and at the end only
after the exit handler: the source probe's four guards read such a binding,
so a request or a cancel inside the start window was mishandled (D-SRC-103).
Between a helper's end and its exit handler the engine ran nothing but the
slot's own stream handlers (a collector's `onStreamFinished`, a binding on
its text, a SplitParser's `onRead` of an unterminated last piece) and an
exit handler connected earlier, all with `running` already false: no Timer,
no `Qt.callLater`, no other Process's handler in 25,682 exits, idle and
loaded. So a guard on `X.running` is whole at both ends, provided those
stream handlers start nothing, read no `running` and write no root property;
a node sweep refuses the shapes it reads (J889), the eight it once let
through among them (F-HARNESS-178, fixed on dev 2026-12-27; a computed key
and what a called function does stay unread). No code assigns `running = true` to a Process that
reads running: the engine keeps the request and starts the Process again
when the run ends, with the command assigned last (which environment goes
with it is unmeasured). A command that cannot start reads running at once
and falls a moment later with no `started` and NO exit, so a slot that
latches state at its start needs a no-start path: at its watchdog's bound, a
run still pending whose Process reads not running never started. The `state
private` watchdog (D-STATE-18: without it one failed start stalled every
later save until the shell restarted, in 0.20.0 to 0.22.1) and the probe
watchdog take that path; the start-up helpers and the cache migration do not
(D-HOST-33, open, accepted as the baseline), and where the main thread
handles the fall only after the bound, the watchdog signals a Process that
is not there, no exit comes and the slot stays taken until the shell
restarts (D-HOST-28, open). A slot that needs a flag of its own sets it
where the helper is started and clears it at the top of the exit handler and
in the no-start path, and its guards read the flag. `logoSurveyProc` is one
model (`logoSurveyInFlight`, J709, J726): a bound that signalled a helper
still running leaves the slot taken until that helper's exit arrives and
reads that exit as nothing (`logoSurveyExitOwed`). The probe is the other
(`probeInFlight`, `probeHeld`, J887), and one rule is the probe's alone: a
cancel that arrives before the start notice is kept, not signalled (what
`signal()` does to a Process not yet started is unmeasured), so that helper
runs to its end or to the probe's own 180 s watchdog, the probe verbs answer
busy until then, and its reply is read as cancelled. A helper that ignores
SIGTERM keeps its slot until the shell restarts (stated, not fixed). The
node harness's Process fakes read as the engine was measured to
(F-HARNESS-183, rule 10), except in the thirteen tests that replace a fake's
`running` with a recorder of their own. A new slot or a new argv builder is
classified in the tables beside the two node sweeps that hold every helper
spawn to its isolation and to `Service.runHelper` (`ARGV_HELPER`,
`ARGV_VERB`, `ARGV_OTHER`, `SLOT_BYPASS`, `SLOT_OTHER` in
tests/Model.test.js): the suite reads every function the model exports
whose name ends `Argv` and every `Process` id of Service.qml from the code
and is red on one no table holds, and a slot a `root.runHelper(<id>, ...)`
site starts is watched by D-SINK-48's sweep, which is red until it drives
a run of it (F-GATE-54, fixed on dev 2026-12-26, the lead's call J943
under the owner's standing authority of 2026-11-09; the hand-kept lists
had missed `relayAskProc` since 2026-11-17). Still read by hand: a
builder whose name does not end `Argv`, and an `execDetached` start. And "there
is nothing to ask about" is answered from base state, never from an empty
derived name: `activeCacheDir` is empty on four grounds -- no source
selected, the state not yet loaded, the cache layout migrating, a pointer to
a source kept for repair -- and only the first is the consent's empty
survey; `Model.logoConsentGround` says which, to the ask and to the confirm
alike (J725).
A rule implemented in both JavaScript and Python gets one
shared JSON fixture that both implementations run.

## Working in parallel

This project is built by role lanes running in separate git worktrees.

1. Declare file ownership up front: files you may write, files you may read,
   files you must not open. A diff touching an unowned file is rejected.
2. One lane holds the display. If your brief does not say you hold it, you
   may not run `wtype`, `grim`, `hyprctl dispatch`, `omarchy theme set`,
   `omarchy plugin add|enable|disable|remove`, `omarchy bar set`, the dev
   harness, quickshell, or mpv with a window.
3. Finish in the foreground. Never end a turn waiting on a background run.
   Bound it with `timeout`, or poll it to completion in the same turn. A wait
   loop MUST have a bound: a maximum number of iterations or a deadline, and
   it must report that it gave up rather than looping on. An unbounded wait
   is a bug, not patience.
   Never write a wait or a kill that can match ITSELF. `pgrep -f foo.py` and
   `pkill -f foo` match the command line of the shell running them, so a loop
   that waits for `foo.py` to disappear finds itself and waits forever, and a
   kill by pattern can kill the terminal it was typed in. Both have happened
   here, and it happened a third time in a task brief I wrote MYSELF while
   quoting this very rule: `pgrep -f 'quickshell -n -p ...'` returns two pids,
   the second being the shell running the pgrep, and it changes between
   invocations. For the shell specifically the stable form is
   **`pgrep -x quickshell`**. Prefer `-x` over `-f` whenever the process name
   alone identifies it.
   A detached server's pid is read from the LISTENER, never from `$!`: behind
   `setsid`, `$!` is the wrapper, and a live pass once "killed" its fixture
   server that way and found it still serving at the next segment. `ss -ltnp`
   names the pid that holds the port; kill that. Wait on a pid, a file, or a marker the watched process writes; kill
   by pid. If a pattern is unavoidable, anchor it and exclude your own pid,
   and say in a comment why the anchor is load-bearing.
   **[2026-12-05, F-HARNESS-114's open half (lane-h148, and the lead's
   settle; the lead's calls Y1, Y3 and Y12 under the owner's standing
   authority of 2026-11-09): a pid the LISTENER names, or one a child
   reports about itself, is not one this run recorded, so "kill that" above
   means through `qa_signal_named` (`scripts/qa-lib.sh`: a pidfd, and a
   signal only while the process's command line carries an item beginning
   with the needle the caller passes, which must name this run). A process
   that names nothing of the run is given a name first: `qa_cage_up` runs a
   nested cage's child as `$WORK/cage-child` (`exec -a`), and
   `qa_cage_down`, key-scenario's `kill_slow` and rewind-scenario's
   fixture-server stop (which asks every pid `ss` names for its port) signal
   through it. Sites that check the command line or the parent and then
   signal by pid remain (F-HARNESS-114's row), and F-HARNESS-149 and
   F-HARNESS-150 are open. A test that drives such a stop on an old tree or
   a mutant hands `ss` a stub naming its own stand-ins: the real one can
   name another listener of this account on the same port number.]**
   **[2026-12-05, F-HARNESS-149 and F-HARNESS-150 (lane-h150 and the
   lead's settle; the lead's calls Z1-Z4 and Z10-Z16 under the owner's
   standing authority of 2026-11-09), fixed on dev (branch h150):
   the barconfig-window and codebehind-reload spikes start and
   stop their cage through `qa_cage_up` and `qa_cage_down`;
   qa-player-scenarios.sh's PLY-H12 counter runs as
   `$SCRATCH/notify-monitor` and its printed stop signals only through
   `qa_signal_named`; rewind-scenario's fixture-server stop asks for
   `$WORK/fixture-server`, an item of the run's own mktemp folder, not the
   harness folder's `$FIX`; and qa-sources-scenarios.sh's harness runs as
   `$SCRATCH/logs/harness-run` and stops through `qa_stop_named`. And "kill
   by pid" above holds only while the process lives: bash reaps a
   background child that ends, so a pid recorded from `$!` is free for
   reuse from then on, and a bare kill of it can reach another process
   (F-HARNESS-152; since 2026-12-22 such a pid is signalled through
   `qa_signal_child`, which sends only while it is the calling shell's
   own child, and qa-lib-test holds every other bare kill to a reason).
   F-HARNESS-151 is open for the ply28-p13 spike's needles,
   docs/QA-PLAYER.md 9.12's printed kill and the filewatch spike's
   WAYLAND_SOCKET.]**
   **[2026-12-10, F-HARNESS-151 (3) and (4), fixed on dev:
   docs/QA-PLAYER.md's pass starts its fixture server under a name of the
   pass and prints its stops through `qa_stop_named` and `qa_signal_named`,
   and the filewatch spike and `private-bus.sh` refuse a set
   WAYLAND_SOCKET. The ply28-p13 spike's needles, (1), stay open.]**
   **[2026-12-22, F-HARNESS-151 (1), fixed on dev: the spike's cage
   `timeout`, sampler and load loops are its own `$!` and go through
   `qa_signal_child`; qa-lib-test refuses a needle that is a program's
   bare name.]**
   Never build a sleep from `read -t` over a process substitution or a
   pipe. A lane waited with `read -t 10 < <(:; exec cat /dev/zero)` under
   `timeout`, and when timeout's SIGTERM landed bash segfaulted in its own
   process-substitution cleanup, a core and a crash card on the owner's
   desktop (crash journal 88 -> 89, 2026-11-22; QA-RESULTS "The review of
   a27b90c, settled"). Wait on a pid with `timeout N tail --pid=PID -f
   /dev/null`, on a file with `timeout N inotifywait -qq -e
   create,moved_to DIR`, or split the work into foreground pieces.
4. No shims at merge. Stubbing a dependency to build is fine; leaving one is
   not. Integration proves zero stubs with a grep and a green `check.sh`.
4b. **Lanes get their own worktree, or they get no `git add -A`.** Three lanes
   were once run concurrently in the SHARED working tree; they committed to
   `main` directly while the lead was also committing, and one lead commit
   swept two documents into itself that the lead had neither written nor read,
   under a message describing something else entirely. That commit was pushed.
   Nothing detected it, because `git add -A` cannot tell whose work it is
   staging. Either isolate the lanes, or stage by explicit path and read the
   diff before every commit. A concurrent tree also produced one measurement
   that was green only because a second lane had overwritten a mutation.
5. Snapshot before, restore after. A live pass backs up `shell.json`, the
   state directory and the cache first, and restores the exact end state.
   Restore ORDER matters while the shell is running: `shell.json` first, a
   few seconds to settle, then `state.json`, then re-check the hash. The
   other order is undone -- the settings change makes the service touch the
   source record and save its in-memory state over the copy you just wrote.
   Seen on 2026-09-21; the restore script was corrected mid-pass.
   **[2026-11-07, F-HARNESS-103: on the owner's 4.5.0 shell, an atomic
   restore of `shell.json` (a temporary file renamed over it) had not
   reached the running shell 15 s later; the plugin still read the test's
   setting, and the shell's next own write would have put it back (read in
   shell.qml, not observed; the cause was not measured). So follow the
   restore with `omarchy-shell shell reloadConfig`, the host's own reload,
   which the host's own config writer also runs after its rename, and check
   what the plugin reads, not only the hash. A running plugin re-reads
   `state.json` before each of its own saves and keeps an unsaved change of
   its own on top of what it reads, so restore it while the plugin is down
   (its bar entry removed and `reloadConfig` run), then put the entry back
   and reload. Stop any player first: a disable stops a playing player once
   the 6 s grace passes.]**
6. Check `pgrep -x hyprlock` before any keystroke. Typing into a lock prompt
   registers as failed unlock attempts. **[2026-10-31, F-HARNESS-85: on
   Omarchy 4 this check can never fire -- hyprlock is removed and the shell
   locks the screen itself, with an editable field and a two-minute lockout
   after ten failures -- so no harness keystroke reaches the real desktop
   until the guard asks the host's own `omarchy-hyprland-session-locked`.]**
   **[2026-11-16, F-HARNESS-85 fixed: the guard is `qa_screen_locked`
   (`scripts/qa-lib.sh`), hyprlock by name and then, toward the session's
   own Hyprland, the host's `omarchy-hyprland-session-locked`; anything but
   its "unlocked" refuses, "cannot tell" included. A rig of your own calls
   `qa_unlocked`, never a bare `pgrep`. It has not been watched against a
   really locked desk (F-HARNESS-110), so a desk session still starts from
   an unlocked screen the owner can see.]**
   **[2026-12-05, F-HARNESS-145: "toward the session's own Hyprland" is
   anything `qa_off_desk` (`scripts/qa-lib.sh`) does not show off the desk.
   Until then `qa_screen_locked` asked `qa_target_nested` once, under the
   caller's runtime folder and signature. For a dropped signature, an
   absolute path or a link to the desk's socket under a scratch runtime
   folder, or a stray `WLR_` variable, it answered "not locked" without
   asking the host, so `qa_unlocked` let a scenario type whatever the lock
   said. Its shortcut now needs `qa_desk_verdict` (the a11y probe's guard,
   F-HARNESS-143, made one function) to show the target off the desk. The
   desk, and anything the function will not judge, ask the host, and every
   other judge of the desk in the harness asks the same function. Held by
   tests/test_desk_judges.py, which never runs the host's query.]**
   **[2026-12-05, F-HARNESS-148 (the lead's settle, call Y10): the host's
   query is `hyprctl -j monitors`, which asks the Hyprland instance its
   `XDG_RUNTIME_DIR` and `HYPRLAND_INSTANCE_SIGNATURE` name, not a display,
   and it ran with the caller's own. So with two instances of this account
   it could answer for one about the other's display. It is handed the
   instance `qa_desk_instance` found the target to be, and anything the
   shared form will not judge is now "cannot tell" without asking the host,
   not "ask the host" as the bracket above says.]**
   The harness checks this for you now:
   `run.sh key` and `run.sh type` refuse with exit 3 if hyprlock is running,
   and that refusal has no escape hatch. They also refuse unless the GUIDE
   holds the keyboard, which it answers itself over `ipc focusState` -- the
   compositor cannot be asked, because `hyprctl layers` carries no
   keyboard-focus field and `hyprctl activewindow` names the foreground
   toplevel while the overlay is receiving keys (measured 2026-10-06).
   **[2026-12-05, F-HARNESS-148 (lane-h148 and the lead's settle; the lead's
   calls Y2 and Y10 under the owner's standing authority of 2026-11-09):
   `key`'s and `type`'s two questions, and `shot`'s focus question, are
   asked about one display, `qa_harness_target`'s absolute path
   (`scripts/qa-lib.sh`: `WAYLAND_DISPLAY`, `wayland-1` when it is unset or
   empty, joined to the caller's runtime folder when it is a name). `key`'s
   wtype and Shift primer and `shot`'s grim are handed that path as
   `WAYLAND_DISPLAY` with `WAYLAND_SOCKET` removed, never the caller's own
   display; `shot`'s hyprctl and the lock question's host query, which read
   no display, are handed the Hyprland instance that display was found to
   be. `key`, `type` and `shot` refuse with exit 3, before any question, a
   set `WAYLAND_SOCKET` (empty included) and a display that is not an
   absolute path; `--to-compositor` and `--any-surface` skip the focus
   question only. Until then libwayland connected the tools where its own
   order led: `WAYLAND_SOCKET`'s descriptor first, `wayland-0` when
   `WAYLAND_DISPLAY` was unset.]**
6b. A nested cage gets a PRIVATE D-Bus: a `dbus-daemon` started from a config
   with NO service directories (the shape `tests/a11y/run_private_bus.py`
   uses), never plain `dbus-run-session`. Its standard service directories let
   D-Bus activation start desktop portals inside the nested session, and on
   2026-10-13 a lane's throwaway rig did exactly that: two portal instances
   crashed, the host posted a crash notification on the user's desktop, and the
   user's REAL `xdg-document-portal.service` exited with status 21 the second
   the rig started and stayed failed (F-M3-21). A rig a lane writes for itself
   is held to this rule as much as the harness is; the harness's own scripts
   already never use `dbus-run-session`.
   **And never with the session's `DISPLAY`** (F-HARNESS-47, raised
   2026-10-26 by lane-fm324 against a brief of the lead's that copied
   key-scenario's `h()`): a caller that points the harness at a nested
   socket and leaves `DISPLAY=:0` inherited hands the OWNER's Xwayland to
   everything the harness starts, and mpv's VO probe tries `x11vk` right
   after `waylandvk` fails on the cage -- on the cage's own `:1` it failed
   only for want of DRI3, which the owner's `:0` has -- so the player can
   open on the owner's real desktop. Every caged run therefore uses
   `env -u DISPLAY` (and `-u HYPRLAND_INSTANCE_SIGNATURE`, key-scenario's
   reason). Since 2026-10-26 `harness_env` drops both itself for what
   run.sh starts -- DISPLAY always (`OMARCHY_IPTV_HARNESS_KEEP_DISPLAY=1`
   keeps it on the desk only, and is refused toward a nested target), the
   signature whenever `qa_target_nested` says the target is not the
   socket the signature's own `hyprland.lock` names [since 2026-12-05
   whenever `qa_off_desk` shows the target off the desk; a target that
   `qa_desk_verdict` cannot judge is refused before anything starts,
   F-HARNESS-145] -- and the scratch
   runtime no longer links `hypr/` (F-HARNESS-48: that link kept nothing
   out; only `sun_path`'s 108 bytes did, by accident). The rig's own `-u`
   stays, because it is the ONLY layer for what a rig or a scenario driver
   starts itself, outside run.sh (F-HARNESS-55: player-scenario's P10
   starts a player from the driver's environment).
   [2026-12-05, F-HARNESS-114 (lane-h148): clip-, key-, logo-, open- and
   rewind-scenario.sh and the first-open spike start their cage through
   `qa_cage_up`, which unsets DISPLAY, WAYLAND_DISPLAY and WAYLAND_SOCKET
   for the cage and refuses a set WAYLAND_SOCKET before it starts anything,
   because every tool a scenario hands `WAYLAND_DISPLAY=$NESTED` would
   connect to that descriptor first. Four other rigs start a cage their own
   way (the barconfig-window and codebehind-reload spikes, F-HARNESS-149;
   the ply28-p13 rig; the filewatch spike).]
   [2026-12-05, F-HARNESS-149 (lane-h150, the lead's call Z1 under the
   owner's standing authority of 2026-11-09): the barconfig-window and
   codebehind-reload spikes start theirs through `qa_cage_up` too, eight
   scripts in all, and refuse a set WAYLAND_SOCKET, empty included, before
   anything starts. Two rigs still start a cage their own way: the
   ply28-p13 rig, whose driver goes through run.sh and so refuses one, and
   the filewatch spike, which hands it on (F-HARNESS-151 (4)).]
   [2026-12-10, F-HARNESS-151 (4), fixed on dev: the filewatch
   spike refuses a set WAYLAND_SOCKET, empty included, before it makes
   anything, and so does `private-bus.sh` itself, for whatever a rig runs
   on it.]
   A nested cage that will host the PLAYER runs it through run.sh's
   software-GPU lever -- `OMARCHY_IPTV_HARNESS_SOFTWARE_GPU=1` beside
   `WAYLAND_DISPLAY=$NESTED`, or a scenario run inside the cage's child,
   where `WLR_RENDERER=pixman` is inherited and run.sh reads it -- because
   mpv 0.41.0's VO probe aborts on a pixman compositor (its own
   `vo_x11_init` assertion, about 5 s after launch, relaunched by the
   service every ~5.5 s) and every abort is a crash card on the user's
   desktop and a 6 MB core (F-HARNESS-45, 30 dumps and 7 cards on
   2026-10-25). `private-bus.sh`'s soft core limit of 0 is the second
   layer, not the fix: the card is drawn from the JOURNAL entry, which
   systemd-coredump writes whatever the limit says (measured), so a rig
   that crashes a player posts a card whatever its limits are.
7. A scenario's output is its evidence, and evidence is never summarised from
   a tail. Every scenario opens a transcript through `qa_transcript_start`
   (`scripts/qa-lib.sh`) and prints the path as its own first line; report
   from that file. F-M3-1 is one live run of `m3-scenario.sh` that answered
   17 passed / 14 failed with WHICH FOURTEEN UNKNOWN, because the run was
   backgrounded and its output piped through `tail -n 3` by the person
   running it: every check was there and the scenario was not at fault -- the
   evidence was thrown away downstream of it. `tail`, `| head` and
   `grep -c PASS` keep the arithmetic and discard the finding. The transcript
   is a SINK (rule 5), so it is 0600 inside a 0700 directory and the function
   refuses a directory others can enter rather than writing into it; a
   scenario that sweeps its own transcript calls `qa_transcript_sync` first,
   because a line printed and grepped straight back was absent 6 times in 30
   under load.

## Commits

Small and logical, present tense, explaining why rather than restating the
diff. Never commit a red `check.sh`.
**[2026-12-25, the D-LOGO-28 round: a targeted run is not the gate. Two
lanes of that round committed trees the gate refuses, each on a module no
per-commit list of theirs held: a harness readout that called a model
member it had not asked for (`tests/test_harness_shell_model.py`, the file
a new readout of the harness shell must pass), and a harness check that
assigned a name bash owns, its clock (`tests/test_harness_shader_seed.py`;
a harness script never assigns one, a test's stub included). So a lane
that adds or edits a file under `scripts/` runs, before each commit, the
python modules that read scripts by shape: those two and
`test_desk_judges`, `test_harness_cage_player`, `test_harness_home`,
`test_key_scenario_only`, `test_model_members` and `test_plugin_id`.
And a board row, even a stub, goes in the commit that first cites its
id (the lead's call J659): two commits of the attribute-cutter build
cited five new ids before their rows and are red under the defect ledger
guard alone. History is not rewritten for it: the merge commit names the
commits a bisect would find red, and why.]**
