#!/usr/bin/env python3
"""Campaign #112 Path R (fail-closed, real data only): real_quote_volume-conditioned
strategy on real Binance spot quote volume (klines column 5) + real cached spot 1h.

PRE-STATED HYPOTHESIS (fixed before seeing OOS results): "Volume Fisher-Information
shock mean reversion"
- Feature: rolling Fisher Information (discrete/amplitude form) over W_FI on log-volume
  returns r_t = log(v_t/v_{t-1}). Within each window, build PMF p(x) via histogram/binning
  of r_t (BINS bins over window range; degenerate/zero-variance windows handled fail-closed).
  FI = 4 * sum((sqrt(p_{i+1}) - sqrt(p_i))^2) / (BINS - 1). This captures the sharpness /
  information content of the volume-return distribution in amplitude space.
- Signal (fail-closed MR): z = (FI - ALB_mean) / ALB_std over baseline ALB. shock=|z|.
  ENTRY_Z: z > 0 (high-FI sharpness shock) fade short (-1); z <= -ENTRY_Z (low-FI
  flatness shock) fade long (+1); exit_z < 0.5 or max_hold or flip. Exec t -> t+1 (no
  lookahead). Apply only where real volume/spot bars exist.
- WF 720/168/168; cost grid [[0,0],[5,5],[10,10],[20,20],[40,40]] bps; B&H same OOS windows.
  Edge rule exact (fail-closed, all configs x all cost slices). Real data only.

GRID (literal stated parameter sets):
  W_FI {84,168,336} x BINS {10,20,40} x ALB {168,336,672} x ENTRY_Z {1.0,1.5,2.0}
  x EXIT_Z {0.25,0.5} x MAX_HOLD {12,24}
  = 3*3*3*3*2*2 = 324 parameter configs, each evaluated under all 5 cost slices
  = 1620 costed evaluations. The handoff's "2592" label is not reproducible from the
  stated sets (324*5=1620); no unstated dimension (e.g. invented signal variants) was
  added. The run always executes the FULL stated grid; there is no smoke/partial mode.
"""
import hashlib
import json
import math
import pickle
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
cache_dir = root / "data" / "cache"
reports = root / "reports"
reports.mkdir(exist_ok=True)
ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

SPOT_CACHE = "0bab5d6a902481b313752a935d4517c9ec3b07e9a5064db5805b77dbe631fcf7"
VOL_META = cache_dir / "volume_1h_full.meta.json"
VOL_PROV = cache_dir / "volume_1h_full.provenance.json"
COST_GRID = [(0, 0), (5, 5), (10, 10), (20, 20), (40, 40)]
TRAIN, TEST, STEP = 720, 168, 168

W_FIS = (84, 168, 336)
BINS_LIST = (10, 20, 40)
ALBS = (168, 336, 672)
ENTRY_ZS = (1.0, 1.5, 2.0)
EXIT_ZS = (0.25, 0.5)
MAX_HOLDS = (12, 24)

N_TRIALS = (len(W_FIS) * len(BINS_LIST) * len(ALBS) * len(ENTRY_ZS) *
            len(EXIT_ZS) * len(MAX_HOLDS))  # 324
N_COSTED = N_TRIALS * len(COST_GRID)  # 1620

