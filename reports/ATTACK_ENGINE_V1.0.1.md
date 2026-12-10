# REKTBOT ATTACK ENGINE V1.0.1 — Bugfix & Simplification

Base: `e1e51b0` on `lvmai/attack-engine`. No new production files, classes or dependencies.

## Confirmed bugs

1. **Coordinate tuple bug (critical):** `_safe_jitter()` returned `(x, y, corrected)` but the
   Siege, Hero and Duke callers unpacked `tap, _y, corrected` and passed only the int `tap`
   to `deploy_siege_if_present()` / `deploy_heroes()`, which subscript/unpack a point — a live
   crash (or wrong tap) on the first siege/hero deployment. Debug `siege_point` inherited the int.
2. **Fallback jitter unvalidated:** with no ONNX mask, `_safe_jitter()` skipped validation
   entirely (could jitter into UI/off-screen), and fell back to the anchor without checking it.
3. **Leftover bypass:** visible leftover troops went only through the shared static-side sweep,
   ignoring the validated ring/mask already computed for the battle.
4. **Unshared anchors:** cards with different counts spaced anchors independently despite the
   shared offset (e.g. 4 tanks vs 18 DPS shared only the first anchor).

## Exact fixes

- `_safe_jitter(point, zone_mask=None, shape=None)` now returns `((x, y), corrected)` or
  `(None, True)`; callers pass the tuple directly and skip deployment when it is `None`.
  It validates the jittered tap first, then the anchor; it never returns a known-invalid point.
- Single validator `deploy_zone.is_safe_point(point, shape, mask=None)`: bounds + `OUT_MARGIN`
  + ONNX mask when present, otherwise static UI rectangles checked arithmetically (no
  full-screen mask allocation per tap). `frame0.shape` is threaded through `_spread()` /
  hidden-troop deployment so validation always uses the real frame size.
- Leftover visible troops are re-dropped on the validated ring inside the existing
  `_deploy_hidden_troops()` (count > 0 only), before the shared `sweep_leftover_troops()`
  last resort. Shared attack logic and other strategies are untouched.
- `_spread()` anchors now sit on a fixed slot grid (step `max(1, m//24)`, ≤24 slots) quantized
  from the shared start, so different counts reuse compatible anchors (tanks ⊆ DPS slots).
  Invalid anchors are skipped; full-ring distribution is preserved.
- Simplification: removed `_valid_point` + `is_safe_point` wrapper (one validator), removed
  `_last_origin` and `last_ring_origin()` (origin read from `last_stats()['origin']`),
  `_dedupe()` is now one `dict.fromkeys` line, fallback rings in `deploy_ring()` reuse
  `is_safe_point(..., mask)` instead of allocating a separate UI mask. Debug labels corrected
  (orange = origin from stats, cyan = geometric centre).

## Production lines

`source/attack/` only: **+98 / −100, net −2 lines**. Functions removed/simplified:
`last_ring_origin`, `is_safe_point` wrapper, `_valid_point`, `_last_origin` state;
`_dedupe`, `_safe_jitter`, `_spread`, `deploy_ring` simplified in place. No new functions.

## Tests

`tests/test_attack_engine.py`: 12 → 18 tests, including a `run_attack` integration test with a
fake vision capturing actual arguments: Siege/Hero/Duke receive `(x, y)` int tuples, debug
draws accept them, leftover giants (count 2) are dropped on validated points before the sweep,
tank anchors ⊆ DPS anchors. Unit tests cover ONNX-disabled jitter, UI/edge jitter, invalid
anchors, empty ring and grid sharing; the old all-forbidden-mask jitter test was corrected to
forbid only the jittered pixels. `validate.bat`: **ALL CHECKS PASSED** (audit has no new or
worsened blocking violations; `run_attack` complexity kept by moving the leftover pass into
the existing helper — no new functions).

## Live verification status

Real local model (`runtime/models/deploy_zone.onnx`, untracked) run on the two
`search_stuck_2026-12-10_*` scouting screenshots and on the Dec 9 screenshot: ONNX ring
81/81/32 points, 0 duplicates, 0 invalid, tank anchors ⊆ DPS anchors. Emulator
`127.0.0.1:21523` (860×732) was online **at the home village**; a live screencap was pulled and
the fixed `deploy_ring` ran on it (81 points, 0 invalid). **No battle was started and no live
troop deployment was performed** — starting one from the home screen would spend the real
account's army, so in-battle Siege/Hero/Duke taps are verified by the integration test only.
Live battle status: **NOT TESTED**.

## Remaining limitations

- The shared sweep after the validated leftover pass still uses static sides (unchanged).
- Grid is capped at 24 slots, so very large stacks concentrate more per anchor.
- No post-tap confirmation that troops landed; debug images show taps sent.
