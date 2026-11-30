"""Tests for C444 preflight (scripts/preflight_c444.py): schema/flag validation of
emitted real-data artifacts. No network, no fabricated market data."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import preflight_c444 as P  # noqa: E402


def test_preflight_ready_true_on_real_cache():
    """Integration test: preflight exits 0 with ready:true on the real C444 cache."""
    result = subprocess.run(
        [sys.executable, "-m", "scripts.preflight_c444"],
        cwd=ROOT, capture_output=True, text=True, timeout=120
    )
    assert result.returncode == 0, f"preflight failed: {result.stderr}"
    out = json.loads(result.stdout)
    assert out["ready"] is True
    assert out["campaign"] == 444
    assert out["real_data_only"] is True
    assert out["fabricated_data"] is False
    assert out["executed_fills"] is False


def test_preflight_artifact_flags():
    """Verify emitted artifacts carry required flags."""
    result = subprocess.run(
        [sys.executable, "-m", "scripts.preflight_c444", "--json"],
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
    hfd_p = checks["meta"]["hfd_params"]
    assert int(hfd_p["window_W_q"]) == 256
    assert int(hfd_p["fallback_W"]) == 128
    assert list(hfd_p["k_max_values"]) == [4, 8, 12]
    assert int(hfd_p["asym_k_max"]) == 8
    assert int(hfd_p["placebo_seed"]) == 20261444
    assert hfd_p["placebo"] == "seeded_iid_permutation_of_standardized_returns"
    assert list(hfd_p["signals_dev"]) == ["hfd_k4_dev", "hfd_k8_dev", "hfd_k12_dev", "hfd_asym_dev"]
    assert list(hfd_p["signals_placebo"]) == ["hfd_k4_placebo", "hfd_k8_placebo", "hfd_k12_placebo", "hfd_asym_placebo"]
    assert checks["feature_integrity"]["ok"] is True
    assert checks["feature_integrity"]["raw_nan_total"] == 0
    assert checks["per_symbol"]["ok"] is True
    assert checks["provenance"]["ok"] is True


def test_cache_meta_hfd_params_distinct():
    """Verify C444 cache meta has distinct hfd params (not other campaign params)."""
    meta_path = ROOT / "data" / "cache" / "campaign444_hfd_5m.meta.json"
    if not meta_path.exists():
        return
    meta = json.loads(meta_path.read_text())
    assert meta["campaign"] == 444
    assert meta["source_campaign"] == 312
    hfd_p = meta["hfd_params"]
    assert int(hfd_p["window_W_q"]) == 256
    assert int(hfd_p["fallback_W"]) == 128
    assert list(hfd_p["k_max_values"]) == [4, 8, 12]
    assert int(hfd_p["asym_k_max"]) == 8
    assert int(hfd_p["placebo_seed"]) == 20261444
    assert hfd_p["placebo"] == "seeded_iid_permutation_of_standardized_returns"
    assert list(hfd_p["signals_dev"]) == ["hfd_k4_dev", "hfd_k8_dev", "hfd_k12_dev", "hfd_asym_dev"]
    assert list(hfd_p["signals_placebo"]) == ["hfd_k4_placebo", "hfd_k8_placebo", "hfd_k12_placebo", "hfd_asym_placebo"]
    assert hfd_p["scalar"] == "hfd_k4_k8_k12_asym"
    assert hfd_p["method"] == "higuchi_curve_length_box_counting"
    for other in ("rqa_params", "corr_dim_params", "hsic_params", "te_params", "mi_params", "jsd_params", "lyap_params", "edfgof_params", "cq_params",
                  "perm_ent_params", "ker_params", "zcrpath_params", "qspread_params", "ddrun_params",
                  "signentropy_params", "hvg_params", "wass_params", "signature_params", "path_signature_params",
                  "wlmf_params", "loctime_params", "ptlt_params", "iesd_params", "runlen_params", "autocf_params", "xcorr_params",
                  "cdom_params", "ktrend_params", "cbreak_params", "specfm_params", "magnet_params",
                  "ou_params", "qreg_params", "lvac_params", "hill_params", "rskek_params", "opte_params",
                  "qatm_params", "dsrv_params", "domfreq_params", "bpv_params", "rmad_params", "gmd_params",
                  "rskrkt_params", "tirv_params", "rlrv_params", "signrun_params", "acovk_params", "pslope_params",
                  "vovr_params", "curv_params", "semicov_params", "tailmem_params", "turningpt_params",
                  "extpos_params", "prrough_params", "halfrange_params", "bandx_params", "madr_params",
                  "minrv_params", "xcoex_params", "xskew3_params", "ou_halflife_params", "lmom_params",
                  "tscale_params", "rar_params", "asymcurv_params", "betaasym_params", "beta_params",
                  "market_beta_params", "coskew_params", "cokurt_params", "xsrank_params", "signcomotion_params",
                  "rcf_params", "taildep_params", "tailbeta_params", "signpower_params", "semcorr_params",
                  "coh_params", "tda_params"):
        assert other not in meta, f"meta must not contain {other} (prior campaign params)"


if __name__ == "__main__":
    test_preflight_ready_true_on_real_cache()
    test_preflight_artifact_flags()
    test_cache_meta_hfd_params_distinct()
    print("All C444 preflight tests passed")