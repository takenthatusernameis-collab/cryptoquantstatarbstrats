#!/usr/bin/env python3
"""Core computation/verification module for C166 -- Cross-Sectional Intraday
Exponentially-Weighted-VWAP Deviation Percentile (EW-CVP) Shock Mean Reversion.

Family: exponentially_weighted_vwap_deviation_percentile_shock_mean_reversion.
GENUINELY NEW, DISTINCT FROM C1-C165: close's position relative to its causal
trailing exponentially-weighted volume-weighted VWAP, normalized by the causal
trailing range width (OHLCV+volume). NOT C165 CVP (simple-sum trailing VWAP,
not exponentially weighted), NOT C164 CRTP (close position within trailing
range, no VWAP), NOT C106 (z-scored close-VWAP deviation normalized by rolling
std, not range width). Per bar t/asset i:
    tp_i[t] = (high[t]+low[t]+close[t])/3                          (typical price)
    vwap_i[t] = sum_{s=t-L+1..t} tp_i[s]*q_i[s]*decay**(t-s)
                 / sum_{s=t-L+1..t} q_i[s]*decay**(t-s)            (EW trailing VWAP)
    m_i[t] = min(low[t-L+1..t]), M_i[t] = max(high[t-L+1..t])      (causal range)
    cvp_i[t] = (close[t]-vwap_i[t]) / (M_i[t]-m_i[t]+EPS)          (0 if degenerate/non-finite)
Four causal trailing measures over L: cvp_level (mean cvp), cvp_dev (cvp - mean
cvp), cvp_volnorm (cvp / std cvp), cvp_rel (level - 0.5). Cross-sectional
rank_z -> D = top-tercile minus bottom-tercile (FRAC=1/3) -> causal trailing z
of D over ZLB=2016 (168h at 5m) -> gate ENTRY_Z=1.0 fade/flip; per-asset score
(|z|-ENTRY_Z)*sign*rank_z, sign=-1 on +gate (high cvp -> SHORT). Dollar-neutral,
exec t->t+1, rebalance every H bars. iid-permuted placebo seed 20261536 per
asset (permute finite cvp within asset, recompute all measures/z). 2592-config
grid: 4 cvp measures x {dev, iid-permuted-placebo} x 6 lookbacks {60,120,240,
480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
{0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend}. Fail-closed:
oos_edge_proven=true IFF exposure>0 AND ALL 5 cost slices {0,5,10,20,40}bps OOS
net>0 AND OOS net beats B&H on same windows; else COMPLETE_FORMAL_NEGATIVE/
RETRACTED (0/0/0 Holm+BH/both), multiple_testing binding.

Panel: data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV+volume, 10
assets BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/
AVAXUSDT/LTCUSDT, 26208 bars, 2026-08-01..2026-10-30, real_data_only=true,
fabricated_data=false). Derived panel: per-L cvp feature cache (real + placebo,
4 measures x 6 lookbacks x 2 variants = 48 arrays, 10 x 26208 float64) plus
6 per-L checkpoints (10 x 26208 float64, 8 arrays each). Uses high/low/close
and volume. No network, no fabrication, no resampling. The canonical 2592-config
sweep runner is scripts/run_c166_exponentially_weighted_vwap_deviation_percentile_shock_mr_costed_oos.py;
this module only builds/verifies the derived panel and shares its mechanics.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = Path(__file__).resolve().parent
CACHE_DIR = ROOT / "data" / "cache"
REPORTS_DIR = ROOT / "reports"

RUNNER_PATH = SCRIPT_DIR / "run_c166_exponentially_weighted_vwap_deviation_percentile_shock_mr_costed_oos.py"
BUILD_PATH = SCRIPT_DIR / "build_c166_exponentially_weighted_vwap_deviation_percentile_shock_mr_features.py"
PREFLIGHT_PATH = SCRIPT_DIR / "preflight_c166.py"
SELFTEST_PATH = SCRIPT_DIR / "selftest_c166.py"

PANEL_PATH = CACHE_DIR / "campaign290_ohlcv.pkl"
PANEL_META_PATH = CACHE_DIR / "campaign290_ohlcv.meta.json"
FEATURES_PATH = CACHE_DIR / "campaign166_exponentially_weighted_vwap_deviation_percentile_shock_mr_features.npz"
FEATURES_META_PATH = CACHE_DIR / "campaign166_exponentially_weighted_vwap_deviation_percentile_shock_mr_features.meta.json"
FEATURES_PROV_PATH = CACHE_DIR / "campaign166_exponentially_weighted_vwap_deviation_percentile_shock_mr_features.provenance.json"
CHECKPOINT_DIR = CACHE_DIR / "_ckp_c166_cvp_10x26208"
METRICS_PATH = CACHE_DIR / "campaign166_exponentially_weighted_vwap_deviation_percentile_shock_mr_metrics.npz"
ARTIFACT_PREFIX = "real_price_exponentially_weighted_vwap_deviation_percentile_shock_mr_costed_oos_"

FAMILY = "exponentially_weighted_vwap_deviation_percentile_shock_mean_reversion"
MEASURES = ("cvp_level", "cvp_dev", "cvp_volnorm", "cvp_rel")
LOOKBACKS = (60, 120, 240, 480, 960, 1920)
REBALANCES = (1, 4, 12)
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
SIGNALS = tuple(f"{m}_{kind}" for m in MEASURES for kind in ("dev", "placebo"))
PLACEBO_SEED = 20261536
FRAC = 1.0 / 3.0
ENTRY_Z = 1.0
ZLB_BARS = 168 * 12
N_TRIALS = 2592
COST_SLICES_BPS = (0, 5, 10, 20, 40)
ASSETS_5M = (
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
    "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT",
)
EPS = 1e-12
EXPECTED_N_BARS = 26208
EXPECTED_WINDOW_START = "2026-08-01T00:00:00Z"
EXPECTED_WINDOW_END = "2026-10-30T23:55:00Z"

_RUNNER: Any = None


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def jdefault(o):
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, pd.Timestamp):
        return str(o)
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"not serializable: {type(o)!r}")


def _load_runner():
    global _RUNNER
    if _RUNNER is None:
        spec = importlib.util.spec_from_file_location("c166_runner", RUNNER_PATH)
        if spec is None or spec.loader is None:
            raise SystemExit(f"FATAL: cannot load C166 runner at {RUNNER_PATH}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sys.modules[mod.__name__] = mod
        _RUNNER = mod
    return _RUNNER


def runner():
    return _load_runner()


def tool_shas() -> dict[str, str]:
    return {
        "build": sha256_file(BUILD_PATH),
        "core": sha256_file(Path(__file__)),
        "preflight": sha256_file(PREFLIGHT_PATH),
        "selftest": sha256_file(SELFTEST_PATH),
        "runner": sha256_file(RUNNER_PATH),
    }


def feature_keys() -> tuple[str, ...]:
    keys: list[str] = []
    for eidx, _name in enumerate(MEASURES):
        for L in LOOKBACKS:
            keys.append(f"e{eidx}_L{L}")
            keys.append(f"e{eidx}_L{L}_placebo")
    return tuple(keys)


def checkpoint_keys() -> tuple[str, ...]:
    keys: list[str] = []
    for eidx in range(len(MEASURES)):
        keys.append(f"e{eidx}")
        keys.append(f"e{eidx}_placebo")
    return tuple(keys)


def _panel_arrays(obj: dict) -> dict[str, np.ndarray]:
    cols = list(ASSETS_5M)
    out: dict[str, np.ndarray] = {}
    for key in ("opens", "highs", "lows", "closes", "volumes"):
        if key not in obj:
            raise KeyError(f"panel missing {key}")
        if not all(s in obj[key].columns for s in cols):
            raise KeyError(f"panel {key} missing symbols")
        out[key] = (obj[key][cols]
                    .apply(pd.to_numeric, errors="coerce")
                    .astype(float).values.T)
    return out


def load_panel(require: bool = True) -> dict[str, Any] | None:
    blockers: list[str] = []
    if not PANEL_META_PATH.exists():
        blockers.append(f"missing panel meta: {PANEL_META_PATH}")
    if not PANEL_PATH.exists():
        blockers.append(f"missing panel pkl: {PANEL_PATH}")
    if blockers:
        if require:
            raise SystemExit("FATAL: C166 panel unavailable:\n  - " + "\n  - ".join(blockers))
        return None
    try:
        meta = json.loads(PANEL_META_PATH.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"FATAL: cannot parse panel meta: {exc}")
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        blockers.append("panel meta is not real_data_only=true/fabricated_data=false")
    if meta.get("interval") != "5m":
        blockers.append(f"panel interval is {meta.get('interval')!r}, expected '5m'")
    if meta.get("window_start_utc") != EXPECTED_WINDOW_START:
        blockers.append(f"panel window_start_utc is {meta.get('window_start_utc')!r}")
    if meta.get("window_end_utc") != EXPECTED_WINDOW_END:
        blockers.append(f"panel window_end_utc is {meta.get('window_end_utc')!r}")
    if int(meta.get("n_bars", meta.get("rows", meta.get("expected_bars", -1)))) != EXPECTED_N_BARS:
        blockers.append(f"panel n_bars is {meta.get('n_bars', meta.get('rows', meta.get('expected_bars')))!r}, "
                        f"expected {EXPECTED_N_BARS}")
    try:
        obj = pd.read_pickle(PANEL_PATH)  # noqa: S301 - cached artifact with provenance
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"FATAL: cannot read panel pkl: {exc}")
    if not isinstance(obj, dict):
        raise SystemExit("FATAL: C166 panel pkl is not a dict of OHLCV frames")
    try:
        arrays = _panel_arrays(obj)
    except KeyError as exc:
        blockers.append(str(exc))
        arrays = {}
    panel_sha = sha256_file(PANEL_PATH)
    src_sha = meta.get("sha256_from_bytes")
    if src_sha and src_sha != panel_sha:
        blockers.append(f"panel sha256 mismatch: meta={src_sha} actual={panel_sha}")
    for key, arr in arrays.items():
        if arr.shape != (len(ASSETS_5M), EXPECTED_N_BARS):
            blockers.append(f"panel {key} shape {arr.shape} != "
                            f"({len(ASSETS_5M)}, {EXPECTED_N_BARS})")
        if not np.all(np.isfinite(arr)):
            blockers.append(f"panel {key} contains non-finite values")
    if blockers:
        if require:
            raise SystemExit("FATAL: C166 panel verification failed:\n  - " + "\n  - ".join(blockers))
        return None
    return {
        "opens": arrays["opens"],
        "highs": arrays["highs"],
        "lows": arrays["lows"],
        "closes": arrays["closes"],
        "volumes": arrays["volumes"],
        "meta": meta,
        "panel_sha256": panel_sha,
        "panel_meta_sha256": sha256_file(PANEL_META_PATH),
        "n_assets": len(ASSETS_5M),
        "n_bars": EXPECTED_N_BARS,
        "symbols": list(ASSETS_5M),
    }


def verify_panel(panel: dict[str, Any] | None) -> list[str]:
    if panel is None:
        return ["panel unavailable"]
    blockers: list[str] = []
    if panel["n_assets"] != 10:
        blockers.append(f"n_assets={panel['n_assets']} != 10")
    if panel["n_bars"] != EXPECTED_N_BARS:
        blockers.append(f"n_bars={panel['n_bars']} != {EXPECTED_N_BARS}")
    for key in ("opens", "highs", "lows", "closes", "volumes"):
        arr = panel[key]
        if arr.shape != (10, EXPECTED_N_BARS):
            blockers.append(f"{key} shape {arr.shape} != (10, 26208)")
        if not np.all(np.isfinite(arr)):
            blockers.append(f"{key} contains non-finite values")
    if not bool(panel["meta"].get("real_data_only", False)):
        blockers.append("panel meta real_data_only is not true")
    if bool(panel["meta"].get("fabricated_data", False)):
        blockers.append("panel meta fabricated_data is true")
    return blockers


def _spot_check(panel: dict[str, Any]) -> None:
    """Recompute L=60 from the raw panel and require bit-equality with the checkpoint."""
    r = runner()
    L = 60
    _L, real, plc = r._c166_measure_L(
        (L, panel["highs"], panel["lows"], panel["closes"], panel["volumes"], PLACEBO_SEED))
    ck_path = CHECKPOINT_DIR / f"cvp_L{L}.npz"
    if not ck_path.exists():
        raise SystemExit(f"FATAL: missing L{L} checkpoint for spot check: {ck_path}")
    with np.load(ck_path) as ck:
        for eidx, name in enumerate(MEASURES):
            for suffix, arr in (("", real), ("_placebo", plc)):
                expected = ck[f"e{eidx}{suffix}"]
                got = arr[name]
                if not np.allclose(expected, got, rtol=0.0, atol=0.0, equal_nan=True):
                    raise SystemExit(
                        f"FATAL: L{L} checkpoint {name}{suffix} does not match recomputation")


def _checkpoint_shas() -> tuple[dict[str, str], dict[str, int], int, int]:
    shas: dict[str, str] = {}
    bytes_map: dict[str, int] = {}
    total = 0
    max_b = 0
    for L in LOOKBACKS:
        p = CHECKPOINT_DIR / f"cvp_L{L}.npz"
        if not p.exists():
            raise SystemExit(f"FATAL: missing checkpoint {p}")
        b = p.read_bytes()
        shas[str(L)] = sha256_bytes(b)
        bytes_map[str(L)] = len(b)
        total += len(b)
        max_b = max(max_b, len(b))
    return shas, bytes_map, total, max_b


def _write_meta_prov(panel: dict[str, Any], feature_sha: str, feature_bytes: int,
                     ck_shas: dict[str, str], ck_bytes: dict[str, int],
                     total_ck: int, max_ck: int) -> tuple[dict, dict]:
    manifest = {L: ck_shas[L] for L in sorted(ck_shas, key=lambda x: int(x))}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())
    tools = tool_shas()
    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 166,
        "part": "panel_build",
        "interval": "5m",
        "source_panel": str(PANEL_PATH.relative_to(ROOT)),
        "source_panel_sha256": panel["panel_sha256"],
        "source_panel_meta": str(PANEL_META_PATH.relative_to(ROOT)),
        "source_panel_meta_sha256": panel["panel_meta_sha256"],
        "symbols": list(ASSETS_5M),
        "n_assets": 10,
        "n_bars": EXPECTED_N_BARS,
        "window_start_utc": EXPECTED_WINDOW_START,
        "window_end_utc": EXPECTED_WINDOW_END,
        "features_path": str(FEATURES_PATH.relative_to(ROOT)),
        "features_sha256": feature_sha,
        "features_bytes": int(feature_bytes),
        "feature_keys": list(feature_keys()),
        "n_feature_arrays": len(feature_keys()),
        "checkpoint_dir": str(CHECKPOINT_DIR.relative_to(ROOT)),
        "checkpoint_sha256": ck_shas,
        "checkpoint_bytes": ck_bytes,
        "total_checkpoint_bytes": int(total_ck),
        "max_checkpoint_bytes": int(max_ck),
        "manifest_sha256": manifest_sha,
        "manifest": manifest,
        "storage": "single_compressed_float64_npz_features_cache_plus_per_L_checkpoints",
        "real_data_only": True,
        "fabricated_data": False,
        "network_ingest": False,
        "resample": False,
        "executed_fills": False,
        "c166_params": {
            "family": FAMILY,
            "measures": list(MEASURES),
            "lookbacks": [int(L) for L in LOOKBACKS],
            "rebalances": [int(H) for H in REBALANCES],
            "fees": [float(f) for f in FEES],
            "slips": [float(s) for s in SLIPS],
            "cost_variants": list(COST_VARIANTS),
            "placebo_seed": PLACEBO_SEED,
            "zlb_bars": ZLB_BARS,
            "entry_z": ENTRY_Z,
            "frac": FRAC,
            "n_trials": N_TRIALS,
            "cost_slices_bps": list(COST_SLICES_BPS),
            "n_side_tercile": 3,
            "uses": ["high", "low", "close", "volume"],
            "unused": ["open", "quote_volume"],
        },
        "field_definition": (
            "Per asset i and bar t, causal typical price tp_i[t]=(high[t]+low[t]+close[t])/3; "
            "causal exponentially-weighted volume-weighted trailing VWAP vwap_i[t]=sum_{s=t-L+1..t} "
            "tp_i[s]*q_i[s]*decay**(t-s) / sum_{s=t-L+1..t} q_i[s]*decay**(t-s) over valid bars "
            "(finite tp, volume>0) within trailing L, decay=0.5**(1/L); causal trailing range "
            "m_i[t]=min(low[t-L+1..t]), M_i[t]=max(high[t-L+1..t]) (bars <= t only). "
            "cvp_i[t]=(close[t]-vwap_i[t])/(M_i[t]-m_i[t]+EPS) with 0.0 when M<=m or non-finite. "
            "Four causal trailing measures over L: cvp_level=trailing mean of cvp; cvp_dev=cvp - "
            "trailing mean of cvp; cvp_volnorm=cvp / trailing std of cvp (NaN where std==0); "
            "cvp_rel=cvplevel - 0.5 (distance from neutral 0.5). Real + iid-permuted placebo "
            "(seed 20261536, per-asset permutation of finite cvp preserving the cvp marginal and "
            "NaN pattern, then all measures recomputed). NaN only for insufficient trailing "
            "history (and volnorm on zero-std windows); no interior gap NaN for level/dev/rel. "
            "Runner applies per-bar cross-sectional rank_z, D=top-bottom tercile spread "
            "(FRAC=1/3), causal trailing z over ZLB_BARS=2016, fade/flip when |z|>=ENTRY_Z=1.0, "
            "score=(|z|-ENTRY_Z)*sign*rank_z, sign=-1 on +gate so high cvp -> SHORT, exec "
            "t->t+1, rebalance every H bars, dollar-neutral single-leg perp PnL, costs on "
            "turnover (taker=fee+slip; maker_blend=0.5*fee+slip). 2592 configs. Fail-closed on "
            "5 cost slices {0,5,10,20,40}bps plus B&H."
        ),
        "tool_sha256": tools,
    }
    FEATURES_META_PATH.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    per_L: dict[str, Any] = {}
    for L in LOOKBACKS:
        p = CHECKPOINT_DIR / f"cvp_L{L}.npz"
        with np.load(p) as ck:
            real_fin = float(np.mean([np.isfinite(ck[f"e{e}"]).mean()
                                     for e in range(len(MEASURES))]))
            plc_fin = float(np.mean([np.isfinite(ck[f"e{e}_placebo"]).mean()
                                     for e in range(len(MEASURES))]))
            differs = all(not np.allclose(ck[f"e{e}"], ck[f"e{e}_placebo"],
                                          rtol=0.0, atol=0.0, equal_nan=True)
                          for e in range(len(MEASURES)))
        per_L[str(L)] = {
            "checkpoint": str(p.relative_to(ROOT)),
            "checkpoint_sha256": ck_shas[str(L)],
            "checkpoint_bytes": int(ck_bytes[str(L)]),
            "arrays": list(checkpoint_keys()),
            "mean_real_finite_fraction": real_fin,
            "mean_placebo_finite_fraction": plc_fin,
            "placebo_differs_from_real": bool(differs),
        }
    prov = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 166,
        "part": "provenance",
        "source_host": "data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV+volume)",
        "note": ("C166 EW-CVP features are a read-only derivation of real campaign290 "
                 "5m OHLCV+volume using high/low/close and volume (exponentially-weighted "
                 "volume-weighted trailing VWAP + trailing range); no network, no fabrication, "
                 "no resampling. Per-L checkpoints hold 8 arrays (4 measures real + "
                 "4 placebo) of shape (10, 26208) float64; the features npz holds "
                 "48 arrays (4 measures x 6 lookbacks x real/placebo)."),
        "interval": "5m",
        "window_start_utc": EXPECTED_WINDOW_START,
        "window_end_utc": EXPECTED_WINDOW_END,
        "n_assets": 10,
        "n_bars": EXPECTED_N_BARS,
        "symbols": list(ASSETS_5M),
        "per_L": per_L,
        "total_checkpoint_bytes": int(total_ck),
        "max_checkpoint_bytes": int(max_ck),
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "manifest_sha256": manifest_sha,
    }
    prov["meta_sha256"] = sha256_file(FEATURES_META_PATH)
    prov["provenance_sha256"] = sha256_bytes(json.dumps(prov, indent=2).encode())
    FEATURES_PROV_PATH.write_text(json.dumps(prov, indent=2) + "\n", encoding="utf-8")
    return meta, prov


def build_features(force: bool = False, n_workers: int = 8) -> dict[str, Any]:
    panel = load_panel(require=True)
    blockers = verify_panel(panel)
    if blockers:
        raise SystemExit("FATAL: C166 panel verification failed:\n  - " + "\n  - ".join(blockers))
    if force:
        shutil.rmtree(CHECKPOINT_DIR, ignore_errors=True)
        if FEATURES_PATH.exists():
            FEATURES_PATH.unlink()
    r = runner()
    r.build_underlying(panel["highs"], panel["lows"], panel["closes"],
                       panel["volumes"], LOOKBACKS, n_workers=n_workers)
    if not FEATURES_PATH.exists():
        raise SystemExit(f"FATAL: features cache was not written: {FEATURES_PATH}")
    _spot_check(panel)
    ck_shas, ck_bytes, total_ck, max_ck = _checkpoint_shas()
    feature_sha = sha256_file(FEATURES_PATH)
    feature_bytes = int(FEATURES_PATH.stat().st_size)
    meta, prov = _write_meta_prov(panel, feature_sha, feature_bytes,
                                  ck_shas, ck_bytes, total_ck, max_ck)
    ready, blockers, info = verify_outputs(deep=False)
    if blockers:
        raise SystemExit("FATAL: post-build verification failed:\n  - " + "\n  - ".join(blockers))
    return {
        "built": True,
        "campaign": 166,
        "features_sha256": feature_sha,
        "features_bytes": feature_bytes,
        "checkpoint_total_bytes": int(total_ck),
        "checkpoint_max_bytes": int(max_ck),
        "meta_sha256": sha256_file(FEATURES_META_PATH),
        "provenance_sha256": sha256_file(FEATURES_PROV_PATH),
        "manifest_sha256": meta["manifest_sha256"],
        "ready": True,
        "blocked_reasons": [],
        "n_feature_arrays": len(feature_keys()),
        "n_assets": 10,
        "n_bars": EXPECTED_N_BARS,
        "ts": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
    }


def _prefix_finite_ok(a: np.ndarray) -> bool:
    """True when each row's NaNs form a prefix (no NaN after the first finite)."""
    finite = np.isfinite(a)
    if not finite.any():
        return True
    first = np.argmax(finite, axis=1)
    has = finite.any(axis=1)
    cols = np.arange(a.shape[1])[None, :]
    after = cols > first[:, None]
    bad = has[:, None] & after & ~finite
    return not bool(bad.any())


