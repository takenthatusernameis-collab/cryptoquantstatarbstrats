"""Tests for C54 preflight (scripts/preflight_c54.py): schema/flag validation of
emitted real-data artifacts. No network, no fabricated market data."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import preflight_c54 as P  # noqa: E402


def test_preflight_ready_true_on_real_cache():
    """Integration test: preflight exits 0 with ready:true on the real C54 cache."""
    result = subprocess.run(
        [sys.executable, "-m", "scripts.preflight_c54"],
        cwd=ROOT, capture_output=True, text=True, timeout=120
    )
    assert result.returncode == 0, f"preflight failed: {result.stderr}"
    out = json.loads(result.stdout)
    assert out["ready"] is True
    assert out["campaign"] == 54
    assert out["real_data_only"] is True
    assert out["fabricated_data"] is False
    assert out["executed_fills"] is False


def test_preflight_artifact_flags():
    """Verify emitted artifacts carry required flags."""
    result = subprocess.run(
        [sys.executable, "-m", "scripts.preflight_c54", "--json"],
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
    perment_p = checks["meta"]["perment_params"]
    assert int(perment_p["window_W_q"]) == 256
    assert int(perment_p["fallback_W"]) == 128
    assert list(perment_p["embedding_dims"]) == [3, 4, 5, 6]
    assert int(perment_p["delay_tau"]) == 1
    assert "ordinal patterns" in perment_p["perment_definition"]
    assert int(perment_p["placebo_seed"]) == 20261454
    assert perment_p["placebo"] == "seeded_iid_permutation_of_standardized_returns"
    assert list(perment_p["signals_dev"]) == ["perm_ent_m3_dev", "perm_ent_m4_dev", "perm_ent_m5_dev", "perm_ent_w_m4_dev"]
    assert list(perment_p["signals_placebo"]) == ["perm_ent_m3_placebo", "perm_ent_m4_placebo", "perm_ent_m5_placebo", "perm_ent_w_m4_placebo"]
    assert checks["feature_integrity"]["ok"] is True
    assert checks["feature_integrity"]["raw_nan_total"] == 0
    assert checks["per_symbol"]["ok"] is True
    assert checks["provenance"]["ok"] is True


def test_cache_meta_perment_params_distinct():
    """Verify C54 cache meta has distinct perment params (not other campaign params)."""
    meta_path = ROOT / "data" / "cache" / "campaign54_perment_5m.meta.json"
    if not meta_path.exists():
        return
    meta = json.loads(meta_path.read_text())
    assert meta["campaign"] == 54
    assert meta["source_campaign"] == 312
    perment_p = meta["perment_params"]
    assert int(perment_p["window_W_q"]) == 256
    assert int(perment_p["fallback_W"]) == 128
    assert list(perment_p["embedding_dims"]) == [3, 4, 5, 6]
    assert int(perment_p["delay_tau"]) == 1
    assert "ordinal patterns" in perment_p["perment_definition"]
    assert int(perment_p["placebo_seed"]) == 20261454
    assert perment_p["placebo"] == "seeded_iid_permutation_of_standardized_returns"
    assert list(perment_p["signals_dev"]) == ["perm_ent_m3_dev", "perm_ent_m4_dev", "perm_ent_m5_dev", "perm_ent_w_m4_dev"]
    assert list(perment_p["signals_placebo"]) == ["perm_ent_m3_placebo", "perm_ent_m4_placebo", "perm_ent_m5_placebo", "perm_ent_w_m4_placebo"]
    assert perment_p["scalar"] == "perm_ent_m3_perm_ent_m4_perm_ent_m5_perm_ent_w_m4"
    for other in ("apen_params", "renyi_params", "fuzzyent_params", "sampen_params", "fisher_params", "hfd_params", "lzc_params",
                  "rqa_params", "corr_dim_params", "tda_params", "hsic_params", "te_params", "mi_params",
                  "jsd_params", "lyap_params", "edfgof_params", "cq_params",
                  "perm_ent_params", "ker_params", "zcrpath_params", "qspread_params", "ddrun_params",
                  "signentropy_params", "hvg_params", "wass_params", "signature_params", "path_signature_params",
                  "dispent_params", "tsallis_params", "kentropy_params"):
        assert other not in meta, f"meta must not contain {other} (prior campaign params)"


if __name__ == "__main__":
    test_preflight_ready_true_on_real_cache()
    test_preflight_artifact_flags()
    test_cache_meta_perment_params_distinct()
    print("All C54 Permutation Entropy preflight tests passed")
