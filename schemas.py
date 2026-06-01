"""
Pydantic-схемы для валидации запросов и ответов
"""

from pydantic import BaseModel, field_validator
from typing import Optional, List
from datetime import datetime
import re


# ── Organizations ──────────────────────────────────────────────────────────────

class OrgCreate(BaseModel):
    name: str
    city: Optional[str] = None

class OrgOut(BaseModel):
    id: int
    name: str
    city: Optional[str]
    created_at: str


# ── Groups ─────────────────────────────────────────────────────────────────────

class GroupCreate(BaseModel):
    name: str
    org_id: Optional[int] = None

class GroupOut(BaseModel):
    id: int
    name: str
    org_id: Optional[int]
    created_at: str


# ── Devices ────────────────────────────────────────────────────────────────────

class DeviceCreate(BaseModel):
    mac_address: str
    model: str
    vendor: str = "generic"
    ip_address: Optional[str] = None
    org_id: Optional[int] = None
    group_id: Optional[int] = None

    @field_validator("mac_address")
    @classmethod
    def validate_mac(cls, v: str) -> str:
        v = v.strip().upper().replace("-", ":")
        if not re.match(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$", v):
            raise ValueError("Неверный формат MAC-адреса")
        return v

class DeviceUpdate(BaseModel):
    ip_address: Optional[str] = None
    org_id:     Optional[int] = None
    group_id:   Optional[int] = None
    status:     Optional[str] = None

class DeviceOut(BaseModel):
    id: int
    mac_address: str
    model: str
    vendor: str
    ip_address: Optional[str]
    org_id: Optional[int]
    group_id: Optional[int]
    status: str
    last_seen: Optional[str]
    created_at: str


# ── Configs ────────────────────────────────────────────────────────────────────

class ConfigCreate(BaseModel):
    name:     str
    vendor:   str
    model:    Optional[str] = None
    org_id:   Optional[int] = None
    group_id: Optional[int] = None
    content:  str

class ConfigUpdate(BaseModel):
    name:    Optional[str] = None
    content: Optional[str] = None
    model:   Optional[str] = None

class ConfigOut(BaseModel):
    id: int
    name: str
    vendor: str
    model: Optional[str]
    org_id: Optional[int]
    group_id: Optional[int]
    version: int
    is_active: int
    content: str
    created_at: str


# ── Mass apply ─────────────────────────────────────────────────────────────────

class ApplyRequest(BaseModel):
    config_id:  int
    device_ids: Optional[List[int]] = None   # пусто = применить ко всем
    org_id:     Optional[int] = None
    group_id:   Optional[int] = None
    model:      Optional[str] = None
    reboot:     bool = True

class RollbackRequest(BaseModel):
    config_id: int
    version:   int


# ── Logs ───────────────────────────────────────────────────────────────────────

class LogOut(BaseModel):
    id: int
    mac_address: Optional[str]
    device_id: Optional[int]
    config_id: Optional[int]
    action: str
    status: str
    message: Optional[str]
    ip_address: Optional[str]
    created_at: str
