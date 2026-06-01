"""
HTTP Provisioning endpoint — телефоны сами запрашивают конфиг при загрузке.
URL для телефона: http://<server>/provision/{mac}
Используется с DHCP Option 66 или прямой настройкой в телефоне.
"""

from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import PlainTextResponse, Response
from database import get_connection
from services.config_renderer import render_config
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


def _mac_normalize(mac: str) -> str:
    return mac.upper().replace("-", ":").replace(".", ":")


@router.get("/{mac}", response_class=PlainTextResponse)
def provision_by_mac(mac: str, request: Request):
    """
    Телефон запрашивает свою конфигурацию по MAC-адресу.
    Сервер ищет наиболее подходящий конфиг:
      1. Конфиг для конкретного устройства (по group_id)
      2. Конфиг для организации (по org_id)
      3. Конфиг для модели
      4. Общий конфиг для вендора
    """
    mac_norm = _mac_normalize(mac)
    client_ip = request.client.host if request.client else "unknown"

    with get_connection() as conn:
        # Обновляем статус устройства
        conn.execute(
            "UPDATE devices SET last_seen = CURRENT_TIMESTAMP, status = 'online', ip_address = ? WHERE mac_address = ?",
            (client_ip, mac_norm)
        )
        device = conn.execute(
            "SELECT * FROM devices WHERE mac_address = ?", (mac_norm,)
        ).fetchone()

        if not device:
            logger.warning(f"Unknown device MAC={mac_norm} from {client_ip}")
            # Логируем попытку неизвестного устройства
            conn.execute(
                """INSERT INTO provision_logs (mac_address, action, status, message, ip_address)
                   VALUES (?, 'provision', 'error', 'unknown device', ?)""",
                (mac_norm, client_ip)
            )
            raise HTTPException(404, f"Устройство {mac_norm} не зарегистрировано")

        device = dict(device)
        # Приоритет конфигурации: group > org > model > vendor
        cfg = None
        if device.get("group_id"):
            cfg = conn.execute(
                "SELECT * FROM configs WHERE group_id = ? AND vendor = ? AND is_active = 1 ORDER BY version DESC LIMIT 1",
                (device["group_id"], device["vendor"])
            ).fetchone()
        if not cfg and device.get("org_id"):
            cfg = conn.execute(
                "SELECT * FROM configs WHERE org_id = ? AND vendor = ? AND is_active = 1 ORDER BY version DESC LIMIT 1",
                (device["org_id"], device["vendor"])
            ).fetchone()
        if not cfg and device.get("model"):
            cfg = conn.execute(
                "SELECT * FROM configs WHERE model = ? AND vendor = ? AND is_active = 1 ORDER BY version DESC LIMIT 1",
                (device["model"], device["vendor"])
            ).fetchone()
        if not cfg:
            cfg = conn.execute(
                "SELECT * FROM configs WHERE vendor = ? AND org_id IS NULL AND is_active = 1 ORDER BY version DESC LIMIT 1",
                (device["vendor"],)
            ).fetchone()

        if not cfg:
            conn.execute(
                """INSERT INTO provision_logs (device_id, mac_address, action, status, message, ip_address)
                   VALUES (?, ?, 'provision', 'error', 'no config found', ?)""",
                (device["id"], mac_norm, client_ip)
            )
            raise HTTPException(404, "Конфигурация для устройства не найдена")

        cfg = dict(cfg)
        rendered = render_config(cfg["content"], device)

        # Лог успешного provisioning
        conn.execute(
            """INSERT INTO provision_logs (device_id, mac_address, config_id, action, status, message, ip_address)
               VALUES (?, ?, ?, 'provision', 'success', ?, ?)""",
            (device["id"], mac_norm, cfg["id"],
             f"Config '{cfg['name']}' v{cfg['version']} delivered", client_ip)
        )

    logger.info(f"Provisioned {mac_norm} ({device['vendor']} {device['model']}) from {client_ip}")

    # Возвращаем контент-тип в зависимости от вендора
    content_type = "text/plain"
    if device["vendor"] == "cisco":
        content_type = "text/xml"
    return Response(content=rendered, media_type=content_type)
