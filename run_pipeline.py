"""Orchestrateur local : Bronze -> GE -> dbt run -> dbt test -> Gold -> Soda -> PASS/FAIL.

Exemples :
  python run_pipeline.py --data clean                      # scenario PASS
  python run_pipeline.py --data corrupted                  # GE bloque le pipeline (FAIL en entree)
  python run_pipeline.py --data clean --simulate-fail      # corruption du Gold -> Soda FAIL -> alerte
  python run_pipeline.py --data corrupted --skip-ge        # contourne GE : dbt tests detectent les erreurs
"""
import argparse
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "scripts"))
from common import ROOT, get_logger, pg_conn  # noqa: E402
from notifier import send_alert  # noqa: E402

log = get_logger()
PY = sys.executable
DBT = shutil.which("dbt") or str(Path(PY).parent / "dbt")
DBT_ARGS = ["--project-dir", "dbt_retail", "--profiles-dir", "dbt_retail"]


def step(name: str, cmd: list[str], run_key: str, alert_on_fail: bool = True) -> int:
    log.info("=== ETAPE : %s ===", name)
    rc = subprocess.run(cmd, cwd=ROOT).returncode
    if rc != 0 and alert_on_fail:
        send_alert(run_key, name, f"Etape '{name}' en echec (code {rc}). Pipeline interrompu.", [name], [name])
    return rc


def simulate_corruption() -> None:
    """Corrompt volontairement la table Gold (apres dbt test) pour demontrer la branche FAIL de Soda."""
    with pg_conn() as conn, conn.cursor() as cur:
        cur.execute("UPDATE gold.gold_ventes SET montant = -50 WHERE vente_id IN (1, 2, 3)")
        cur.execute("UPDATE gold.gold_ventes SET client_id = NULL WHERE vente_id IN (10, 11)")
        cur.execute("INSERT INTO gold.gold_ventes SELECT * FROM gold.gold_ventes WHERE vente_id = 20")
    log.warning("SIMULATION : 3 montants negatifs, 2 client_id NULL et 1 doublon injectes dans gold.gold_ventes")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", choices=["clean", "corrupted"], default="clean")
    ap.add_argument("--simulate-fail", action="store_true")
    ap.add_argument("--skip-ge", action="store_true")
    ap.add_argument("--run-key", default=datetime.now().strftime("run_%Y%m%d_%H%M%S"))
    a = ap.parse_args()
    rk = a.run_key
    log.info("##### Pipeline %s (data=%s) #####", rk, a.data)

    csv = ROOT / "data" / "raw" / f"ventes_{a.data if a.data == 'clean' else 'corrompu'}.csv"
    if not csv.exists():
        if step("generation_donnees", [PY, "scripts/01_generate_data.py"], rk) != 0:
            return 1
    if step("bronze_load", [PY, "scripts/02_load_bronze.py", "--file", str(csv)], rk) != 0:
        return 1
    if not a.skip_ge and step("great_expectations", [PY, "scripts/03_ge_validate.py", "--run-key", rk], rk) != 0:
        log.error("Quality gate Great Expectations : pipeline BLOQUE avant dbt.")
        return 1
    if step("dbt_run", [DBT, "run", *DBT_ARGS], rk) != 0:
        return 1
    if step("dbt_test", [DBT, "test", *DBT_ARGS], rk) != 0:
        log.error("dbt tests en echec : promotion vers Gold bloquee.")
        return 1
    if a.simulate_fail:
        simulate_corruption()
    return step("soda_monitoring_routage", [PY, "scripts/05_soda_route.py", "--run-key", rk], rk, alert_on_fail=False)


if __name__ == "__main__":
    sys.exit(main())
