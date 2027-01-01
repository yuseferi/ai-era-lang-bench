# Bounds check skipped on early exit (anomalyco/blood#3996)

In `v[i] + f()?`, when `f` fails, Blood never evaluates the bounds check on `v[i]`. Binding the read first (`let x = v[i]`) traps correctly. No invalid memory is read, but an out-of-bounds index goes unnoticed.

```sh
cd safety/bounds-3996
blood test --dev app.blood
blood test --release app.blood
```

**Expected:** both tests trap with `bounds_check`.
**Actual (0.0.29 and 0.0.30, 1 January 2027):** `"operator"` passes silently; only `"let first"` traps.

Reported upstream by another user on 24 December 2026; a tested fix was posted in the issue thread.
