from fastapi import APIRouter, HTTPException
from database import get_connection
from schemas import OrgCreate, OrgOut

router = APIRouter()


@router.get("/", response_model=list[OrgOut])
def list_orgs():
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM organizations ORDER BY name").fetchall()
    return [dict(r) for r in rows]


@router.post("/", response_model=OrgOut, status_code=201)
def create_org(body: OrgCreate):
    with get_connection() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO organizations (name, city) VALUES (?, ?) RETURNING *",
                (body.name, body.city)
            )
            return dict(cur.fetchone())
        except Exception as e:
            raise HTTPException(400, str(e))


@router.delete("/{org_id}", status_code=204)
def delete_org(org_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM organizations WHERE id = ?", (org_id,))
