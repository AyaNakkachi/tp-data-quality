"""Charge un CSV tel quel dans bronze.ventes (aucune correction : couche Bronze = donnees brutes)."""
import argparse
import io

import pandas as pd

from common import ROOT, get_logger, pg_conn

log = get_logger()

COLS = ["vente_id", "date_vente", "client_id", "produit", "categorie", "pays",
        "quantite", "prix_unitaire", "montant", "statut_paiement"]

DDL = """
CREATE SCHEMA IF NOT EXISTS bronze;
DROP TABLE IF EXISTS bronze.ventes CASCADE;
CREATE TABLE bronze.ventes (
    vente_id INTEGER, date_vente DATE, client_id INTEGER, produit TEXT, categorie TEXT,
    pays TEXT, quantite INTEGER, prix_unitaire NUMERIC(12,2), montant NUMERIC(12,2),
    statut_paiement TEXT, ingested_at TIMESTAMPTZ DEFAULT now()
);
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(ROOT / "data/raw/ventes_clean.csv"))
    args = ap.parse_args()

    df = pd.read_csv(args.file)[COLS]
    for c in ("vente_id", "client_id", "quantite"):
        df[c] = df[c].astype("Int64")
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    buf.seek(0)

    with pg_conn() as conn, conn.cursor() as cur:
        cur.execute(DDL)
        cur.copy_expert(f"COPY bronze.ventes ({', '.join(COLS)}) FROM STDIN WITH CSV HEADER", buf)
        cur.execute("SELECT count(*) FROM bronze.ventes")
        n = cur.fetchone()[0]
    log.info("Bronze charge : %s lignes depuis %s", n, args.file)


if __name__ == "__main__":
    main()
