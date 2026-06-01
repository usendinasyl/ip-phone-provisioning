"""
Сервис массового применения конфигураций к устройствам.
Поддерживает фильтрацию по: device_ids, org_id, group_id, model.
"""

import logging
from database import get_connection
from schemas import ApplyRequest
from .reboot import reboot_device_http
from .config_renderer import render_config

logger = logging.getLogger(__name__)


def apply_config_to_devices(req: ApplyRequest) -> dict:
    with get_connection() as conn:
        # Получаем конфигурацию
        cfg = conn.execute("SELECT * FROM configs WHERE id = ? AND is_active = 1", (req.config_id,)).fetchone()
        if not cfg:
            return {"error": f"Конфигурация {req.config_id} не найдена"}
        cfg = dict(cfg)

        # Строим запрос для выбора устройств
        clauses, params = ["vendor = ?"], [cfg["vendor"]]

        if req.device_ids:
            placeholders = ",".join("?" * len(req.device_ids))
            clauses.append(f"id IN ({placeholders})")
            params.extend(req.device_ids)
        else:
            if req.org_id:
                clauses.append("org_id = ?");   params.append(req.org_id)
            if req.group_id:
                clauses.append("group_id = ?"); params.append(req.group_id)
            if req.model:
                clauses.append("model = ?");    params.append(req.model)

        where = "WHERE " + " AND ".join(clauses)
        devices = conn.execute(
            f"SELECT * FROM devices {where}", params
        ).fetchall()

        if not devices:
            return {"message": "Устройства не найдены по указанным фильтрам", "applied": 0}

        results = []
        success_count = 0
        error_count = 0

        for dev in devices:
            device = dict(dev)
            try:
                rendered = render_config(cfg["content"], device)
                # В реальной системе здесь бы отправлялся конфиг через TFTP/HTTP push
                # Сейчас записываем факт применения
                conn.execute(
                    """INSERT INTO provision_logs
                       (device_id, mac_address, config_id, action, status, message, ip_address)
                       VALUES (?, ?, ?, 'apply', 'success', ?, ?)""",
                    (device["id"], device["mac_address"], cfg["id"],
                     f"Config '{cfg['name']}' v{cfg['version']} applied", device.get("ip_address"))
                )

                reboot_result = {"ok": False, "message": "reboot skipped"}
                if req.reboot and device.get("ip_address"):
                    reboot_result = reboot_device_http(device["ip_address"], device["vendor"])
                    conn.execute(
                        """INSERT INTO provision_logs
                           (device_id, mac_address, action, status, message, ip_address)
                           VALUES (?, ?, 'reboot', ?, ?, ?)""",
                        (device["id"], device["mac_address"],
                         "success" if reboot_result["ok"] else "error",
                         reboot_result.get("message"), device.get("ip_address"))
                    )

                success_count += 1
                results.append({
                    "device_id": device["id"],
                    "mac": device["mac_address"],
                    "status": "success",
                    "reboot": reboot_result,
                })
            except Exception as e:
                error_count += 1
                logger.error(f"Failed to apply config to {device['mac_address']}: {e}")
                conn.execute(
                    """INSERT INTO provision_logs
                       (device_id, mac_address, config_id, action, status, message)
                       VALUES (?, ?, ?, 'apply', 'error', ?)""",
                    (device["id"], device["mac_address"], cfg["id"], str(e))
                )
                results.append({
                    "device_id": device["id"],
                    "mac": device["mac_address"],
                    "status": "error",
                    "message": str(e),
                })

    return {
        "config": cfg["name"],
        "version": cfg["version"],
        "total": len(results),
        "success": success_count,
        "errors": error_count,
        "results": results,
    }