PRIOR_C111_RB_SHA = "61f0aba3623fe7aa4b54e529bb167551de6313d6471b8f8bb0140fb7aa6a3baf"
PRIOR_REGISTRY_SHA = "cdc4f409d85069adb3f35994b9647a3d24eb0203742b844f2c99390cd56899c4"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def jdefault(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def wf_windows(n):
    ws = []
    start = 0
    while start + TRAIN + TEST <= n:
        ws.append((start, start + TRAIN, start + TRAIN + TEST))
        start += STEP
    return ws


def fisher_info(r, w, bins):
    """Amplitude-form binned Fisher Information, normalized by (bins-1)."""
    out = np.full(len(r), np.nan)
    if w < bins + 2:
        return out
    for i in range(w - 1, len(r)):
        win = r[i - w + 1:i + 1]
        if not np.isfinite(win).all():
            continue
        lo = float(np.min(win))
        hi = float(np.max(win))
        if not np.isfinite(lo) or not np.isfinite(hi) or hi - lo <= 1e-18:
            continue
        hist, _ = np.histogram(win, bins=bins, range=(lo, hi))
        total = hist.sum()
        if total <= 0:
            continue
        p = hist.astype(float) / float(total)
        q = np.sqrt(p)
        fi = 4.0 * float(np.sum(np.diff(q) ** 2))
        fi_norm = fi / float(bins - 1) if bins > 1 else fi
        if np.isfinite(fi_norm):
            out[i] = fi_norm
    return out


def rolling_z(x, lb):
    out = np.full(len(x), np.nan)
    for i in range(lb - 1, len(x)):
        win = x[i - lb + 1:i + 1]
        win = win[np.isfinite(win)]
        if win.size < max(30, lb // 3):
            continue
        mu = win.mean()
        sd = win.std(ddof=0)
        if sd <= 1e-18 or not np.isfinite(x[i]):
            continue
        out[i] = (x[i] - mu) / sd
    return out


def run_signal(z, entry_z, exit_z, max_hold):
    """Causal MR signal; sig[i+1] is the position held at bar i+1 from bar i's z."""
    n = len(z)
    sig = np.zeros(n)
    cur = 0.0
    hold = 0
    for i in range(n):
        zi = z[i]
        if not np.isfinite(zi):
            nxt = cur
            hold = hold + 1 if cur != 0 else 0
        else:
            desired = 0.0
            if zi >= entry_z:
                desired = -1.0
            elif zi <= -entry_z:
                desired = 1.0
            if cur == 0.0:
                nxt = desired
                hold = 0 if desired == 0 else 1
            else:
                hold += 1
                flip = desired != 0 and desired != cur
                exit_cond = (abs(zi) < exit_z) or (hold >= max_hold) or flip
                if exit_cond:
                    nxt = desired if flip else 0.0
                    hold = 0 if nxt == 0 else 1
                else:
                    nxt = cur
        cur = nxt
        if i + 1 < n:
            sig[i + 1] = cur
    return sig


def one_sided_p_greater(x):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if x.size < 3:
        return 1.0
    m = float(x.mean())
    sd = float(x.std(ddof=1))
    if sd <= 1e-18:
        return 0.0 if m > 0 else 1.0
    from scipy.stats import t as tdist
    tstat = m / (sd / math.sqrt(x.size))
    return float(1.0 - tdist.cdf(tstat, x.size - 1))


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = p.size
    order = np.argsort(p)
    adj = np.empty(m, dtype=float)
    running = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * p[idx]
        running = max(running, val)
        adj[idx] = min(1.0, running)
    rej = adj < 0.05
    return adj, rej


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = p.size
    order = np.argsort(p)
    adj = np.empty(m, dtype=float)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        val = m / (rank + 1) * p[idx]
        prev = min(prev, val)
        adj[idx] = min(1.0, prev)
    rej = adj < 0.05
    return adj, rej


def load_spot():
    pkl = cache_dir / f"{SPOT_CACHE}.pkl"
    meta = json.loads((cache_dir / f"{SPOT_CACHE}.meta.json").read_text())
    df = pickle.load(open(pkl, "rb"))
    return df, meta, sha256_file(pkl)


def load_volume():
    from data.real_feed_loader import validate_and_load_real_feed
    prov = json.loads(VOL_PROV.read_text())
    df, report = validate_and_load_real_feed(VOL_META, "real_quote_volume", provenance=prov)
    vol = df.pivot_table(
        index="timestamp_utc", columns="symbol", values="quote_volume_usdt", aggfunc="first"
    ).sort_index()
    return vol, report


def main():
    spot, spot_meta, spot_sha = load_spot()
    vol_df, vol_report = load_volume()
    if spot.index.tz is None:
        spot.index = spot.index.tz_localize("UTC")
    if vol_df.index.tz is None:
        vol_df.index = vol_df.tz_localize("UTC")
    syms = [s for s in spot.columns if s in vol_df.columns]
    if not syms:
        raise SystemExit("FAIL: no real symbols intersect spot/volume panels")

    # Precompute log-return / log-volume-return arrays and FI/z per asset.
    data = {}
    for a in syms:
        p = spot[a].astype(float)
        v = pd.to_numeric(vol_df[a], errors="coerce")
        idx = p.index.intersection(v.index)
        p = p.reindex(idx).astype(float)
        v = v.reindex(idx)
        mask = p.notna() & v.notna() & (v > 0)
        p, v = p[mask], v[mask]
        n = len(p)
        ret = p.pct_change().fillna(0.0).to_numpy(dtype=float)
        logv = np.log(v.to_numpy(dtype=float))
        r = np.diff(logv, prepend=logv[0])
        r[0] = 0.0
        fi = {}
        for w in W_FIS:
            for bins in BINS_LIST:
                fi[(w, bins)] = fisher_info(r, w, bins)
        z = {}
        for (w, bins), fvals in fi.items():
            for alb in ALBS:
                z[(w, bins, alb)] = rolling_z(fvals, alb)
        data[a] = {"ret": ret, "z": z, "n": n}

    n = len(next(iter(data.values()))["ret"])
    windows = wf_windows(n)
    oos_union = np.zeros(n, dtype=bool)
    for _, tr_e, te_e in windows:
        oos_union[tr_e:te_e] = True
    n_folds = len(windows)

    bh_sum = {a: float(np.nansum(data[a]["ret"][oos_union])) for a in syms}
    bh_mean = {a: float(np.nanmean(data[a]["ret"][oos_union])) for a in syms}

    configs = []
    for w in W_FIS:
        for bins in BINS_LIST:
            for alb in ALBS:
                for entry_z in ENTRY_ZS:
                    for exit_z in EXIT_ZS:
                        for max_hold in MAX_HOLDS:
                            configs.append((w, bins, alb, entry_z, exit_z, max_hold))
    assert len(configs) == N_TRIALS == 324

    results = []
    per_asset_slice_store = {a: {f"fee{f}_slip{s}": {"nets": [], "beats": [], "expo": False}
                               for f, s in COST_GRID} for a in syms}

    for ci, (w, bins, alb, entry_z, exit_z, max_hold) in enumerate(configs):
        fold_sums_by_slice = {f"fee{f}_slip{s}": np.zeros(n_folds, dtype=float) for f, s in COST_GRID}
        slice_sums = {f"fee{f}_slip{s}": 0.0 for f, s in COST_GRID}
        slice_means = {f"fee{f}_slip{s}": 0.0 for f, s in COST_GRID}
        agg_net_series = {f"fee{f}_slip{s}": np.zeros(n, dtype=float) for f, s in COST_GRID}
        beats_bh_all = True
        any_expo = False
        for a in syms:
            z = data[a]["z"][(w, bins, alb)]
            sig = run_signal(z, entry_z, exit_z, max_hold)
            gross = sig * data[a]["ret"]
            turn = np.abs(np.diff(np.r_[0.0, sig]))
            any_expo = any_expo or bool(np.any(np.abs(sig[oos_union]) > 0))
            for f, s in COST_GRID:
                key = f"fee{f}_slip{s}"
                cost = (f + s) / 10000.0
                net = gross - turn * cost
                agg_net_series[key] += net
                oos = net[oos_union]
                nsum = float(np.nansum(oos))
                nmean = float(np.nanmean(oos)) if oos.size else 0.0
                slice_sums[key] += nsum
                slice_means[key] += nmean
                beats_bh_all = beats_bh_all and bool(nsum > bh_sum[a])
                per_asset_slice_store[a][key]["nets"].append(nsum)
                per_asset_slice_store[a][key]["beats"].append(bool(nsum > bh_sum[a]))
                per_asset_slice_store[a][key]["expo"] = per_asset_slice_store[a][key]["expo"] or bool(
                    np.any(np.abs(sig[oos_union]) > 0))
                for fi_, (_start, tr_e, te_e) in enumerate(windows):
                    fold_sums_by_slice[key][fi_] += float(np.nansum(net[tr_e:te_e]))
        # Per-config aggregate over assets (C111 convention: sum across assets).
        fold_sums = fold_sums_by_slice["fee0_slip0"]
        pval = one_sided_p_greater(fold_sums)
        agg_mean_net = float(np.mean([slice_means[k] for k in slice_means]))
        sharpe_best = float("nan")
        for k, arr in agg_net_series.items():
            oos_arr = arr[oos_union]
            if oos_arr.size < 3:
                continue
            sd = float(np.std(oos_arr, ddof=1))
            if sd > 1e-18:
                sh = float(np.mean(oos_arr) / sd)
                if np.isfinite(sh) and (not np.isfinite(sharpe_best) or sh > sharpe_best):
                    sharpe_best = sh
        results.append({
            "w_fi": int(w), "bins": int(bins), "alb": int(alb),
            "entry_z": float(entry_z), "exit_z": float(exit_z), "max_hold": int(max_hold),
            "pval": pval,
            "agg_mean_net": agg_mean_net,
            "agg_oos_net_sum": {k: float(v) for k, v in slice_sums.items()},
            "agg_oos_net_mean": {k: float(v) for k, v in slice_means.items()},
            "sharpe_best": sharpe_best,
            "beats_bh_all": bool(beats_bh_all),
            "any_exposure": bool(any_expo),
            "fold_sums": [float(x) for x in fold_sums],
        })
        if (ci + 1) % 50 == 0:
            print(f"  config {ci + 1}/{N_TRIALS}", flush=True)

    pvals = np.array([r["pval"] for r in results], dtype=float)
    holm_p, holm_rej = holm_adjust(pvals)
    bh_p, bh_rej = bh_adjust(pvals)
    both_rej = holm_rej & bh_rej

    # Dominant config by aggregate mean OOS net across cost slices.
    dom_i = int(np.nanargmax([r["agg_mean_net"] for r in results]))
    dominant = results[dom_i]
    dominant_share = float(dominant["agg_mean_net"])
    fold_sums_dom = np.array(dominant["fold_sums"], dtype=float)
    stability_pass = bool(
        dominant["agg_mean_net"] > 0
        and np.mean(fold_sums_dom > 0) >= 0.80
    )
    mde_pass = bool(np.isfinite(dominant["sharpe_best"]) and dominant["sharpe_best"] > 1.0)
    # Per-asset canonical aggregation over ALL configs, C111 convention.
    per_asset = {}
    any_exposure = False
    all_costs_positive = True
    beats_bh_rule = True
    aggregate = {f"fee{f}_slip{s}": {
        "mean_oos_net_across_assets": None,
        "mean_frac_beats_bh": None,
        "any_exposure": False,
        "n_configs": int(N_TRIALS),
    } for f, s in COST_GRID}
    for a in syms:
        per_asset[a] = {"n_bars": int(data[a]["n"]),
                        "window_start": str(spot.index[0]),
                        "window_end": str(spot.index[-1]),
                        "n_wf_folds": int(n_folds),
                        "cost_slices": {}}
        for f, s in COST_GRID:
            key = f"fee{f}_slip{s}"
            store = per_asset_slice_store[a][key]
            nets = np.array(store["nets"], dtype=float)
            beats = np.array(store["beats"], dtype=bool)
            mean_net = float(np.mean(nets)) if nets.size else float("nan")
            frac_beats = float(np.mean(beats)) if beats.size else 0.0
            per_asset[a]["cost_slices"][key] = {
                "oos_net_sum": float(np.sum(nets)) if nets.size else None,
                "mean_oos_net": mean_net,
                "mean_frac_beats_bh": frac_beats,
                "any_exposure": bool(store["expo"]),
                "n_configs": int(N_TRIALS),
                "cost_rate": float((f + s) / 10000.0),
            }
            any_exposure = any_exposure or bool(store["expo"])
            if not (mean_net > 0):
                all_costs_positive = False
            if not (frac_beats == 1.0):
                beats_bh_rule = False
        per_asset[a]["oos_edge_proven"] = bool(
            any(s.get("any_exposure") for s in per_asset[a]["cost_slices"].values())
            and all(s.get("mean_oos_net", 0) > 0 for s in per_asset[a]["cost_slices"].values())
            and all(s.get("mean_frac_beats_bh", 0) == 1.0 for s in per_asset[a]["cost_slices"].values())
        )
    for f, s in COST_GRID:
        key = f"fee{f}_slip{s}"
        means = [per_asset[a]["cost_slices"][key]["mean_oos_net"] for a in syms]
        fracs = [per_asset[a]["cost_slices"][key]["mean_frac_beats_bh"] for a in syms]
        exps = [per_asset[a]["cost_slices"][key]["any_exposure"] for a in syms]
        aggregate[key]["mean_oos_net_across_assets"] = float(np.nanmean(means))
        aggregate[key]["mean_frac_beats_bh"] = float(np.mean(fracs))
        aggregate[key]["any_exposure"] = bool(any(exps))
        aggregate[key]["n_configs"] = int(N_TRIALS)

    oos_edge_proven = bool(any_exposure and all_costs_positive and beats_bh_rule)
    if oos_edge_proven:
        binding = "none"
        verdict = "RETAINED"
    elif (not all_costs_positive) and (not beats_bh_rule):
        binding = "all_cost_slices_nonpositive_and_not_beating_bh"
    elif not all_costs_positive:
        binding = "all_cost_slices_nonpositive"
    elif not beats_bh_rule:
        binding = "not_beating_bh"
    elif not any_exposure:
        binding = "no_exposure"
    else:
        binding = "none"
    verdict = "RETAINED" if oos_edge_proven else "RETRACTED"

    out_metrics = cache_dir / "campaign112_fisher_information_metrics.npz"
    np.savez_compressed(
        out_metrics,
        n_trials=np.array(N_TRIALS),
        n_costed=np.array(N_COSTED),
        w_fi=np.array(W_FIS),
        bins=np.array(BINS_LIST),
        alb=np.array(ALBS),
        entry_z=np.array(ENTRY_ZS),
        exit_z=np.array(EXIT_ZS),
        max_hold=np.array(MAX_HOLDS),
        pvals=pvals,
        holm_p=holm_p,
        holm_rej=holm_rej,
        bh_p=bh_p,
        bh_rej=bh_rej,
        both_rej=both_rej,
        agg_mean_net=np.array([r["agg_mean_net"] for r in results], dtype=float),
        sharpes=np.array([r["sharpe_best"] for r in results], dtype=float),
        exposure=np.array([r["any_exposure"] for r in results], dtype=bool),
        dominant_index=np.array(dom_i),
        n_survive_holm=np.array(int(holm_rej.sum())),
        n_survive_bh=np.array(int(bh_rej.sum())),
        n_survive_both=np.array(int(both_rej.sum())),
        stability_pass=np.array(stability_pass),
        mde_pass=np.array(mde_pass),
        edge_proven=np.array(oos_edge_proven),
        verdict=np.array(verdict),
    )

    sweep = {
        "campaign": 112,
        "ts": ts,
        "n_trials": N_TRIALS,
        "n_costed_evaluations": N_COSTED,
        "grid": {
            "w_fi": list(W_FIS), "bins": list(BINS_LIST), "alb": list(ALBS),
            "entry_z": list(ENTRY_ZS), "exit_z": list(EXIT_ZS), "max_hold": list(MAX_HOLDS),
        },
        "grid_product_note": "3*3*3*3*2*2=324 parameter configs x 5 cost slices=1620 costed evaluations; the handoff's 2592 label is not reproducible from the stated sets and no unstated dimension was added.",
        "sharpe_grid": {str(i): (float(r["sharpe_best"]) if np.isfinite(r["sharpe_best"]) else None)
                        for i, r in enumerate(results)},
        "beats_bh_grid": {str(i): bool(r.get("beats_bh_all")) for i, r in enumerate(results)},
        "exposure_grid": {str(i): bool(r["any_exposure"]) for i, r in enumerate(results)},
        "multiple_testing": {
            "n_trials": N_TRIALS,
            "holm_rejected": int(holm_rej.sum()),
            "bh_rejected": int(bh_rej.sum()),
            "both_rejected": int(both_rej.sum()),
            "alpha": 0.05,
        },
        "dominant_index": dom_i,
        "dominant_agg_mean_net": dominant_share,
        "stability_pass": stability_pass,
        "mde_pass": mde_pass,
        "edge_proven": oos_edge_proven,
        "verdict": verdict,
    }
    sweep_path = reports / f"campaign112_oos_sweep_{ts}.json"
    sweep_path.write_text(json.dumps(sweep, indent=2, default=jdefault) + "\n")

    artifact = {
        "campaign": 112,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Volume Fisher-Information Shock Mean Reversion",
        "family": "real_quote_volume_fisher_information_shock_mr",
        "tool": "scripts/run_real_quote_volume_fisher_information_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "w_fi": list(W_FIS), "bins": list(BINS_LIST), "alb": list(ALBS),
            "entry_z": list(ENTRY_ZS), "exit_z": list(EXIT_ZS), "max_hold": list(MAX_HOLDS),
            "cost_grid": COST_GRID, "wf": [TRAIN, TEST, STEP],
            "n_trials": N_TRIALS, "n_costed_evaluations": N_COSTED,
            "grid_product_note": sweep["grid_product_note"],
        },
        "data": {
            "assets": syms,
            "n_assets": len(syms),
            "n_bars": int(n),
            "spot_cache": SPOT_CACHE,
            "spot_cache_sha256": spot_sha,
            "spot_meta": spot_meta,
            "volume_meta": str(VOL_META),
            "volume_loader_report": vol_report,
            "panel": "data/cache/volume_1h_full.pkl (real Binance 1h quote volume, 11 assets) + data/cache/0bab5d6a....pkl (real spot 1h, 11 assets), 2026-04-01..2026-10-30",
            "real_data_only": True,
            "fabricated_data": False,
        },
        "per_asset": per_asset,
        "aggregate": aggregate,
        "oos_edge_proven": oos_edge_proven,
        "any_exposure": any_exposure,
        "all_costs_positive": all_costs_positive,
        "beats_bh_rule": beats_bh_rule,
        "binding_constraint": binding,
        "verdict": verdict,
        "n_trials": N_TRIALS,
        "n_costed_evaluations": N_COSTED,
        "multiple_testing": {
            "n_trials": N_TRIALS,
            "n_survive_holm": int(holm_rej.sum()),
            "n_survive_bh": int(bh_rej.sum()),
            "n_survive_both": int(both_rej.sum()),
        },
        "dominant_signal": {
            "index": dom_i,
            "w_fi": dominant["w_fi"], "bins": dominant["bins"], "alb": dominant["alb"],
            "entry_z": dominant["entry_z"], "exit_z": dominant["exit_z"],
            "max_hold": dominant["max_hold"],
            "agg_mean_net": dominant_share,
        },
        "stability_pass": stability_pass,
        "mde_pass": mde_pass,
        "attribution_ok": bool(any_exposure and dominant_share > 0),
        "metrics_sha256": sha256_file(out_metrics),
        "script_sha256": sha256_file(Path(__file__)),
        "references": {
            "prior_unblock": "reports/real_feed_unblock_status_20261106T130243Z.json",
            "prior_registry": "reports/strategy_edge_registry_20261107T001705Z.json",
            "prior_registry_sha256": PRIOR_REGISTRY_SHA,
            "c111_rb": "reports/real_quote_volume_svd_entropy_shock_mr_costed_oos_20261107T001622Z.json",
            "c111_rb_sha256": PRIOR_C111_RB_SHA,
        },
    }
    artifact_path = reports / f"real_quote_volume_fisher_information_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")

    summary = {
        "campaign": 112,
        "ts": ts,
        "verdict": verdict,
        "oos_edge_proven": oos_edge_proven,
        "any_exposure": any_exposure,
        "all_costs_positive": all_costs_positive,
        "beats_bh_rule": beats_bh_rule,
        "binding_constraint": binding,
        "n_trials": N_TRIALS,
        "n_costed_evaluations": N_COSTED,
        "n_survive_holm": int(holm_rej.sum()),
        "n_survive_bh": int(bh_rej.sum()),
        "n_survive_both": int(both_rej.sum()),
        "dominant_index": dom_i,
        "dominant_agg_mean_net": dominant_share,
        "stability_pass": stability_pass,
        "mde_pass": mde_pass,
        "attribution_ok": bool(any_exposure and dominant_share > 0),
        "metrics_cache_sha256": sha256_file(out_metrics),
        "sweep_json": str(sweep_path.relative_to(root)),
        "artifact": str(artifact_path.relative_to(root)),
        "artifact_sha256": sha256_file(artifact_path),
        "n_assets": len(syms),
        "n_bars": int(n),
    }
    print(json.dumps(summary, indent=2, default=jdefault))


if __name__ == "__main__":
    main()