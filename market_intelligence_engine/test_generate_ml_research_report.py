"""
Unit tests for generate_ml_research_report.py. These never recompute or
alter the underlying numbers — they check the script's pure logic (CSV
readers, HTML builder) with small in-test fixtures, and separately confirm
the real output/*.csv files still have the shape the script expects, so a
future change to the upstream model scripts fails loudly here rather than
silently breaking the report.

Run: python -m pytest test_generate_ml_research_report.py -v
"""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

import generate_ml_research_report as gen


# ── CSV readers ───────────────────────────────────────────────────────

class TestReadKvCsv:
    def test_reads_metric_value_pairs(self, tmp_path):
        p = tmp_path / "kv.csv"
        p.write_text("metric,value\nn_gap_days,1081.0\nmean_auc,0.7492\n")
        result = gen.read_kv_csv(p)
        assert result == {"n_gap_days": "1081.0", "mean_auc": "0.7492"}

    def test_values_are_strings_not_floats(self, tmp_path):
        # DictReader always returns strings — build_html is responsible for
        # the float()/int() casts, not the reader.
        p = tmp_path / "kv.csv"
        p.write_text("metric,value\nx,1.5\n")
        result = gen.read_kv_csv(p)
        assert isinstance(result["x"], str)

    def test_empty_csv_body_returns_empty_dict(self, tmp_path):
        p = tmp_path / "kv.csv"
        p.write_text("metric,value\n")
        assert gen.read_kv_csv(p) == {}


class TestReadRowsCsv:
    def test_reads_list_of_row_dicts(self, tmp_path):
        p = tmp_path / "rows.csv"
        p.write_text("label,n_trades,net_pts\nA,10,-100.5\nB,20,-50.0\n")
        rows = gen.read_rows_csv(p)
        assert len(rows) == 2
        assert rows[0]["label"] == "A"
        assert rows[0]["n_trades"] == "10"

    def test_empty_body_returns_empty_list(self, tmp_path):
        p = tmp_path / "rows.csv"
        p.write_text("label,n_trades\n")
        assert gen.read_rows_csv(p) == []


# ── build_html — pure function, no file I/O ──────────────────────────

GAPFILL = {"n_gap_days": "1081.0", "base_rate_fill": "0.6179", "mean_auc": "0.7492", "mean_brier": "0.2007"}
SWEEP = {"n_events": "577.0", "reversal_rate": "0.1196", "mean_auc": "0.6845", "mean_brier": "0.2082"}
SPREAD = {"n_days": "153.0", "reversion_rate": "0.719", "mean_auc": "0.6036", "mean_brier": "0.2396"}
FADE_ROW = {
    "label": "Fade every gap (no model filter)", "n_trades": "647", "n_days": "647",
    "gross_pts": "-11535.8", "net_pts": "-13153.3", "net_pts_per_trade": "-20.33",
    "win_rate_pct": "59.8", "max_dd_pts": "-13558.1", "t_stat_daily_net": "-5.05",
    "sl_rate_pct": "7.4", "fill_rate_pct": "61.8",
}
FADE_CONFIRMED_ROW = {
    "label": "Confirmed entry (wait for bar 1), model prob >= 0.65", "n_trades": "120", "n_days": "120",
    "gross_pts": "-1709.9", "net_pts": "-2009.9", "net_pts_per_trade": "-16.75",
    "win_rate_pct": "59.2", "max_dd_pts": "-1963.9", "t_stat_daily_net": "-1.84",
    "sl_rate_pct": "7.5", "fill_rate_pct": "51.7",
}


