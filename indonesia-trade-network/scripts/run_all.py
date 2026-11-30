"""Run the full pipeline in order. Network steps are cached, so re-runs are fast and polite.

  python scripts/run_all.py            # everything
  python scripts/run_all.py --offline  # skip network steps; rebuild from data/raw only
"""
import subprocess
import sys
from pathlib import Path

S = Path(__file__).resolve().parent
NETWORK = [
    ["download_documents.py"],
    ["scrape_web.py", "surabaya"],
    ["scrape_web.py", "narrative"],
]
OFFLINE = [
    ["normalize_regions.py"],
    ["extract_tables.py"],
    ["geocode_ports.py"],          # uses cache; only queries names not yet cached
    ["extract_trade_flows.py"],
    ["deduplicate.py"],
    ["export_dataset.py"],
    ["extract_paw_province.py"],   # province layer from the VLM transcription of BPS PAW 2024 (S21)
    ["build_multilevel.py"],            # two-level graph: kab/kota + province + part_of
    ["visualize_province_network.py"],  # reports/province_network.html (both levels)
    ["analyze_sna_stage2.py"],          # Stage 2 SNA metrics, adjacency matrices & community detection
    ["visualize_sna_stage2.py"],        # Stage 2 NetworkX figures (Lecture 12 layouts & encoding)
    ["validate.py"],
    ["build_datasheet.py"],
]


def run(step):
    print("\n=== ", " ".join(step), flush=True)
    r = subprocess.run([sys.executable, "-X", "utf8", str(S / step[0]), *step[1:]])
    if r.returncode != 0:
        sys.exit(f"step failed: {step}")


if __name__ == "__main__":
    steps = OFFLINE if "--offline" in sys.argv else NETWORK + OFFLINE
    for st in steps:
        run(st)
