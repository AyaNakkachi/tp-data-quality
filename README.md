# TP Data Quality — Great Expectations · dbt · Soda · Airflow / GitHub Actions

Pipeline complet qui suit exactement le schéma du TP :

```
Données brutes (Bronze) → Great Expectations → dbt → dbt tests → Gold → Soda (6 dimensions)
                                                                         ├─ PASS → Power BI / Reporting
                                                                         └─ FAIL → Alerte Data Engineer
                     Airflow / GitHub Actions : planification automatique des contrôles
```

| Brique du schéma | Fichier |
|---|---|
| Données brutes (Bronze) | `scripts/01_generate_data.py`, `scripts/02_load_bronze.py` → table `bronze.ventes` |
| Great Expectations | `scripts/03_ge_validate.py` (21 attentes) |
| dbt (transformation) | `dbt_retail/models/` (staging → `silver`, gold → `gold`) |
| dbt tests | `dbt_retail/models/schema.yml` + `dbt_retail/tests/` (18 tests) |
| Données exploitables (Gold) | `gold.gold_ventes`, `gold.gold_kpi_categorie_mois` |
| Soda (6 dimensions) | `soda/configuration.yml`, `soda/checks.yml` (19 contrôles) |
| PASS → Power BI / Reporting | `scripts/05_soda_route.py` → `exports/powerbi/` |
| FAIL → Alerte Data Engineer | `scripts/notifier.py` → `reports/alerts/*.json`, `logs/dq_alerts.log`, webhook optionnel |
| Airflow | `dags/dq_pipeline_dag.py` |
| GitHub Actions | `.github/workflows/soda_dq_monitoring.yml` |

## 1. Installation

Prérequis : Python 3.10+ et PostgreSQL (local, ou `docker compose up -d`).

```bash
python -m venv .venv
source .venv/bin/activate            # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                 # adapter PG_HOST / PG_USER / PG_PASSWORD / PG_DB
```

Créer la base si besoin (ou via DBeaver) : `CREATE DATABASE dq_retail;`
Pour lancer dbt / Soda à la main, charger les variables : `set -a; source .env; set +a`

## 2. Lancer les scénarios (à faire dans cet ordre)

```bash
python scripts/01_generate_data.py                 # crée data/raw/ventes_clean.csv et ventes_corrompu.csv

# Scénario A — tout est conforme : PASS → exports Power BI
python run_pipeline.py --data clean --run-key demo_pass

# Scénario B — données entrantes corrompues : Great Expectations bloque le pipeline (alerte)
python run_pipeline.py --data corrupted --run-key demo_ge_fail

# Scénario C — Gold corrompu après dbt : Soda détecte l'anomalie → FAIL → alerte Data Engineer
python run_pipeline.py --data clean --simulate-fail --run-key demo_soda_fail

# Scénario D (bonus) — on contourne GE : ce sont les dbt tests qui détectent les erreurs
python run_pipeline.py --data corrupted --skip-ge --run-key demo_dbt_fail
```

Codes de sortie : `0` = PASS, `1` = blocage (GE / dbt), `2` = FAIL Soda.
Les exports Power BI ne sont régénérés que sur PASS (ceux d'un run précédent restent sur disque).

## 3. Résultats attendus (testés sur PostgreSQL 16, Python 3.12, GE 1.25, dbt-postgres 1.11, Soda Core 3.5)

| Scénario | Résultat |
|---|---|
| A | GE 21/21 · dbt run 3 modèles · dbt test 18/18 · Soda 19/19 → exports générés |
| B | GE 14/21, 7 attentes en échec (doublons, NULL, quantités, montants, catégories, statuts) → pipeline bloqué + incident JSON |
| C | Soda 15/19 → FAIL sur Complétude, Unicité, Validité → incident JSON, pas d'export |
| D | dbt test : 7 tests en échec (PASS=11, ERROR=7) → promotion vers Gold bloquée |

Vos chiffres exacts (horodatages, durées) seront les vôtres : ce sont **eux** qu'il faut mettre dans le rapport.

## 4. Captures à prendre pour le rapport

1. Schéma d'architecture (celui du TP) + arborescence du projet.
2. Tables `bronze.ventes`, `silver.stg_ventes`, `gold.gold_ventes` dans DBeaver.
3. Sortie console de GE (PASS puis FAIL) + `reports/ge_*.json`.
4. `dbt run`, `dbt test` (PASS puis le cas en échec) et si vous voulez `dbt docs generate && dbt docs serve` (lignage).
5. Sortie Soda (6 dimensions) en PASS puis en FAIL + `reports/soda_*.json`.
6. `exports/powerbi/` ouvert dans Power BI Desktop (importer les CSV, 1 ou 2 visuels) + `dashboard_kpi.png`.
7. `reports/alerts/alert_*.json` et `logs/dq_alerts.log`.
8. Planification : le DAG Airflow (capture de l'interface, graphe des tâches) **ou** l'exécution du workflow GitHub Actions.

## 5. Utiliser votre propre dataset (recommandé)

Remplacez `data/raw/ventes_clean.csv` par un dataset Kaggle, puis adaptez : la liste `COLS` et le `CREATE TABLE`
(`02_load_bronze.py`), les attentes (`03_ge_validate.py`), les modèles dbt et `schema.yml`, et `soda/checks.yml`.
La structure du pipeline, elle, ne change pas.

## 6. Planification

- **GitHub Actions** : poussez le projet sur GitHub ; le workflow démarre à la main (onglet Actions → *Run workflow*) ou toutes les 6 h.
  Optionnel : secret `DQ_ALERT_WEBHOOK_URL` (Discord / Slack / Teams) pour recevoir les alertes.
- **Airflow** : `pip install apache-airflow`, copier `dags/dq_pipeline_dag.py` dans le dossier `dags/` d'Airflow,
  définir `TP_DIR` (chemin du projet), activer le DAG `retail_data_quality_pipeline`.

> Non testés ici : le DAG Airflow, l'exécution réelle du workflow GitHub Actions et l'envoi du webhook.
> Le reste du pipeline a été exécuté de bout en bout.

## 7. Plan de rapport suggéré

1. Introduction : problématique de la qualité des données, schéma du TP
2. Architecture et choix techniques (dataset, PostgreSQL, médaillon Bronze/Silver/Gold)
3. Great Expectations : suite d'attentes, résultats PASS et FAIL
4. dbt : modèles, tests génériques et singuliers, anomalie détectée
5. Soda : 6 dimensions, résultats PASS et FAIL
6. Routage décisionnel : exports Power BI / alerte Data Engineer
7. Orchestration : Airflow ou GitHub Actions
8. Difficultés rencontrées, limites, perspectives
