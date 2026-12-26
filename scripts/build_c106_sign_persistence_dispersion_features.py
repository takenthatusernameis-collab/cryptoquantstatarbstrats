#!/usr/bin/env python3
"""C106 feature build -- real USDT-M linear perp price-only SIGN-PERSISTENCE
(SIGN-TRANSITION SHARE) DISPERSION SHOCK MEAN REVERSION inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C106)
------------------------------------------------------------------------
C106 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from the real C70 5m USDT-M perp panel.  For each
asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    r[0] = 0

NO beta, NO market hedge, NO residual (distinct from C90/C91/C92 beta-neutral
residual families and C93-C102 own-return moment/fractional-moment /
covariance-eigenvalue / turning-point-run-length / sign-conditional-autocorrelation
families).  s_i[t] = sign(r_i[t]) in {-1,0,+1} (0 for zero/NaN return), s_i[0]=0.

Per-bar sign-transition indicators for t>=1 over finite & nonzero r_t and r_{t-1}
(denom_t = 1{s_t!=0 and s_{t-1}!=0}): uu_t (up-after-up), dd_t (down-after-down),
ud_t (flip up-after-down), du_t (flip down-after-up).  Four base shares over
trailing window [t-L+1, t] (t>=L): uu_share=n_uu/denom, dd_share=n_dd/denom,
ud_share=n_ud/denom, du_share=n_du/denom; denom==0 -> 0.0.  The base share
series is finite for every t>=1 (truncated window at the panel start), NaN only
at t=0.

Outer lookback L in {60,120,240,480,960,1920}: population std of each base
share series over the trailing window [t-L+1,t] (t>=L); require >=2 finite base
values and nonzero variance, else 0.0; NaN only for t<L (finite, possibly 0.0,
for t>=L; no interior/gap NaN).  Four measures: uu_share_std_L,
dd_share_std_L, ud_share_std_L, du_share_std_L.  Higher measure => fade
extremity (SHORT high / LONG low, dollar-neutral).  Per bar: cross-sectional z
across 10 assets, then causal trailing z over ZLB=2016 bars; NaN-score bars
flat.  Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo
= per-asset iid permutation of finite r_i (seed 20261734, per-asset offsets),
preserving marginal/NaN pattern and destroying serial/sign-clustering structure.
The runner runs the 2592-config costed OOS grid.  Single-leg dollar-neutral
perp PnL with costs on turnover.

Distinctness: C93 = RAW returns realized-semivariance ASYMMETRY (2nd moment);
C94 = signed third moment; C95 = signed fourth moment; C96 = fractional moment
p=1.5; C97 = signed fractional moment p=0.5; C98 = cross-sectional median/MAD
deviation of raw returns; C99 = raw-return covariance-eigenvalue dominant-mode
loading extremity; C100 = raw-return turning-point / constant-sign run-length
extremity; C101 = raw-return SIGN-CONDITIONED autocorrelation conditioned on
the CURRENT bar's sign s_u.  C102 = raw-return SIGN-CONDITIONED autocorrelation
conditioned on the PREVIOUS bar's sign s_{u-1}.  C106 = trailing dispersion of
the SIGN-COUNT-IMBALANCE base (n_up vs n_down bar counts).  C106 is trailing
dispersion of the SIGN-TRANSITION SHARE base (uu/dd/ud/du after-up/after-down
conditional transition SHARES over a window) -- a different statistic: the
dispersion of the per-bar transition STRUCTURE, not a bar-count imbalance and
not a transition probability per se.  C103 is the sign-REVERSAL (binary Markov
transition) PROBABILITY family; C106 measures the trailing DISPERSION of the
four conditional transition SHARES, not the transition probability itself.
C61/C141 measure SIGN RUN-LENGTH (duration of constant-sign runs).  C104 is the
level sign-count imbalance; C106 its dispersion; C106 the transition-share
dispersion.  C90/C91/C92 are beta-neutral residual families; C89 is a scalar
return-correlation regime; the LEGACY C101 return-moments/extremes block is a
stale excluded lineage on the old 26208-bar campaign290 panel -- not this
transition-share-dispersion family on the C70 panel.  NOT the excluded
entropy/vol/autocorr/sign/two-sample JSD-Wasserstein-Fisher/RQA-LZC-path-sig/
HFD/corr-dim/OPTE/volume stats/fractal-Hurst-DFA-DMA/copula-tail-dep/
realized-semivariance-asymmetry/candlestick range-position lineages, and NOT
the excluded close_within_range C98 lineage.  NOT the legacy
c106_vwapdev_rank shock-MR lineage on campaign290.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C70 panel
(data/cache/campaign70_tailrisk_5m/<SYM>.npz), derives raw log-returns,
computes the 24 causal sign-transition-share dispersion measure arrays per
asset (4 measures x 6 lookbacks) using only perp_close (price-only, volume-free),
and writes one compressed per-asset shard:

    data/cache/campaign106_sign_persistence_dispersion_5m/<SYM>.npz
        index_ms            int64   common 5m grid (ms)
        perp_close          float32 real 5m kline close (execution price)
        log_price           float64 log(perp_close) (real, price-only)
        log_return          float32 log(close[t]/close[t-1]), 0 at t=0
        {uu_share_std,dd_share_std,ud_share_std,du_share_std}_L{L}
                            float32, NaN only for t<L, finite (possibly 0.0)
                            for t>=L, no interior/gap NaN

Total cache is under the 400 MB budget and every shard is under the 100 MB
GitHub push limit.
"""
from __future__ import annotations
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import c106_sign_persistence_dispersion_core as core