class TestBuildHtml:
    def test_returns_well_formed_html_document(self):
        html = gen.build_html(GAPFILL, SWEEP, SPREAD, [FADE_ROW], [FADE_CONFIRMED_ROW])
        assert html.startswith("<!DOCTYPE html>")
        assert html.rstrip().endswith("</html>")
        assert "<title>" in html

    def test_gapfill_numbers_appear_unaltered(self):
        html = gen.build_html(GAPFILL, SWEEP, SPREAD, [FADE_ROW], [FADE_CONFIRMED_ROW])
        assert "1081" in html          # n_gap_days, as int
        assert "61.8%" in html          # base_rate_fill * 100, 1dp
        assert "0.749" in html          # mean_auc, 3dp

    def test_sweep_and_spread_numbers_appear_unaltered(self):
        html = gen.build_html(GAPFILL, SWEEP, SPREAD, [FADE_ROW], [FADE_CONFIRMED_ROW])
        assert "577" in html
        assert "12.0%" in html          # reversal_rate 0.1196 -> 12.0%
        assert "153" in html
        assert "71.9%" in html

    def test_fade_rows_are_both_rendered_as_table_rows(self):
        html = gen.build_html(GAPFILL, SWEEP, SPREAD, [FADE_ROW], [FADE_CONFIRMED_ROW])
        assert "Fade every gap (no model filter)" in html
        assert "Confirmed entry (wait for bar 1), model prob &gt;= 0.65" in html or \
               "Confirmed entry (wait for bar 1), model prob >= 0.65" in html
        assert html.count("<tr>") >= 2  # header row + 2 data rows

    def test_negative_pts_formatted_with_thousands_separator(self):
        html = gen.build_html(GAPFILL, SWEEP, SPREAD, [FADE_ROW], [FADE_CONFIRMED_ROW])
        assert "-13,153" in html  # net_pts for the no-filter row

    def test_no_fade_rows_still_produces_valid_html(self):
        # Defensive: an empty trade-test list shouldn't crash the builder.
        html = gen.build_html(GAPFILL, SWEEP, SPREAD, [], [])
        assert html.startswith("<!DOCTYPE html>")
        assert "<table>" in html

    def test_rejected_verdict_label_present(self):
        # The honesty requirement for this report: the trade-construction
        # rejection must be visible, not just the validated probability models.
        html = gen.build_html(GAPFILL, SWEEP, SPREAD, [FADE_ROW], [FADE_CONFIRMED_ROW])
        assert "REJECTED" in html
        assert "net losing after costs" in html


# ── Regression: the real output/*.csv files still match what build_html expects ──

OUT = gen.OUT
REQUIRED_KV_KEYS = {
    "gapfill_model_results.csv": {"n_gap_days", "base_rate_fill", "mean_auc", "mean_brier"},
    "sweep_reversal_model_results.csv": {"n_events", "reversal_rate", "mean_auc", "mean_brier"},
    "spread_reversion_model_results.csv": {"n_days", "reversion_rate", "mean_auc", "mean_brier"},
}
REQUIRED_ROW_KEYS = {
    "label", "n_trades", "net_pts", "net_pts_per_trade",
    "win_rate_pct", "max_dd_pts", "t_stat_daily_net",
}


@pytest.mark.skipif(not OUT.exists(), reason="output/ not present on this machine")
class TestRealOutputFilesMatchExpectedSchema:
    @pytest.mark.parametrize("filename,required_keys", REQUIRED_KV_KEYS.items())
    def test_kv_csv_has_required_keys(self, filename, required_keys):
        path = OUT / filename
        if not path.exists():
            pytest.skip(f"{filename} not generated on this machine yet")
        data = gen.read_kv_csv(path)
        missing = required_keys - data.keys()
        assert not missing, f"{filename} is missing keys: {missing}"

    @pytest.mark.parametrize("filename", [
        "gapfill_fade_strategy_summary.csv",
        "gapfill_fade_confirmed_entry_summary.csv",
    ])
    def test_rows_csv_has_required_columns(self, filename):
        path = OUT / filename
        if not path.exists():
            pytest.skip(f"{filename} not generated on this machine yet")
        rows = gen.read_rows_csv(path)
        assert rows, f"{filename} has no data rows"
        missing = REQUIRED_ROW_KEYS - rows[0].keys()
        assert not missing, f"{filename} is missing columns: {missing}"

    def test_main_runs_end_to_end_against_real_data_and_writes_file(self, monkeypatch, tmp_path):
        # Full integration check: run the real main() against the real
        # output/ CSVs, but redirect DEST so this never overwrites the live
        # TradePlatform report file during a test run.
        fake_dest = tmp_path / "ML_Probability_Models"
        fake_dest.mkdir()
        monkeypatch.setattr(gen, "DEST", fake_dest)
        gen.main()
        out_file = fake_dest / "ML_Probability_Models_Report.html"
        assert out_file.exists()
        content = out_file.read_text(encoding="utf-8")
        assert "<!DOCTYPE html>" in content
        assert "REJECTED" in content

        # verdict.txt must be written alongside the report, not left for a
        # manual edit to research.py's VERDICTS dict.
        verdict_file = fake_dest / "verdict.txt"
        assert verdict_file.exists()
        verdict_text = verdict_file.read_text(encoding="utf-8")
        assert "validated" in verdict_text
        assert "rejected" in verdict_text
