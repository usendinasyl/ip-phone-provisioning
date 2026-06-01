from fastapi import APIRouter, HTTPException
from database import get_connection
from schemas import ConfigCreate, ConfigUpdate, ConfigOut, ApplyRequest, RollbackRequest
from services.apply import apply_config_to_devices

router = APIRouter()


@router.get("/", response_model=list[ConfigOut])
def list_configs(vendor: str | None = None, org_id: int | None = None):
    clauses, params = ["is_active = 1"], []
    if vendor: clauses.append("vendor = ?"); params.append(vendor)
    if org_id: clauses.append("org_id = ?"); params.append(org_id)
    where = "WHERE " + " AND ".join(clauses)
    with get_connection() as conn:
        rows = conn.execute(f"SELECT * FROM configs {where} ORDER BY id", params).fetchall()
    return [dict(r) for r in rows]


@router.get("/{config_id}", response_model=ConfigOut)
def get_config(config_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM configs WHERE id = ?", (config_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Конфигурация не найдена")
    return dict(row)


@router.post("/", response_model=ConfigOut, status_code=201)
def create_config(body: ConfigCreate):
    with get_connection() as conn:
        cur = conn.execute(
            """INSERT INTO configs (name, vendor, model, org_id, group_id, content)
               VALUES (?, ?, ?, ?, ?, ?) RETURNING *""",
            (body.name, body.vendor, body.model, body.org_id, body.group_id, body.content)
        )
        row = cur.fetchone()
        # Сохраняем в историю
        conn.execute(
            "INSERT INTO config_history (config_id, content, version) VALUES (?, ?, 1)",
            (row["id"], body.content)
        )
        return dict(row)


@router.patch("/{config_id}", response_model=ConfigOut)
def update_config(config_id: int, body: ConfigUpdate):
    with get_connection() as conn:
        old = conn.execute("SELECT * FROM configs WHERE id = ?", (config_id,)).fetchone()
        if not old:
            raise HTTPException(404, "Конфигурация не найдена")

        updates = {k: v for k, v in body.model_dump().items() if v is not None}
        if not updates:
            raise HTTPException(400, "Нет данных для обновления")

        new_version = old["version"] + 1
        updates["version"] = new_version

        set_clause = ", ".join(f"{k} = ?" for k in updates)
        conn.execute(
            f"UPDATE configs SET {set_clause} WHERE id = ?",
            list(updates.values()) + [config_id]
        )
        # Сохраняем старую версию в историю
        conn.execute(
            "INSERT INTO config_history (config_id, content, version) VALUES (?, ?, ?)",
            (config_id, old["content"], old["version"])
        )
        row = conn.execute("SELECT * FROM configs WHERE id = ?", (config_id,)).fetchone()
        return dict(row)


@router.delete("/{config_id}", status_code=204)
def delete_config(config_id: int):
    with get_connection() as conn:
        conn.execute("UPDATE configs SET is_active = 0 WHERE id = ?", (config_id,))


@router.get("/{config_id}/history")
def get_history(config_id: int):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM config_history WHERE config_id = ? ORDER BY version DESC",
            (config_id,)
        ).fetchall()
    return [dict(r) for r in rows]


@router.post("/{config_id}/rollback")
def rollback_config(config_id: int, body: RollbackRequest):
    """Откат конфигурации к указанной версии"""
    with get_connection() as conn:
        hist = conn.execute(
            "SELECT * FROM config_history WHERE config_id = ? AND version = ?",
            (config_id, body.version)
        ).fetchone()
        if not hist:
            raise HTTPException(404, f"Версия {body.version} не найдена")

        cur_cfg = conn.execute("SELECT * FROM configs WHERE id = ?", (config_id,)).fetchone()
        if not cur_cfg:
            raise HTTPException(404, "Конфигурация не найдена")

        new_version = cur_cfg["version"] + 1
        # Сохраняем текущее состояние в историю
        conn.execute(
            "INSERT INTO config_history (config_id, content, version, changed_by) VALUES (?, ?, ?, 'rollback')",
            (config_id, cur_cfg["content"], cur_cfg["version"])
        )
        conn.execute(
            "UPDATE configs SET content = ?, version = ? WHERE id = ?",
            (hist["content"], new_version, config_id)
        )
        return {"message": f"Откат к версии {body.version} выполнен", "new_version": new_version}


@router.post("/apply")
def apply_config(body: ApplyRequest):
    """Применить конфигурацию к устройствам (массово)"""
    result = apply_config_to_devices(body)
    return result