def _feature_health(feats: dict[str, np.ndarray]) -> tuple[list[str], dict[str, float]]:
    blockers: list[str] = []
    finite_frac: dict[str, float] = {}
    expected = set(feature_keys())
    actual = set(feats)
    if actual != expected:
        missing = sorted(expected - actual)[:10]
        extra = sorted(actual - expected)[:10]
        blockers.append(f"feature key set mismatch (missing={missing}, extra={extra})")
    for key in sorted(expected & actual):
        arr = feats[key]
        if arr.shape != (10, EXPECTED_N_BARS):
            blockers.append(f"{key} shape {arr.shape} != (10, {EXPECTED_N_BARS})")
            continue
        ff = float(np.isfinite(arr).mean())
        finite_frac[key] = ff
        try:
            eidx = int(key.split("_")[0][1:])
        except (ValueError, IndexError):
            eidx = 0
        is_volnorm = MEASURES[eidx] == "cvp_volnorm"
        threshold = 0.90 if is_volnorm else 0.975
        if ff < threshold:
            blockers.append(f"{key} finite fraction {ff:.6f} < {threshold}")
        if not key.endswith("_placebo") and not _prefix_finite_ok(arr):
            blockers.append(f"{key} has non-prefix/interior NaN")
    # placebo must differ from real for every measure/L
    for eidx, name in enumerate(MEASURES):
        for L in LOOKBACKS:
            real = feats.get(f"e{eidx}_L{L}")
            plc = feats.get(f"e{eidx}_L{L}_placebo")
            if real is None or plc is None:
                continue
            if np.allclose(real, plc, rtol=0.0, atol=0.0, equal_nan=True):
                blockers.append(f"placebo equals real for {name}_L{L}")
    return blockers, finite_frac


