"""
Сервис удалённой перезагрузки IP-телефонов через HTTP API.
Каждый вендор имеет свой endpoint для reboot.
"""

import logging
import requests
from requests.auth import HTTPBasicAuth, HTTPDigestAuth

logger = logging.getLogger(__name__)

# Таймаут HTTP-запросов (секунды)
HTTP_TIMEOUT = 5

# Настройки доступа (в prod-среде берутся из env/vault)
VENDOR_CREDS = {
    "yealink":    {"user": "admin", "password": "admin"},
    "cisco":      {"user": "admin", "password": "cisco"},
    "grandstream": {"user": "admin", "password": "admin"},
    "fanvil":     {"user": "admin", "password": "admin"},
    "snom":       {"user": "admin", "password": "admin"},
}


def reboot_device_http(ip_address: str, vendor: str) -> dict:
    """
    Отправляет команду перезагрузки на телефон.
    Возвращает {"ok": bool, "message": str}
    """
    vendor = vendor.lower()
    creds = VENDOR_CREDS.get(vendor, {"user": "admin", "password": "admin"})

    try:
        if vendor == "yealink":
            return _reboot_yealink(ip_address, creds)
        elif vendor == "cisco":
            return _reboot_cisco(ip_address, creds)
        elif vendor == "grandstream":
            return _reboot_grandstream(ip_address, creds)
        elif vendor == "fanvil":
            return _reboot_fanvil(ip_address, creds)
        elif vendor == "snom":
            return _reboot_snom(ip_address, creds)
        else:
            return _reboot_yealink(ip_address, creds)  # generic fallback
    except requests.exceptions.ConnectTimeout:
        return {"ok": False, "message": f"Таймаут подключения к {ip_address}"}
    except requests.exceptions.ConnectionError:
        return {"ok": False, "message": f"Недоступен {ip_address}"}
    except Exception as e:
        logger.error(f"Reboot error for {ip_address} ({vendor}): {e}")
        return {"ok": False, "message": str(e)}


def _reboot_yealink(ip: str, creds: dict) -> dict:
    """Yealink: POST /cgi-bin/ConfigManApp.com?key=Reboot"""
    resp = requests.post(
        f"http://{ip}/cgi-bin/ConfigManApp.com",
        data={"key": "Reboot"},
        auth=HTTPDigestAuth(creds["user"], creds["password"]),
        timeout=HTTP_TIMEOUT,
        verify=False,
    )
    if resp.status_code in (200, 302):
        return {"ok": True, "message": "Yealink reboot initiated"}
    return {"ok": False, "message": f"HTTP {resp.status_code}"}


def _reboot_cisco(ip: str, creds: dict) -> dict:
    """Cisco: POST /CGI/Java/Serviceability?adapter=device.statistics.device"""
    resp = requests.get(
        f"http://{ip}/CGI/Java/Serviceability",
        params={"adapter": "device.statistics.device"},
        auth=HTTPBasicAuth(creds["user"], creds["password"]),
        timeout=HTTP_TIMEOUT,
        verify=False,
    )
    if resp.status_code == 200:
        return {"ok": True, "message": "Cisco reboot initiated"}
    return {"ok": False, "message": f"HTTP {resp.status_code}"}


def _reboot_grandstream(ip: str, creds: dict) -> dict:
    """Grandstream: POST /cgi-bin/api-sys_operation?passcode=<pass>&request=REBOOT"""
    resp = requests.post(
        f"http://{ip}/cgi-bin/api-sys_operation",
        data={"passcode": creds["password"], "request": "REBOOT"},
        timeout=HTTP_TIMEOUT,
        verify=False,
    )
    if resp.status_code == 200:
        return {"ok": True, "message": "Grandstream reboot initiated"}
    return {"ok": False, "message": f"HTTP {resp.status_code}"}


def _reboot_fanvil(ip: str, creds: dict) -> dict:
    """Fanvil: POST /cgi-bin/ConfigManApp.com (same as Yealink)"""
    return _reboot_yealink(ip, creds)


def _reboot_snom(ip: str, creds: dict) -> dict:
    """Snom: GET /advanced_update.htm?reboot=1"""
    resp = requests.get(
        f"http://{ip}/advanced_update.htm",
        params={"reboot": "1"},
        auth=HTTPBasicAuth(creds["user"], creds["password"]),
        timeout=HTTP_TIMEOUT,
        verify=False,
    )
    if resp.status_code == 200:
        return {"ok": True, "message": "Snom reboot initiated"}
    return {"ok": False, "message": f"HTTP {resp.status_code}"}
