# open-mutations: what open-scenario.sh was seen red against

`scripts/dev-harness/open-scenario.sh` (R27f, D-PERF-1; R28d) times the
guide's open up to the first frame whose presenting view DRAWS a whole screen:
the delegates that intersect its visible area, tiling it, against the rows
the guide has. Rule 11: the number has to MOVE when delegate creation gets
slower, and a view that draws part of a screen and fills the rest later must
not pass, or it is the old `openMs` again -- a clock that stops before the
work it is about.

| patch | what it breaks | what moves |
|---|---|---|
| `slow-delegate.patch` | every channel delegate, list row and wall tile alike, spends 4 ms in its `Component.onCompleted` | on a COLD open both the summon time and the realised time grow. The summon grows too because a cold summon builds delegates synchronously, the hidden view's among them (until D-A11Y-16, 2026-12-03: a hidden channel view now holds no delegate; this patch and `late-fill.patch` were regenerated on that tree, each making the same change; this patch has not been re-run, and late-fill's run on that tree is in its own row) [until the review of 8f48bdf this said neither was re-run] (lane-sweep-a1's run, `open-20261020-123804-1537394`: cold summon 95 -> 207 ms for the list and 94 -> 198 ms for the wall; R27f's realised time +101 ms and +60 ms). Until R28d this file said the summon time does not grow, which that run contradicted. R28d's run (`open-20261020-155149-2039814`, 30 / 0): cold summon 93 -> 207 ms and 91 -> 191 ms, cold realised 548 -> 673 and 534 -> 628, warm unchanged at 32 |
| `late-fill.patch` | both channel views' model is `min(rowCount, 6)` until 300 ms after `open()`, then the whole `rowCount`: a view that draws part of a screen and fills the rest in late | the realised time: R28d's instrument does not call the open realised until the screen is tiled, so a WARM open reads about 300 ms and L6 / W6 (the warm median under 150 ms) go red: `open-20261020-154400-2009476`, 28 passed, 2 failed, warm median 370 / 362 ms, the six-row frame refused as `below` in both cold traces. R27f's instrument read the six-row screen as the open and passed L1-L5 with a fast BUDGET (round 1's live review). Regenerated on the D-A11Y-16 tree (2026-12-03), its first run there is the code review of 56d0f57's R4, `open-20261203-130115-3875733`: 34 passed, 2 failed, L6 343 ms and W6 341 ms, red where it was |
| `opacity-fade.patch` | both channel views are painted at `opacity: 0` until 300 ms after `open()`, then 1: a guide that is laid out and drawn nothing (round 2's live review, its `opac` mutation) | the realised time, since R29e (2026-10-20) reads each delegate's EFFECTIVE opacity: the warm opens read about 340 ms and L6 / W6 go red, `open-20261020-192723-2700535`, 31 passed, 2 failed, warm median 338 / 341 ms (load 3.5). On lane-sweep-c2, which read `visible` alone, the review's same mutation passed 30 / 0 at a warm median of 33 / 38 ms. The forward run beside it, `open-20261020-192446-2690236`, 33 / 0, warm 34 / 32 |

Apply to an export, never to the working tree (`git apply` works in an
export too; on this machine `patch` exited 0 and changed nothing, 2026-10-20,
so check the file after applying):

    git archive HEAD | tar -x -C /tmp/x && patch -d /tmp/x -p1 < slow-delegate.patch
    scripts/dev-harness/private-bus.sh <dir> 1800 scripts/dev-harness/open-scenario.sh live --tree /tmp/x