ROOT = core.ROOT
SRC_DIR = ROOT / "data" / "cache" / "campaign70_tailrisk_5m"
SRC_META = ROOT / "data" / "cache" / "campaign70_tailrisk_5m.meta.json"
DST_DIR = ROOT / "data" / "cache" / "campaign106_sign_persistence_dispersion_5m"
DST_META = ROOT / "data" / "cache" / "campaign106_sign_persistence_dispersion_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign106_sign_persistence_dispersion_5m.provenance.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 400_000_000
BAR_MS = 300_000
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

MEASURES = core.MEASURES
LOOKBACKS = core.LOOKBACKS
W_BASE = 0  # C106: no inner base window; the share window is the outer L
FEATURE_KEYS = tuple(f"{m}_L{L}" for m in MEASURES for L in LOOKBACKS)  # 24
SIGNALS_DEV = core.REAL_SIGNALS
SIGNALS_PLACEBO = core.PLACEBO_SIGNALS
PLACEBO_SEED = core.PLACEBO_SEED
XS_EPS = core.XS_EPS
N_MEASURES = len(MEASURES)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pd_ts(ms: int) -> str:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S+00:00")


def _content_ok(path: Path) -> bool:
    try:
        with np.load(path) as z:
            expected = {"index_ms", "perp_close", "log_price", "log_return", *FEATURE_KEYS}
            if set(z.files) != expected:
                return False
            idx = np.asarray(z["index_ms"], dtype="int64")
            pc = np.asarray(z["perp_close"], dtype=float)
            lp = np.asarray(z["log_price"], dtype=float)
            lr = np.asarray(z["log_return"], dtype=float)
            n = len(idx)
            if not (n > 0 and all(len(a) == n for a in (pc, lp, lr))):
                return False
            if not (np.isfinite(pc).all() and (pc > 0).all()):
                return False
            if not np.isfinite(lp).all() or not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
                return False
            if not np.isfinite(lr).all():
                return False
            ref_lr = np.empty_like(lr)
            ref_lr[0] = 0.0
            ref_lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
            if float(np.max(np.abs(lr - ref_lr))) > 1e-6:
                return False
            for k in FEATURE_KEYS:
                arr = np.asarray(z[k], dtype=float)
                if arr.shape != (n,):
                    return False
                L = int(k.rsplit("_L", 1)[1])
                warmup = L
                if not np.isnan(arr[:warmup]).all():
                    return False
                if np.isnan(arr[warmup:]).any():
                    return False
        return True
    except Exception:  # noqa: BLE001
        return False


