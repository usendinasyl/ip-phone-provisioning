"""
Инициализация базы данных SQLite
"""

import sqlite3
import os
from pathlib import Path

DB_PATH = os.getenv("DB_PATH", "provisioning.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS organizations (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT NOT NULL UNIQUE,
            city      TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS device_groups (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT NOT NULL,
            org_id    INTEGER REFERENCES organizations(id) ON DELETE SET NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS devices (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            mac_address TEXT NOT NULL UNIQUE,
            model       TEXT NOT NULL,
            vendor      TEXT NOT NULL DEFAULT 'generic',
            ip_address  TEXT,
            org_id      INTEGER REFERENCES organizations(id) ON DELETE SET NULL,
            group_id    INTEGER REFERENCES device_groups(id) ON DELETE SET NULL,
            status      TEXT NOT NULL DEFAULT 'unknown',
            last_seen   DATETIME,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS configs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            vendor      TEXT NOT NULL,
            model       TEXT,
            org_id      INTEGER REFERENCES organizations(id) ON DELETE SET NULL,
            group_id    INTEGER REFERENCES device_groups(id) ON DELETE SET NULL,
            content     TEXT NOT NULL,
            version     INTEGER NOT NULL DEFAULT 1,
            is_active   INTEGER NOT NULL DEFAULT 1,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS config_history (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            config_id   INTEGER NOT NULL REFERENCES configs(id),
            content     TEXT NOT NULL,
            version     INTEGER NOT NULL,
            changed_by  TEXT DEFAULT 'system',
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS provision_logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id   INTEGER REFERENCES devices(id) ON DELETE SET NULL,
            mac_address TEXT,
            config_id   INTEGER REFERENCES configs(id) ON DELETE SET NULL,
            action      TEXT NOT NULL,
            status      TEXT NOT NULL,
            message     TEXT,
            ip_address  TEXT,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS reboot_tasks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id   INTEGER REFERENCES devices(id),
            mac_address TEXT NOT NULL,
            ip_address  TEXT NOT NULL,
            status      TEXT NOT NULL DEFAULT 'pending',
            method      TEXT NOT NULL DEFAULT 'http',
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
            executed_at DATETIME
        );
        """)

        # Seed demo data if empty
        cur = conn.execute("SELECT COUNT(*) FROM organizations")
        if cur.fetchone()[0] == 0:
            conn.executescript("""
            INSERT INTO organizations (name, city) VALUES
                ('Астана Финанс', 'Астана'),
                ('Алматы Телеком', 'Алматы'),
                ('Шымкент Офис', 'Шымкент');

            INSERT INTO device_groups (name, org_id) VALUES
                ('Отдел продаж', 1),
                ('Бухгалтерия',  1),
                ('IT отдел',     2);

            INSERT INTO devices (mac_address, model, vendor, ip_address, org_id, group_id, status) VALUES
                ('00:11:22:33:44:01', 'T46S',  'yealink',    '192.168.1.101', 1, 1, 'online'),
                ('00:11:22:33:44:02', 'T46S',  'yealink',    '192.168.1.102', 1, 1, 'online'),
                ('00:11:22:33:44:03', 'T42S',  'yealink',    '192.168.1.103', 1, 2, 'offline'),
                ('00:11:22:33:44:04', '7942G', 'cisco',      '192.168.2.101', 2, 3, 'online'),
                ('00:11:22:33:44:05', 'GXP2160','grandstream','192.168.3.101', 3, NULL,'unknown');

            INSERT INTO configs (name, vendor, model, org_id, content) VALUES
                ('Yealink T46S Base', 'yealink', 'T46S', 1,
                 'account.1.sip_server.1.address = sip.astana.kz
account.1.sip_server.1.port = 5060
account.1.display_name = #{display_name}
account.1.user_name = #{extension}
account.1.password = #{password}
lang.gui = Russian
features.call_waiting.enable = 1
features.intercom.enable = 0'),
                ('Cisco 7942G Base', 'cisco', '7942G', 2,
                 '<device>
  <sipProfile>
    <sipProxies><backupProxy>sip.almaty.kz</backupProxy></sipProxies>
    <callFeatures><cnfJoinEnabled>true</cnfJoinEnabled></callFeatures>
  </sipProfile>
</device>');
            """)
