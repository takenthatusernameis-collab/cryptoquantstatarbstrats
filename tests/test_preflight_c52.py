"""Tests for C52 preflight (scripts/preflight_c52.py): schema/flag validation of
emitted real-data artifacts. No network, no fabricated market data."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import preflight_c52 as P  # noqa: E402


def test_preflight_ready_true_on_real_cache():
    """Integration test: preflight exits 0 with ready:true on the real C52 cache."""
    result = subprocess.run(
        [sys.executable, "-m", "scripts.preflight_c52"],
        cwd=ROOT, capture_output=True, text=True, timeout=120
    )
    assert result.returncode == 0, f"preflight failed: {result.stderr}"
    out = json.loads(result.stdout)
    assert out["ready"] is True
    assert out["campaign"] == 52
    assert out["real_data_only"] is True
    assert out["fabricated_data"] is False
    assert out["executed_fills"] is False


def test_preflight_artifact_flags():
    """Verify emitted artifacts carry required flags."""
    result = subprocess.run(
        [sys.executable, "-m", "scripts.preflight_c52", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120
    )
    assert result.returncode == 0
    out = json.loads(result.stdout)
    assert out["ready"] is True
    checks = out["checks"]
    assert checks["meta"]["real_data_only"] is True
    assert checks["meta"]["fabricated_data"] is False
    assert checks["meta"]["network_ingest"] is False
    assert checks["meta"]["resample"] is False
    assert checks["meta"]["executed_fills"] is False
    assert checks["meta"]["under_push_limit"] is True
    assert checks["meta"]["under_cache_budget"] is True
    tsallis_p = checks["meta"]["tsallis_params"]
    assert int(tsallis_p["window_W_q"]) == 256
    assert int(tsallis_p["fallback_W"]) == 128
    assert int(tsallis_p["k128_window_W"]) == 128
    assert int(tsallis_p["n_bins"]) == 10
    assert list(tsallis_p["q_values"]) == [0.5, 2.0, 4.0]
    assert "sum_i p_i^q" in tsallis_p["tsallis_definition"]
    assert int(tsallis_p["placebo_seed"]) == 20261452
    assert tsallis_p["placebo"] == "seeded_iid_permutation_of_standardized_returns"
    assert list(tsallis_p["signals_dev"]) == ["tsallis_q05_dev", "tsallis_q2_dev", "tsallis_q4_dev", "tsallis_asym_dev"]
    assert list(tsallis_p["signals_placebo"]) == ["tsallis_q05_placebo", "tsallis_q2_placebo", "tsallis_q4_placebo", "tsallis_asym_placebo"]
    assert checks["feature_integrity"]["ok"] is True
    assert checks["feature_integrity"]["raw_nan_total"] == 0
    assert checks["per_symbol"]["ok"] is True
    assert checks["provenance"]["ok"] is True


def test_cache_meta_tsallis_params_distinct():
    """Verify C52 cache meta has distinct tsallis params (not other campaign params)."""
    meta_path = ROOT / "data" / "cache" / "campaign52_tsallis_5m.meta.json"
    if not meta_path.exists():
        return
    meta = json.loads(meta_path.read_text())
    assert meta["campaign"] == 52
    assert meta["source_campaign"] == 312
    tsallis_p = meta["tsallis_params"]
    assert int(tsallis_p["window_W_q"]) == 256
    assert int(tsallis_p["fallback_W"]) == 128
    assert int(tsallis_p["k128_window_W"]) == 128
    assert int(tsallis_p["n_bins"]) == 10
    assert list(tsallis_p["q_values"]) == [0.5, 2.0, 4.0]
    assert "sum_i p_i^q" in tsallis_p["tsallis_definition"]
    assert int(tsallis_p["placebo_seed"]) == 20261452
    assert tsallis_p["placebo"] == "seeded_iid_permutation_of_standardized_returns"
    assert list(tsallis_p["signals_dev"]) == ["tsallis_q05_dev", "tsallis_q2_dev", "tsallis_q4_dev", "tsallis_asym_dev"]
    assert list(tsallis_p["signals_placebo"]) == ["tsallis_q05_placebo", "tsallis_q2_placebo", "tsallis_q4_placebo", "tsallis_asym_placebo"]
    assert tsallis_p["scalar"] == "tsallis_q05_tsallis_q2_tsallis_q4_tsallis_asym"
    for other in ("apen_params", "renyi_params", "fuzzyent_params", "sampen_params", "fisher_params", "hfd_params", "lzc_params",
                  "rqa_params", "corr_dim_params", "tda_params", "hsic_params", "te_params", "mi_params",
                  "jsd_params", "lyap_params", "edfgof_params", "cq_params",
                  "perm_ent_params", "ker_params", "zcrpath_params", "qspread_params", "ddrun_params",
                  "signentropy_params", "hvg_params", "wass_params", "signature_params", "path_signature_params",
                  "dispent_params"):
        assert other not in meta, f"meta must not contain {other} (prior campaign params)"


if __name__ == "__main__":
    test_preflight_ready_true_on_real_cache()
    test_preflight_artifact_flags()
    test_cache_meta_tsallis_params_distinct()
    print("All C52 Tsallis Entropy preflight tests passed")
