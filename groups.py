from fastapi import APIRouter, HTTPException
from database import get_connection
from schemas import GroupCreate, GroupOut

router = APIRouter()


@router.get("/", response_model=list[GroupOut])
def list_groups(org_id: int | None = None):
    with get_connection() as conn:
        if org_id:
            rows = conn.execute(
                "SELECT * FROM device_groups WHERE org_id = ? ORDER BY name", (org_id,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM device_groups ORDER BY name").fetchall()
    return [dict(r) for r in rows]


@router.post("/", response_model=GroupOut, status_code=201)
def create_group(body: GroupCreate):
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO device_groups (name, org_id) VALUES (?, ?) RETURNING *",
            (body.name, body.org_id)
        )
        return dict(cur.fetchone())


@router.delete("/{group_id}", status_code=204)
def delete_group(group_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM device_groups WHERE id = ?", (group_id,))
