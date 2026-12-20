"""DAG Airflow : un task par brique, execute toutes les 6 heures.
Installation : pip install apache-airflow ; copier ce fichier dans $AIRFLOW_HOME/dags/ ;
definir la variable d'environnement TP_DIR (chemin du projet)."""
import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.utils.trigger_rule import TriggerRule

TP = os.environ.get("TP_DIR", "/opt/tp_data_quality")
PY = f"{TP}/.venv/bin/python"
DBT = f"{TP}/.venv/bin/dbt --project-dir {TP}/dbt_retail --profiles-dir {TP}/dbt_retail"

with DAG(
    dag_id="retail_data_quality_pipeline",
    start_date=datetime(2025, 1, 1),
    schedule="0 */6 * * *",
    catchup=False,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=5)},
    tags=["data-quality"],
) as dag:
    load_bronze = BashOperator(task_id="bronze_load", bash_command=f"cd {TP} && {PY} scripts/02_load_bronze.py")
    ge = BashOperator(task_id="great_expectations", bash_command=f"cd {TP} && {PY} scripts/03_ge_validate.py --run-key airflow_{{{{ ts_nodash }}}}")
    dbt_run = BashOperator(task_id="dbt_run", bash_command=f"cd {TP} && {DBT} run")
    dbt_test = BashOperator(task_id="dbt_test", bash_command=f"cd {TP} && {DBT} test")
    # code retour 2 = FAIL => la tache echoue => Airflow declenche ses alertes / retries
    soda = BashOperator(task_id="soda_monitoring_routage", bash_command=f"cd {TP} && {PY} scripts/05_soda_route.py --run-key airflow_{{{{ ts_nodash }}}}")

    load_bronze >> ge >> dbt_run >> dbt_test >> soda
