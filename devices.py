from fastapi import APIRouter, HTTPException
from typing import Optional, List
from database import get_connection
from schemas import DeviceCreate, DeviceUpdate, DeviceOut
from services.reboot import reboot_device_http

router = APIRouter()


@router.get("/", response_model=list[DeviceOut])
def list_devices(
    org_id:   Optional[int] = None,
    group_id: Optional[int] = None,
    model:    Optional[str] = None,
    vendor:   Optional[str] = None,
    status:   Optional[str] = None,
):
    clauses, params = [], []
    if org_id:   clauses.append("org_id = ?");   params.append(org_id)
    if group_id: clauses.append("group_id = ?"); params.append(group_id)
    if model:    clauses.append("model = ?");    params.append(model)
    if vendor:   clauses.append("vendor = ?");   params.append(vendor)
    if status:   clauses.append("status = ?");   params.append(status)

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with get_connection() as conn:
        rows = conn.execute(f"SELECT * FROM devices {where} ORDER BY id", params).fetchall()
    return [dict(r) for r in rows]


@router.get("/{device_id}", response_model=DeviceOut)
def get_device(device_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Устройство не найдено")
    return dict(row)


@router.post("/", response_model=DeviceOut, status_code=201)
def create_device(body: DeviceCreate):
    with get_connection() as conn:
        try:
            cur = conn.execute(
                """INSERT INTO devices (mac_address, model, vendor, ip_address, org_id, group_id)
                   VALUES (?, ?, ?, ?, ?, ?) RETURNING *""",
                (body.mac_address, body.model, body.vendor,
                 body.ip_address, body.org_id, body.group_id)
            )
            return dict(cur.fetchone())
        except Exception as e:
            raise HTTPException(400, str(e))


@router.patch("/{device_id}", response_model=DeviceOut)
def update_device(device_id: int, body: DeviceUpdate):
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "Нет данных для обновления")
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    with get_connection() as conn:
        conn.execute(
            f"UPDATE devices SET {set_clause} WHERE id = ?",
            list(updates.values()) + [device_id]
        )
        row = conn.execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Устройство не найдено")
    return dict(row)


@router.delete("/{device_id}", status_code=204)
def delete_device(device_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM devices WHERE id = ?", (device_id,))


@router.post("/{device_id}/reboot")
def reboot_device(device_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Устройство не найдено")
    device = dict(row)
    if not device.get("ip_address"):
        raise HTTPException(400, "IP-адрес устройства неизвестен")

    result = reboot_device_http(device["ip_address"], device["vendor"])
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO provision_logs (device_id, mac_address, action, status, message, ip_address)
               VALUES (?, ?, 'reboot', ?, ?, ?)""",
            (device_id, device["mac_address"],
             "success" if result["ok"] else "error",
             result.get("message"), device["ip_address"])
        )
    return result


@router.post("/reboot/bulk")
def reboot_bulk(device_ids: List[int]):
    """Массовая перезагрузка списка устройств"""
    results = []
    with get_connection() as conn:
        for did in device_ids:
            row = conn.execute("SELECT * FROM devices WHERE id = ?", (did,)).fetchone()
            if not row:
                results.append({"device_id": did, "status": "not_found"})
                continue
            device = dict(row)
            if not device.get("ip_address"):
                results.append({"device_id": did, "status": "no_ip"})
                continue
            res = reboot_device_http(device["ip_address"], device["vendor"])
            conn.execute(
                """INSERT INTO provision_logs (device_id, mac_address, action, status, message, ip_address)
                   VALUES (?, ?, 'reboot', ?, ?, ?)""",
                (did, device["mac_address"],
                 "success" if res["ok"] else "error",
                 res.get("message"), device["ip_address"])
            )
            results.append({"device_id": did, "mac": device["mac_address"], **res})
    return {"results": results}
