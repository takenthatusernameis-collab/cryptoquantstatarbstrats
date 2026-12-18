"""Tests for C55 preflight (scripts/preflight_c55.py): schema/flag validation of
emitted real-data artifacts. No network, no fabricated market data."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import preflight_c55 as P  # noqa: E402


def test_preflight_ready_true_on_real_cache():
    """Integration test: preflight exits 0 with ready:true on the real C55 cache."""
    result = subprocess.run(
        [sys.executable, "-m", "scripts.preflight_c55"],
        cwd=ROOT, capture_output=True, text=True, timeout=120
    )
    assert result.returncode == 0, f"preflight failed: {result.stderr}"
    out = json.loads(result.stdout)
    assert out["ready"] is True
    assert out["campaign"] == 55
    assert out["real_data_only"] is True
    assert out["fabricated_data"] is False
    assert out["executed_fills"] is False


def test_preflight_artifact_flags():
    """Verify emitted artifacts carry required flags."""
    result = subprocess.run(
        [sys.executable, "-m", "scripts.preflight_c55", "--json"],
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
    spectral_p = checks["meta"]["spectral_ent_params"]
    assert int(spectral_p["window_W_q"]) == 256
    assert int(spectral_p["fallback_W"]) == 128
    assert list(spectral_p["windows"]) == [256, 128]
    assert list(spectral_p["spectral_moments"]) == [0, 1]
    assert "power spectral density" in spectral_p["spectral_definition"]
    assert int(spectral_p["placebo_seed"]) == 20261455
    assert spectral_p["placebo"] == "seeded_iid_permutation_of_standardized_returns"
    assert list(spectral_p["signals_dev"]) == ["spect_ent_w256_dev", "spect_ent_w128_dev", "spect_ent_w256_k1_dev", "spect_ent_w128_k1_dev"]
    assert list(spectral_p["signals_placebo"]) == ["spect_ent_w256_placebo", "spect_ent_w128_placebo", "spect_ent_w256_k1_placebo", "spect_ent_w128_k1_placebo"]
    assert checks["feature_integrity"]["ok"] is True
    assert checks["feature_integrity"]["raw_nan_total"] == 0
    assert checks["per_symbol"]["ok"] is True
    assert checks["provenance"]["ok"] is True


def test_cache_meta_spectral_params_distinct():
    """Verify C55 cache meta has distinct spectral_ent params (not other campaign params)."""
    meta_path = ROOT / "data" / "cache" / "campaign55_spectral_5m.meta.json"
    if not meta_path.exists():
        return
    meta = json.loads(meta_path.read_text())
    assert meta["campaign"] == 55
    assert meta["source_campaign"] == 312
    spectral_p = meta["spectral_ent_params"]
    assert int(spectral_p["window_W_q"]) == 256
    assert int(spectral_p["fallback_W"]) == 128
    assert list(spectral_p["windows"]) == [256, 128]
    assert list(spectral_p["spectral_moments"]) == [0, 1]
    assert "power spectral density" in spectral_p["spectral_definition"]
    assert int(spectral_p["placebo_seed"]) == 20261455
    assert spectral_p["placebo"] == "seeded_iid_permutation_of_standardized_returns"
    assert list(spectral_p["signals_dev"]) == ["spect_ent_w256_dev", "spect_ent_w128_dev", "spect_ent_w256_k1_dev", "spect_ent_w128_k1_dev"]
    assert list(spectral_p["signals_placebo"]) == ["spect_ent_w256_placebo", "spect_ent_w128_placebo", "spect_ent_w256_k1_placebo", "spect_ent_w128_k1_placebo"]
    assert spectral_p["scalar"] == "spect_ent_w256_spect_ent_w128_spect_ent_w256_k1_spect_ent_w128_k1"
    for other in ("apen_params", "renyi_params", "fuzzyent_params", "sampen_params", "fisher_params", "hfd_params", "lzc_params",
                  "rqa_params", "corr_dim_params", "tda_params", "hsic_params", "te_params", "mi_params",
                  "jsd_params", "lyap_params", "edfgof_params", "cq_params",
                  "perm_ent_params", "perment_params", "ker_params", "zcrpath_params", "qspread_params", "ddrun_params",
                  "signentropy_params", "hvg_params", "wass_params", "signature_params", "path_signature_params",
                  "dispent_params", "tsallis_params", "kentropy_params"):
        assert other not in meta, f"meta must not contain {other} (prior campaign params)"


if __name__ == "__main__":
    test_preflight_ready_true_on_real_cache()
    test_preflight_artifact_flags()
    test_cache_meta_spectral_params_distinct()
    print("All C55 Spectral Entropy preflight tests passed")