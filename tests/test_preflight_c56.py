"""Tests for C56 preflight (scripts/preflight_c56.py): schema/flag validation of
emitted real-data artifacts. No network, no fabricated market data."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import preflight_c56 as P  # noqa: E402


def test_preflight_ready_true_on_real_cache():
    """Integration test: preflight exits 0 with ready:true on the real C56 cache."""
    result = subprocess.run(
        [sys.executable, "-m", "scripts.preflight_c56"],
        cwd=ROOT, capture_output=True, text=True, timeout=180
    )
    assert result.returncode == 0, f"preflight failed: {result.stderr}"
    out = json.loads(result.stdout)
    assert out["ready"] is True
    assert out["campaign"] == 56
    assert out["real_data_only"] is True
    assert out["fabricated_data"] is False
    assert out["executed_fills"] is False


def test_preflight_artifact_flags():
    """Verify emitted artifacts carry required flags."""
    result = subprocess.run(
        [sys.executable, "-m", "scripts.preflight_c56", "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=180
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
    wpe_p = checks["meta"]["wpe_params"]
    assert int(wpe_p["window_W_q"]) == 256
    assert int(wpe_p["fallback_W"]) == 128
    assert list(wpe_p["depths"]) == [2, 3, 4]
    assert int(wpe_p["centroid_depth"]) == 3
    assert wpe_p["wavelet"] == "haar"
    assert "Shannon entropy" in wpe_p["shannon_entropy"]
    assert int(wpe_p["placebo_seed"]) == 20261456
    assert wpe_p["placebo"] == "seeded_iid_permutation_of_standardized_returns"
    assert list(wpe_p["signals_dev"]) == ["wpe_d2_dev", "wpe_d3_dev", "wpe_d4_dev", "wpe_d3_centroid_dev"]
    assert list(wpe_p["signals_placebo"]) == ["wpe_d2_placebo", "wpe_d3_placebo", "wpe_d4_placebo", "wpe_d3_centroid_placebo"]
    assert checks["feature_integrity"]["ok"] is True
    assert checks["feature_integrity"]["raw_nan_total"] == 0
    assert checks["per_symbol"]["ok"] is True
    assert checks["provenance"]["ok"] is True


def test_cache_meta_wpe_params_distinct():
    """Verify C56 cache meta has distinct wpe_params (not other campaign params)."""
    meta_path = ROOT / "data" / "cache" / "campaign56_wpe_5m.meta.json"
    if not meta_path.exists():
        return
    meta = json.loads(meta_path.read_text())
    assert meta["campaign"] == 56
    assert meta["source_campaign"] == 312
    wpe_p = meta["wpe_params"]
    assert int(wpe_p["window_W_q"]) == 256
    assert int(wpe_p["fallback_W"]) == 128
    assert list(wpe_p["depths"]) == [2, 3, 4]
    assert int(wpe_p["centroid_depth"]) == 3
    assert wpe_p["wavelet"] == "haar"
    assert "Shannon entropy" in wpe_p["shannon_entropy"]
    assert int(wpe_p["placebo_seed"]) == 20261456
    assert wpe_p["placebo"] == "seeded_iid_permutation_of_standardized_returns"
    assert list(wpe_p["signals_dev"]) == ["wpe_d2_dev", "wpe_d3_dev", "wpe_d4_dev", "wpe_d3_centroid_dev"]
    assert list(wpe_p["signals_placebo"]) == ["wpe_d2_placebo", "wpe_d3_placebo", "wpe_d4_placebo", "wpe_d3_centroid_placebo"]
    assert wpe_p["measures"] == ["wpe_d2", "wpe_d3", "wpe_d4", "wpe_d3_centroid"]
    for other in ("apen_params", "renyi_params", "fuzzyent_params", "sampen_params",
                  "fisher_params", "hfd_params", "lzc_params", "rqa_params",
                  "corr_dim_params", "tda_params", "hsic_params", "te_params",
                  "mi_params", "jsd_params", "lyap_params", "edfgof_params",
                  "cq_params", "perm_ent_params", "perment_params", "ker_params",
                  "zcrpath_params", "qspread_params", "ddrun_params",
                  "signentropy_params", "hvg_params", "wass_params",
                  "signature_params", "path_signature_params", "dispent_params",
                  "tsallis_params", "kentropy_params", "spectral_ent_params"):
        assert other not in meta, f"meta must not contain {other} (prior campaign params)"


if __name__ == "__main__":
    test_preflight_ready_true_on_real_cache()
    test_preflight_artifact_flags()
    test_cache_meta_wpe_params_distinct()
    print("All C56 Haar Wavelet-Packet Entropy preflight tests passed")