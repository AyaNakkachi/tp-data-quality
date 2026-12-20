"""Soda Core (6 dimensions) + routage decisionnel :
   PASS -> exports Power BI / Reporting     |     FAIL -> alerte Data Engineer (exit code 2)"""
import argparse
import json
import re
import sys
from collections import OrderedDict
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from soda.scan import Scan
from sqlalchemy import create_engine, text

from common import ROOT, get_logger, sqlalchemy_url
from notifier import send_alert

log = get_logger()
DIMENSIONS = ["Volume", "Fraîcheur", "Complétude", "Unicité", "Validité", "Schéma"]


def run_soda(run_key: str) -> list[dict]:
    scan = Scan()
    scan.set_scan_definition_name(f"gold_{run_key}")
    scan.set_data_source_name("retail_pg")
    scan.add_configuration_yaml_file(str(ROOT / "soda" / "configuration.yml"))
    scan.add_sodacl_yaml_file(str(ROOT / "soda" / "checks.yml"))
    scan.execute()
    checks = []
    for c in scan.get_scan_results().get("checks", []):
        name = c.get("name") or c.get("definition", "")
        m = re.match(r"\[(.+?)\]", name)
        checks.append({"dimension": m.group(1) if m else "Autre", "name": name,
                       "outcome": c.get("outcome", "unknown")})
    return checks


def summarize(checks: list[dict]) -> "OrderedDict[str, dict]":
    dims = OrderedDict((d, {"total": 0, "passed": 0}) for d in DIMENSIONS)
    for c in checks:
        d = dims.setdefault(c["dimension"], {"total": 0, "passed": 0})
        d["total"] += 1
        d["passed"] += c["outcome"] == "pass"
    return dims


def save_history(run_key, status, checks, dims) -> None:
    eng = create_engine(sqlalchemy_url())
    total, passed = len(checks), sum(c["outcome"] == "pass" for c in checks)
    with eng.begin() as cx:
        cx.execute(text("""CREATE TABLE IF NOT EXISTS gold.dq_monitoring_runs (
            run_key TEXT, scanned_at TIMESTAMPTZ, status TEXT, total_checks INT,
            passed_checks INT, failed_checks INT, pass_rate_pct NUMERIC(5,2), dimensions_json JSONB)"""))
        cx.execute(text("""INSERT INTO gold.dq_monitoring_runs VALUES
            (:k, now(), :s, :t, :p, :f, :r, CAST(:d AS JSONB))"""),
                   {"k": run_key, "s": status, "t": total, "p": passed, "f": total - passed,
                    "r": round(100 * passed / total, 2) if total else 0, "d": json.dumps(dims, ensure_ascii=False)})


def export_reporting(run_key, dims, status) -> None:
    out = ROOT / "exports" / "powerbi"
    out.mkdir(parents=True, exist_ok=True)
    eng = create_engine(sqlalchemy_url())
    pd.read_sql("SELECT * FROM gold.gold_ventes ORDER BY vente_id", eng).to_csv(out / "gold_ventes.csv", index=False)
    kpi = pd.read_sql("SELECT * FROM gold.gold_kpi_categorie_mois", eng)
    kpi.to_csv(out / "gold_kpi_categorie_mois.csv", index=False)
    pd.read_sql("SELECT * FROM gold.dq_monitoring_runs ORDER BY scanned_at DESC", eng).to_csv(
        out / "dq_monitoring_history.csv", index=False)

    fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
    ca = kpi.groupby("categorie")["ca_total"].sum().astype(float).sort_values()
    ca.plot.barh(ax=ax[0], color="#1f4e8c"); ax[0].set_title("Chiffre d'affaires par categorie (ventes payees)")
    ax[0].set_xlabel("CA total")
    rates = [100 * d["passed"] / d["total"] if d["total"] else 0 for d in dims.values()]
    ax[1].barh(list(dims), rates, color="#2e9e5b"); ax[1].set_xlim(0, 100)
    ax[1].set_title(f"Soda - 6 dimensions qualite ({status})"); ax[1].set_xlabel("Conformite (%)")
    plt.tight_layout(); fig.savefig(out / "dashboard_kpi.png", dpi=130); plt.close(fig)
    log.info("PASS -> exports Power BI / Reporting generes dans %s", out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-key", default="manual")
    args = ap.parse_args()

    checks = run_soda(args.run_key)
    dims = summarize(checks)
    failed = [c for c in checks if c["outcome"] != "pass"]
    status = "PASS" if not failed else "FAIL"
    save_history(args.run_key, status, checks, dims)

    report = {"run_key": args.run_key, "scanned_at": datetime.now(timezone.utc).isoformat(), "status": status,
              "total_checks": len(checks), "passed": len(checks) - len(failed), "dimensions": dims, "checks": checks}
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / f"soda_{args.run_key}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Soda Core : %s/%s controles OK -> %s", report["passed"], len(checks), status)
    for d, v in dims.items():
        log.info("   %-11s %s/%s", d, v["passed"], v["total"])

    if status == "PASS":
        export_reporting(args.run_key, dims, status)
        return 0
    send_alert(args.run_key, "soda.gold_monitoring",
               f"Anomalie detectee par Soda Core sur Gold : {len(failed)}/{len(checks)} controles en echec.",
               [c["name"] for c in failed], sorted({c["dimension"] for c in failed}))
    return 2


if __name__ == "__main__":
    sys.exit(main())
