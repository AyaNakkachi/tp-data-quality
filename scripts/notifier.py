"""Alerte Data Engineer : incident JSON + log + webhook optionnel."""
import json
import os
import urllib.request
from datetime import datetime, timezone

from common import ROOT, get_logger

log = get_logger("alert", "dq_alerts.log")


def send_alert(run_key: str, stage: str, summary: str, failed: list[str], dimensions: list[str] | None = None) -> str:
    incident = {
        "alert_id": f"DQ-INC-{run_key}",
        "severity": "CRITICAL",
        "triggered_at": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        "summary": summary,
        "failed_dimensions": dimensions or [],
        "failed_checks": failed,
        "action_taken": "Export Power BI / Reporting BLOQUE. Intervention Data Engineer requise.",
    }
    out_dir = ROOT / "reports" / "alerts"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"alert_{run_key}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(incident, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)  # ecriture atomique

    log.error("[%s] %s | stage=%s | checks en echec=%s", incident["alert_id"], summary, stage, failed)

    url = os.environ.get("DQ_ALERT_WEBHOOK_URL", "").strip()
    if url:
        try:
            body = json.dumps({"content": f"🚨 {incident['alert_id']} — {summary}", "text": summary}).encode()
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10)
            log.info("Webhook notifie.")
        except Exception as exc:  # noqa: BLE001
            log.warning("Webhook injoignable : %s", exc)
    return str(path)