def _verify_panel(symbols: list[str]) -> bool:
    if not DST_META.exists() or not DST_PROV.exists():
        return False
    try:
        meta = json.loads(DST_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 106:
        return False
    if meta.get("real_data_only") is not True or meta.get("fabricated_data") is not False:
        return False
    if meta.get("interval") != "5m" or int(meta.get("source_campaign") or 0) != 70:
        return False
    if list(meta.get("symbols") or []) != list(symbols):
        return False
    shard_sha_meta = meta.get("shard_sha256") or {}
    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    if core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode()) != meta.get("manifest_sha256"):
        return False
    shard_bytes_meta = meta.get("shard_bytes") or {}
    for s in symbols:
        sp = DST_DIR / f"{s}.npz"
        if not sp.exists():
            return False
        if core.sha256_file(sp) != shard_sha_meta.get(s):
            return False
        if sp.stat().st_size != int(shard_bytes_meta.get(s, -1)):
            return False
        if not _content_ok(sp):
            return False
    return True


def _build_one(args: tuple) -> dict:
    sym, src_sha, src_bytes = args
    sp = SRC_DIR / f"{sym}.npz"
    with np.load(sp) as z:
        idx = np.asarray(z["index_ms"], dtype="int64")
        pc = np.asarray(z["perp_close"], dtype=np.float64)
        lp = np.asarray(z["log_price"], dtype=np.float64)
    if not (np.isfinite(pc).all() and (pc > 0).all()):
        raise SystemExit(f"FATAL: C106 source perp_close non-finite/non-positive for {sym}")
    if not np.isfinite(lp).all():
        raise SystemExit(f"FATAL: C106 source log_price non-finite for {sym}")
    if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
        raise SystemExit(f"FATAL: C106 source log_price != log(perp_close) for {sym}")
    lr = np.empty_like(pc)
    lr[0] = 0.0
    lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
    if not np.isfinite(lr).all():
        raise SystemExit(f"FATAL: C106 derived log_return non-finite for {sym}")
    return {
        "symbol": sym,
        "idx": idx,
        "perp_close": pc.astype(np.float32),
        "log_price": lp.astype(np.float64),
        "log_return": lr.astype(np.float32),
        "source_sha256": src_sha,
        "source_bytes": int(src_bytes),
        "perp_close_nan": int(np.isnan(pc).sum()),
        "log_price_nan": int(np.isnan(lp).sum()),
        "log_return_nan": int(np.isnan(lr).sum()),
    }


def build_panel(force: bool = False) -> dict:
    if not SRC_META.exists():
        raise SystemExit(f"FATAL: C70 source meta missing: {SRC_META}")
    src = json.loads(SRC_META.read_text())
    if src.get("real_data_only") is not True or src.get("fabricated_data") is not False:
        raise SystemExit("FATAL: C70 source flags are not real_data_only/fabricated_data")
    if src.get("interval") != "5m":
        raise SystemExit(f"FATAL: C70 source interval must be 5m, got {src.get('interval')}")

    src_sha = core.sha256_file(SRC_META)
    shard_sha_meta = src.get("shard_sha256") or {}
    shard_bytes_meta = src.get("shard_bytes") or {}
    symbols = list(src.get("symbols") or [])
    if len(symbols) < 10:
        raise SystemExit(f"FATAL: need >= 10 symbols, got {len(symbols)}")

    # verify source shards and common grid, load full return matrix
    per_asset: dict[str, dict] = {}
    grid_sets: list[set] = []
    for s in symbols:
        sp = SRC_DIR / f"{s}.npz"
        if not sp.exists():
            raise SystemExit(f"FATAL: source shard missing: {sp}")
        actual = core.sha256_file(sp)
        if actual != shard_sha_meta.get(s):
            raise SystemExit(f"FATAL: source shard sha256 mismatch for {s}")
        nbytes = sp.stat().st_size
        if nbytes != int(shard_bytes_meta.get(s, -1)):
            raise SystemExit(f"FATAL: source shard byte size mismatch for {s}")
        with np.load(sp) as z:
            missing = [f for f in ("index_ms", "perp_close", "log_price") if f not in z.files]
            if missing:
                raise SystemExit(f"FATAL: source shard {s} missing fields: {missing}")
            idx = np.asarray(z["index_ms"], dtype=np.int64)
            pc = np.asarray(z["perp_close"], dtype=np.float64)
            lp = np.asarray(z["log_price"], dtype=np.float64)
        if not np.isfinite(pc).all() or not (pc > 0).all():
            raise SystemExit(f"FATAL: source perp_close non-finite/non-positive for {s}")
        if not np.isfinite(lp).all():
            raise SystemExit(f"FATAL: source log_price non-finite for {s}")
        per_asset[s] = {"index_ms": idx, "perp_close": pc, "log_price": lp}
        grid_sets.append(set(idx.tolist()))

    common = set.intersection(*grid_sets)
    if not common:
        raise SystemExit("FATAL: empty common 5m grid across symbols")
    grid = np.array(sorted(common), dtype=np.int64)
    if len(np.unique(np.diff(grid))) != 1:
        steps, counts = np.unique(np.diff(grid), return_counts=True)
        if int(steps[int(np.argmax(counts))]) != BAR_MS:
            raise SystemExit("FATAL: common grid is not uniformly 5m")
    if len(grid) != int(src.get("n_grid_bars") or -1):
        raise SystemExit(f"FATAL: common grid {len(grid)} != C70 n_grid_bars "
                         f"{src.get('n_grid_bars')}")

    if DST_DIR.exists() and not force and _verify_panel(symbols):
        meta = json.loads(DST_META.read_text())
        return {
            "built": False,
            "verified": True,
            "note": "C106 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 106,
            "part": "panel_build",
            "symbols": symbols,
            "n_symbols": len(symbols),
            "n_grid_bars": int(len(grid)),
            "total_shard_bytes": int(meta.get("total_shard_bytes") or 0),
            "max_shard_bytes": int(meta.get("max_shard_bytes") or 0),
            "meta_sha256": core.sha256_file(DST_META),
            "provenance_sha256": core.sha256_file(DST_PROV),
            "manifest_sha256": meta.get("manifest_sha256"),
            "source_meta_sha256": src_sha,
            "real_data_only": True,
            "fabricated_data": False,
            "executed_fills": False,
        }

    # aligned raw log-return matrix (n_assets, n_bars) in symbol order
    log_returns = np.empty((len(symbols), len(grid)), dtype=np.float64)
    closes = np.empty((len(symbols), len(grid)), dtype=np.float64)
    log_prices = np.empty((len(symbols), len(grid)), dtype=np.float64)
    pos = {int(g): k for k, g in enumerate(grid.tolist())}
    for i, s in enumerate(symbols):
        d = per_asset[s]
        if not np.array_equal(d["index_ms"], grid):
            j = np.array([pos[int(g)] for g in d["index_ms"]], dtype=np.int64)
            closes[i] = d["perp_close"][j]
            log_prices[i] = d["log_price"][j]
        else:
            closes[i] = d["perp_close"]
            log_prices[i] = d["log_price"]
        lr = np.empty_like(closes[i])
        lr[0] = 0.0
        lr[1:] = np.log(closes[i, 1:]) - np.log(closes[i, :-1])
        if not np.isfinite(lr).all():
            raise SystemExit(f"FATAL: C106 aligned log_return non-finite for {s}")
        log_returns[i] = lr

    # measure panels per L from the raw returns (NO beta/residual/moments)
    feat_store: dict[str, dict[str, np.ndarray]] = {s: {} for s in symbols}
    for L in LOOKBACKS:
        feats = core.transition_dispersion_measures_from_r(log_returns.astype(np.float32).astype(np.float64),
                                         int(L))
        for i, s in enumerate(symbols):
            for m in MEASURES:
                feat_store[s][f"{m}_L{L}"] = feats[m][i].astype(np.float32)
        print(f"[C106] computed {len(MEASURES)} measures x L={L}", flush=True)

    DST_DIR.mkdir(parents=True, exist_ok=True)

    shard_sha256: dict[str, str] = {}
    shard_bytes: dict[str, int] = {}
    per_symbol_prov: dict[str, dict] = {}
    total = 0
    max_shard = 0
    for i, s in enumerate(symbols):
        d = per_asset[s]
        idx = d["index_ms"]
        pc = d["perp_close"]
        lp = d["log_price"]
        if not np.array_equal(idx, grid):
            j = np.array([pos[int(g)] for g in idx], dtype=np.int64)
            idx = idx[j]
            pc = pc[j]
            lp = lp[j]
        lr = np.empty_like(pc)
        lr[0] = 0.0
        lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
        lr32 = log_returns[i].astype(np.float32)
        if not np.array_equal(lr32, lr.astype(np.float32)):
            raise SystemExit(f"FATAL: C106 aligned log_return mismatch for {s}")
        out = {
            "index_ms": idx.astype(np.int64),
            "perp_close": pc.astype(np.float32),
            "log_price": lp.astype(np.float64),
            "log_return": lr32,
            **feat_store[s],
        }
        dst = DST_DIR / f"{s}.npz"
        np.savez_compressed(dst, **out)
        b = dst.read_bytes()
        shard_sha256[s] = core.sha256_bytes(b)
        shard_bytes[s] = int(len(b))
        total += int(len(b))
        max_shard = max(max_shard, int(len(b)))
        per_symbol_prov[s] = {
            "n_bars": int(len(idx)),
            "shard": str(dst.relative_to(ROOT)),
            "shard_sha256": shard_sha256[s],
            "shard_bytes": int(len(b)),
            "source": "campaign70_tailrisk_5m (perp_close/log_price)",
            "source_sha256": shard_sha_meta.get(s),
            "source_bytes": int(shard_bytes_meta.get(s, -1)),
            "perp_close_nan": int(np.isnan(pc).sum()),
            "log_price_nan": int(np.isnan(lp).sum()),
            "log_return_nan": int(np.isnan(lr).sum()),
            "feature_nan_total": int(sum(np.isnan(feat_store[s][k]).sum()
                                         for k in FEATURE_KEYS)),
            "warmup_policy": "sign-transition base shares finite for t>=1 (NaN only "
                             "at t=0); {m}_L{L} NaN for t<L and finite (possibly "
                             "0.0) for t>=L; no interior/gap NaN on the gap-free "
                             "panel",
        }
        print(f"[C106] built {s}: {len(b)} bytes, {len(idx)} bars", flush=True)

    if max_shard >= PUSH_LIMIT_BYTES or total >= CACHE_BUDGET_BYTES:
        raise SystemExit(f"FATAL: C106 cache budget exceeded (max {max_shard} / "
                         f"total {total} bytes)")

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 106,
        "part": "panel_build",
        "interval": "5m",
        "bar_ms": BAR_MS,
        "source_interval": "usdt_m_5m_klines_taker_delta_ms",
        "source_campaign": 70,
        "source_cache": str(SRC_DIR.relative_to(ROOT)),
        "source_meta": str(SRC_META.relative_to(ROOT)),
        "source_meta_sha256": src_sha,
        "symbols": symbols,
        "n_symbols": len(symbols),
        "n_universe": len(symbols),
        "n_grid_bars": int(len(grid)),
        "window_start_month": WINDOW_START,
        "window_end_month": WINDOW_END,
        "grid_start_utc": pd_ts(grid[0]),
        "grid_end_utc": pd_ts(grid[-1]),
        "grid_construction": "intersection_of_c70_perp_5m_bars",
        "fields": ["index_ms", "perp_close", "log_price", "log_return", *FEATURE_KEYS],
        "storage": "per_asset_compressed_float32_npz_shards",
        "shard_dir": str(DST_DIR.relative_to(ROOT)),
        "shard_sha256": shard_sha256,
        "shard_bytes": shard_bytes,
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "cache_budget_bytes": CACHE_BUDGET_BYTES,
        "push_limit_bytes": PUSH_LIMIT_BYTES,
        "under_push_limit": bool(max_shard < PUSH_LIMIT_BYTES),
        "under_cache_budget": bool(total < CACHE_BUDGET_BYTES),
        "n_buckets_tod_dow": core.N_BUCKETS,
        "c106_params": {
            "share_window_equals_outer_lookback": True,
            "inner_base_window_bars": 0,
            "dispersion": "trailing population std of the sign-transition-share "
                          "base (uu/dd/ud/du shares) over outer lookbacks L; "
                          "C104 is level sign-count imbalance, C106 its dispersion, "
                          "C106 the transition-share dispersion",
            "measure": "price_only_cross_sectional_raw_return_sign_transition_share_dispersion_shock_mean_reversion",
            "universe": "per-asset causal raw-return per-bar sign-transition indicators "
                        "(uu/dd/ud/du after-up/after-down) over [t-L+1,t] -> four shares "
                        "-> trailing population std over L; SHORT high-dispersion extremity "
                        "/ LONG low-dispersion extremity; no beta, no residual, no moment "
                        "power, no median/MAD deviation, no turning-point/run-length "
                        "statistic, no return-value autocorrelation, not a conditional "
                        "sign-transition probability and not a sign-REVERSAL probability",
            "log_return_definition": "log_return_i[t]=log(perp_close_i[t]/perp_close_i[t-1]); "
                                     "0 at t=0; real, price-only, volume-free",
            "beta": "none (raw returns, no market hedge, no residual)",
            "sign_state": "s_i[t]=sign(r_i[t]) in {-1,0,+1} (0 for zero/NaN return), s_i[0]=0",
            "transition_definitions": {
                "uu_share_w": "1{s_t>0 and s_{t-1}>0} / denom over [t-L+1,t]",
                "dd_share_w": "1{s_t<0 and s_{t-1}<0} / denom over [t-L+1,t]",
                "ud_share_w": "1{s_t>0 and s_{t-1}<0} / denom over [t-L+1,t]",
                "du_share_w": "1{s_t<0 and s_{t-1}>0} / denom over [t-L+1,t]",
            },
            "measure_definitions": {
                "uu_share_std_L": "population std of uu_share over [t-L+1,t] (t>=L), else 0.0",
                "dd_share_std_L": "population std of dd_share over [t-L+1,t], else 0.0",
                "ud_share_std_L": "population std of ud_share over [t-L+1,t], else 0.0",
                "du_share_std_L": "population std of du_share over [t-L+1,t], else 0.0",
            },
            "lookbacks": list(LOOKBACKS),
            "warmup_bars": max(LOOKBACKS),
            "warmup_policy": "sign-transition base shares finite for t>=1 (NaN only at "
                             "t=0); each {m}_L{L} NaN for t<L and finite (possibly 0.0) "
                             "for t>=L; no interior/gap NaN on the real panel",
            "measures": list(MEASURES),
            "feature_keys": list(FEATURE_KEYS),
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "xsd_eps": XS_EPS,
            "placebo": "runner_per_asset_iid_permute_of_finite_log_return",
            "standardization": "runner per-bar cross-sectional z of each sign-transition-"
                               "share measure across the 10 assets, then causal trailing z "
                               "over ZLB_BARS=2016 (168h at 5m); eight DEV signals "
                               "(4 measures x dev/placebo); rank-based cross-sectional "
                               "tercile positions; fade short top/long bottom; "
                               "dollar-neutral; costs on turnover "
                               "(taker=fee+slip; maker_blend=0.5*fee+slip)",
            "zlb_bars": core.ZLB_BARS,
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; log_return=log(close[t]/close[t-1]) with 0 at "
            "t=0; 24 causal sign-transition-share dispersion measure arrays (4 measures x 6 "
            "lookbacks) float32, NaN only for t<L; uu_share_std_L/dd_share_std_L/"
            "ud_share_std_L/du_share_std_L are per-asset causal trailing-population-std "
            "(over outer lookback L) of the per-bar uu/dd/ud/du sign-transition SHARES "
            "over [t-L+1,t] (truncated at the panel start so the base series is finite "
            "for t>=1, NaN only at t=0), not a conditional sign-transition probability "
            "and not return-value autocorrelation). "
            "Runner applies a per-bar cross-sectional z across the 10 assets and a causal "
            "trailing z over ZLB_BARS=2016 (168h at 5m), then builds real + "
            "iid-permuted-placebo signals (seed 20261734), eight DEV signals, and runs the "
            "2592-config costed OOS grid. Single-leg dollar-neutral perp PnL with costs on "
            "turnover. Gates: cost slices {0,5,10,20,40}bps, exposure, OOS net beats B&H on "
            "WF 12/3/3 test windows; fail-closed. PRE-REGISTERED NaN policy: measures NaN "
            "only for t<L; runner z NaN where baseline degenerate; NaN-score bars weight 0."
        ),
        "funding_source": "not_applicable_price_only",
        "network_ingest": False,
        "resample": False,
        "real_data_only": True,
        "fabricated_data": False,
        "fetch_real_data_only": True,
        "fetch_fabricated_data": False,
        "executed_fills": False,
        "manifest_sha256": manifest_sha,
    }
    DST_META.write_text(json.dumps(meta, indent=2) + "\n")

    prov = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 106,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C70 USDT-M 5m perp_close/log_price derivation)",
        "note": "C106 features are a read-only derivation of real C70 panel perp_close/log_price "
                "(log_price=log(perp_close); log_return=log(close[t]/close[t-1]), 0 at t=0). "
                "Computes 24 causal sign-transition-share dispersion EXTREMITY measure arrays per asset "
                "(4 measures x 6 lookbacks) using only perp_close (price-only, volume-free), "
                "no network, no fabrication, no resampling. uu_share/dd_share/ud_share/"
                "du_share are per-asset causal per-bar sign-transition SHARE series "
                "(uu/dd/ud/du after-up/after-down conditional transition shares over "
                "[t-L+1,t]); each {m}_L{L} is their trailing population std over L, "
                "implemented literally, not a conditional sign-transition probability and "
                "not a sign-REVERSAL probability. Placebo is runner-side recomputation from "
                "an iid-permuted raw-return matrix (seed 20261734) with per-bar "
                "cross-sectional z and the same trailing z.",
        "interval": "5m",
        "bar_ms": BAR_MS,
        "window_start_month": WINDOW_START,
        "window_end_month": WINDOW_END,
        "n_months": 36,
        "symbols": symbols,
        "per_symbol": per_symbol_prov,
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "manifest_sha256": manifest_sha,
    }
    prov["meta_sha256"] = core.sha256_file(DST_META)
    prov["provenance_sha256"] = core.sha256_bytes(json.dumps(prov, indent=2).encode())
    DST_PROV.write_text(json.dumps(prov, indent=2) + "\n")

    return {
        "built": True,
        "campaign": 106,
        "part": "panel_build",
        "symbols": symbols,
        "n_symbols": len(symbols),
        "n_grid_bars": int(len(grid)),
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "under_push_limit": meta["under_push_limit"],
        "under_cache_budget": meta["under_cache_budget"],
        "meta_sha256": core.sha256_file(DST_META),
        "provenance_sha256": core.sha256_file(DST_PROV),
        "manifest_sha256": manifest_sha,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="emit a JSON summary")
    ap.add_argument("--force", action="store_true", help="rebuild panel even if verified")
    args = ap.parse_args(argv)
    panel = build_panel(force=args.force)
    print(json.dumps(panel, indent=2, default=core.jdefault))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
