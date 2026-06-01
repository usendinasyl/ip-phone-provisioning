from fastapi import APIRouter
from typing import Optional
from database import get_connection
from schemas import LogOut

router = APIRouter()


@router.get("/", response_model=list[LogOut])
def get_logs(
    device_id:  Optional[int] = None,
    mac:        Optional[str] = None,
    action:     Optional[str] = None,
    status:     Optional[str] = None,
    limit:      int = 100,
):
    clauses, params = [], []
    if device_id: clauses.append("device_id = ?"); params.append(device_id)
    if mac:       clauses.append("mac_address = ?"); params.append(mac.upper())
    if action:    clauses.append("action = ?"); params.append(action)
    if status:    clauses.append("status = ?"); params.append(status)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(
            f"SELECT * FROM provision_logs {where} ORDER BY created_at DESC LIMIT ?",
            params
        ).fetchall()
    return [dict(r) for r in rows]


@router.get("/stats")
def get_stats():
    with get_connection() as conn:
        total_devices     = conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0]
        online_devices    = conn.execute("SELECT COUNT(*) FROM devices WHERE status='online'").fetchone()[0]
        total_configs     = conn.execute("SELECT COUNT(*) FROM configs WHERE is_active=1").fetchone()[0]
        today_provisions  = conn.execute(
            "SELECT COUNT(*) FROM provision_logs WHERE action='provision' AND date(created_at)=date('now')"
        ).fetchone()[0]
        errors_today      = conn.execute(
            "SELECT COUNT(*) FROM provision_logs WHERE status='error' AND date(created_at)=date('now')"
        ).fetchone()[0]

    return {
        "total_devices":    total_devices,
        "online_devices":   online_devices,
        "total_configs":    total_configs,
        "provisions_today": today_provisions,
        "errors_today":     errors_today,
    }
