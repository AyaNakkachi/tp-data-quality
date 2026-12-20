"""Utilitaires communs : config PostgreSQL, logger, chemins."""
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

import psycopg2

ROOT = Path(__file__).resolve().parents[1]


def load_env() -> None:
    """Charge .env (s'il existe) puis applique des valeurs par défaut."""
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    for k, v in {
        "PG_HOST": "localhost", "PG_PORT": "5432", "PG_DB": "dq_retail",
        "PG_USER": "dq", "PG_PASSWORD": "dq",
    }.items():
        os.environ.setdefault(k, v)


os.environ.setdefault("TQDM_DISABLE", "1")  # pas de barres de progression dans les logs
load_env()


def pg_conn():
    return psycopg2.connect(
        host=os.environ["PG_HOST"], port=os.environ["PG_PORT"],
        dbname=os.environ["PG_DB"], user=os.environ["PG_USER"],
        password=os.environ["PG_PASSWORD"],
    )


def sqlalchemy_url() -> str:
    e = os.environ
    return f"postgresql+psycopg2://{e['PG_USER']}:{e['PG_PASSWORD']}@{e['PG_HOST']}:{e['PG_PORT']}/{e['PG_DB']}"


def get_logger(name: str = "dq", logfile: str = "pipeline.log") -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    (ROOT / "logs").mkdir(exist_ok=True)
    fh = RotatingFileHandler(ROOT / "logs" / logfile, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger
