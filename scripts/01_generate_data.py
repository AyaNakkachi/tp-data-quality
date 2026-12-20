"""Genere un jeu de donnees de ventes (retail) : propre + version corrompue (pour la demo FAIL).
Vous pouvez remplacer ces CSV par un dataset Kaggle de votre choix (adapter ensuite les colonnes)."""
import numpy as np
import pandas as pd

from common import ROOT

rng = np.random.default_rng(42)
N = 5000

CATALOGUE = {
    "Informatique": [("Laptop", 6500), ("Souris", 150), ("Clavier", 300), ("Ecran", 1800)],
    "Mobilier": [("Bureau", 1400), ("Chaise", 700), ("Etagere", 450)],
    "Vetements": [("Veste", 600), ("Jean", 350), ("Chemise", 250)],
    "Alimentation": [("Cafe", 80), ("The", 40), ("Huile d'olive", 90)],
    "Sport": [("Ballon", 120), ("Raquette", 500), ("Tapis yoga", 200)],
}
PAYS = ["Maroc", "France", "Espagne", "Allemagne"]
STATUTS = ["PAYE", "EN_ATTENTE", "REMBOURSE"]

rows = []
for i in range(1, N + 1):
    cat = rng.choice(list(CATALOGUE))
    produit, prix_base = CATALOGUE[cat][rng.integers(len(CATALOGUE[cat]))]
    prix = round(float(prix_base) * rng.uniform(0.9, 1.1), 2)
    qte = int(rng.integers(1, 6))
    rows.append({
        "vente_id": i,
        "date_vente": (pd.Timestamp("2024-01-01") + pd.Timedelta(days=int(rng.integers(0, 546)))).date(),
        "client_id": int(rng.integers(1000, 1800)),
        "produit": produit,
        "categorie": cat,
        "pays": rng.choice(PAYS, p=[0.5, 0.25, 0.15, 0.10]),
        "quantite": qte,
        "prix_unitaire": prix,
        "montant": round(prix * qte, 2),
        "statut_paiement": rng.choice(STATUTS, p=[0.8, 0.12, 0.08]),
    })

clean = pd.DataFrame(rows)
clean["client_id"] = clean["client_id"].astype("Int64")

# ---- version corrompue ----
bad = clean.copy()
idx = rng.permutation(len(bad))
bad.loc[idx[:60], "client_id"] = pd.NA                       # valeurs manquantes
bad.loc[idx[60:90], "montant"] = -abs(bad.loc[idx[60:90], "montant"])  # montants negatifs
bad.loc[idx[90:115], "quantite"] = 0                          # quantite invalide
bad.loc[idx[115:135], "categorie"] = "Inconnu"                # valeur hors domaine
bad.loc[idx[135:150], "statut_paiement"] = "???"              # statut invalide
bad = pd.concat([bad, bad.sample(40, random_state=1)], ignore_index=True)  # 40 doublons

out = ROOT / "data" / "raw"
out.mkdir(parents=True, exist_ok=True)
clean.to_csv(out / "ventes_clean.csv", index=False)
bad.to_csv(out / "ventes_corrompu.csv", index=False)
print(f"ventes_clean.csv ({len(clean)} lignes) et ventes_corrompu.csv ({len(bad)} lignes) generes dans {out}")
