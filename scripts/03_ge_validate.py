"""Great Expectations (v1.x) : validation des donnees ENTRANTES (Bronze). Quitte avec le code 1 si echec."""
import argparse
import json
import sys
from datetime import datetime, timezone

import great_expectations as gx
import great_expectations.expectations as gxe
import pandas as pd
from sqlalchemy import create_engine

from common import ROOT, get_logger, sqlalchemy_url

log = get_logger()

COLS = ["vente_id", "date_vente", "client_id", "produit", "categorie", "pays",
        "quantite", "prix_unitaire", "montant", "statut_paiement"]
CATEGORIES = ["Informatique", "Mobilier", "Vetements", "Alimentation", "Sport"]
PAYS = ["Maroc", "France", "Espagne", "Allemagne"]
STATUTS = ["PAYE", "EN_ATTENTE", "REMBOURSE"]


def load_bronze() -> pd.DataFrame:
    df = pd.read_sql("SELECT " + ", ".join(COLS) + " FROM bronze.ventes", create_engine(sqlalchemy_url()))
    for c in ("prix_unitaire", "montant"):
        df[c] = df[c].astype(float)
    # colonnes calculees utilisees par certaines attentes
    df["annee_vente"] = pd.to_datetime(df["date_vente"]).dt.year
    df["ecart_montant"] = (df["montant"] - df["quantite"] * df["prix_unitaire"]).abs()
    return df


def build_expectations():
    exps = [
        ("Volume", gxe.ExpectTableRowCountToBeBetween(min_value=100)),
        ("Schema", gxe.ExpectTableColumnsToMatchOrderedList(column_list=COLS + ["annee_vente", "ecart_montant"])),
        ("Unicite", gxe.ExpectColumnValuesToBeUnique(column="vente_id")),
    ]
    exps += [("Completude", gxe.ExpectColumnValuesToNotBeNull(column=c)) for c in COLS]
    exps += [
        ("Validite", gxe.ExpectColumnValuesToBeBetween(column="quantite", min_value=1, max_value=1000)),
        ("Validite", gxe.ExpectColumnValuesToBeBetween(column="prix_unitaire", min_value=0.01)),
        ("Validite", gxe.ExpectColumnValuesToBeBetween(column="montant", min_value=0.01)),
        ("Validite", gxe.ExpectColumnValuesToBeBetween(column="annee_vente", min_value=2020, max_value=datetime.now().year)),
        ("Validite", gxe.ExpectColumnValuesToBeBetween(column="ecart_montant", min_value=0, max_value=0.01)),
        ("Domaine", gxe.ExpectColumnValuesToBeInSet(column="categorie", value_set=CATEGORIES)),
        ("Domaine", gxe.ExpectColumnValuesToBeInSet(column="pays", value_set=PAYS)),
        ("Domaine", gxe.ExpectColumnValuesToBeInSet(column="statut_paiement", value_set=STATUTS)),
    ]
    return exps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-key", default="manual")
    args = ap.parse_args()

    df = load_bronze()
    context = gx.get_context(mode="ephemeral")
    source = context.data_sources.add_pandas("bronze_src")
    asset = source.add_dataframe_asset("ventes")
    batch = asset.add_batch_definition_whole_dataframe("whole").get_batch(batch_parameters={"dataframe": df})

    results, failed = [], []
    for category, exp in build_expectations():
        res = batch.validate(exp)
        cfg = exp.configuration
        label = f"{type(exp).__name__}({cfg.kwargs.get('column', '')})"
        results.append({"categorie": category, "expectation": label, "success": bool(res.success),
                        "unexpected_count": res.result.get("unexpected_count")})
        if not res.success:
            failed.append(label)

    total, ok = len(results), sum(r["success"] for r in results)
    report = {
        "run_key": args.run_key, "tool": f"great_expectations {gx.__version__}",
        "executed_at": datetime.now(timezone.utc).isoformat(), "rows_validated": int(len(df)),
        "expectations_total": total, "expectations_passed": ok,
        "status": "PASS" if not failed else "FAIL", "results": results,
    }
    out = ROOT / "reports" / f"ge_{args.run_key}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    log.info("Great Expectations : %s/%s attentes reussies sur %s lignes -> %s", ok, total, len(df), report["status"])
    for r in results:
        if not r["success"]:
            log.error("  ECHEC : %s (valeurs inattendues : %s)", r["expectation"], r["unexpected_count"])
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