def verify_outputs(deep: bool = True) -> tuple[bool, list[str], dict[str, Any]]:
    blockers: list[str] = []
    info: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 166,
    }
    panel = None
    try:
        panel = load_panel(require=False)
    except SystemExit as exc:  # noqa: BLE001
        blockers.append(str(exc))
    if panel is not None:
        blockers.extend(verify_panel(panel))
        info["panel_sha256"] = panel["panel_sha256"]
        info["panel_meta_sha256"] = panel["panel_meta_sha256"]
        info["n_assets"] = panel["n_assets"]
        info["n_bars"] = panel["n_bars"]

    meta: dict | None = None
    prov: dict | None = None
    if FEATURES_META_PATH.exists():
        try:
            meta = json.loads(FEATURES_META_PATH.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            blockers.append(f"cannot parse features meta: {exc}")
    else:
        blockers.append(f"missing features meta: {FEATURES_META_PATH}")
    if FEATURES_PROV_PATH.exists():
        try:
            prov = json.loads(FEATURES_PROV_PATH.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            blockers.append(f"cannot parse features provenance: {exc}")
    else:
        blockers.append(f"missing features provenance: {FEATURES_PROV_PATH}")

    feats: dict[str, np.ndarray] | None = None
    if FEATURES_PATH.exists():
        try:
            with np.load(FEATURES_PATH) as z:
                feats = {k: z[k] for k in z.files}
            info["features_sha256"] = sha256_file(FEATURES_PATH)
            info["features_bytes"] = int(FEATURES_PATH.stat().st_size)
            fb, ff = _feature_health(feats)
            blockers.extend(fb)
            info["finite_fractions"] = ff
        except Exception as exc:  # noqa: BLE001
            blockers.append(f"cannot read features npz: {exc}")
    else:
        blockers.append(f"missing features npz: {FEATURES_PATH}")

    ck_shas: dict[str, str] = {}
    ck_bytes: dict[str, int] = {}
    if CHECKPOINT_DIR.exists():
        for L in LOOKBACKS:
            p = CHECKPOINT_DIR / f"cvp_L{L}.npz"
            if not p.exists():
                blockers.append(f"missing checkpoint: {p}")
                continue
            b = p.read_bytes()
            ck_shas[str(L)] = sha256_bytes(b)
            ck_bytes[str(L)] = len(b)
            try:
                with np.load(p) as z:
                    if set(z.files) != set(checkpoint_keys()):
                        blockers.append(f"checkpoint L{L} key set mismatch: {z.files}")
                    for k in checkpoint_keys():
                        if z[k].shape != (10, EXPECTED_N_BARS):
                            blockers.append(f"checkpoint L{L} {k} shape {z[k].shape}")
            except Exception as exc:  # noqa: BLE001
                blockers.append(f"cannot read checkpoint L{L}: {exc}")
    else:
        blockers.append(f"missing checkpoint dir: {CHECKPOINT_DIR}")

    if meta is not None:
        if meta.get("campaign") != 166:
            blockers.append("features meta campaign != 166")
        if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
            blockers.append("features meta is not real_data_only=true/fabricated_data=false")
        if meta.get("features_sha256") != info.get("features_sha256"):
            blockers.append("features meta features_sha256 != current features npz sha")
        if int(meta.get("features_bytes", -1)) != int(info.get("features_bytes", -2)):
            blockers.append("features meta features_bytes != current features npz size")
        if meta.get("manifest_sha256") != sha256_bytes(
                json.dumps(meta.get("manifest", {}), sort_keys=True).encode()):
            blockers.append("features meta manifest_sha256 mismatch")
        if meta.get("manifest") != ck_shas:
            blockers.append("features meta manifest != current checkpoint SHAs")
        if meta.get("checkpoint_sha256") != ck_shas:
            blockers.append("features meta checkpoint_sha256 != current checkpoint SHAs")
        if meta.get("checkpoint_bytes") != ck_bytes:
            blockers.append("features meta checkpoint_bytes != current checkpoint sizes")
        tools = tool_shas()
        if meta.get("tool_sha256") != tools:
            blockers.append("features meta tool_sha256 != current tool SHAs")
        info["meta_sha256"] = sha256_file(FEATURES_META_PATH)
        info["manifest_sha256"] = meta.get("manifest_sha256")
        info["feature_keys"] = len(meta.get("feature_keys", []))
        info["tool_sha256"] = tools
    if prov is not None:
        if meta is not None:
            if prov.get("meta_sha256") != sha256_file(FEATURES_META_PATH):
                blockers.append("provenance meta_sha256 != features meta sha")
            if prov.get("manifest_sha256") != meta.get("manifest_sha256"):
                blockers.append("provenance manifest_sha256 != features meta manifest_sha256")
        prov_wo = {k: v for k, v in prov.items() if k != "provenance_sha256"}
        if prov.get("provenance_sha256") != sha256_bytes(json.dumps(prov_wo, indent=2).encode()):
            blockers.append("provenance provenance_sha256 mismatch")
        info["provenance_sha256"] = sha256_file(FEATURES_PROV_PATH)

    # features == checkpoints for every array
    if feats is not None and CHECKPOINT_DIR.exists() and not any(
            b.startswith("missing checkpoint") for b in blockers):
        for eidx, name in enumerate(MEASURES):
            for L in LOOKBACKS:
                try:
                    with np.load(CHECKPOINT_DIR / f"cvp_L{L}.npz") as ck:
                        real = ck[f"e{eidx}"]
                        plc = ck[f"e{eidx}_placebo"]
                except Exception:  # noqa: BLE001
                    continue
                fr = feats.get(f"e{eidx}_L{L}")
                fp = feats.get(f"e{eidx}_L{L}_placebo")
                if fr is None or fp is None:
                    continue
                if not np.allclose(fr, real, rtol=0.0, atol=0.0, equal_nan=True):
                    blockers.append(f"features L{L} {name} != checkpoint")
                if not np.allclose(fp, plc, rtol=0.0, atol=0.0, equal_nan=True):
                    blockers.append(f"features L{L} {name}_placebo != checkpoint")

    if deep and panel is not None and not blockers:
        try:
            _spot_check(panel)
            info["deep_spot_check"] = "L60 recomputation bit-equal to checkpoint"
        except SystemExit as exc:
            blockers.append(str(exc))

    info["ready"] = len(blockers) == 0
    info["blocked_reasons"] = blockers
    return (len(blockers) == 0), blockers, info
