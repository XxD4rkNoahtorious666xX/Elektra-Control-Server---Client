"""Persistente, validerte innstillinger. Ingen kjøring av gammel config.py."""
from __future__ import annotations
import copy
import json
import os
import socket
import sys
import tempfile
from pathlib import Path

APP_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
LOCAL_DATA = Path(os.getenv("LOCALAPPDATA") or Path.home() / ".local" / "share")
DATA_ROOT = LOCAL_DATA / "Elektra" / "Control Server - Client"
LEGACY_CLIENT_CONFIG = LOCAL_DATA / "Elektra" / "Kontoret System" / "Client" / "config.json"
CLIENT_DEFAULTS = dict(server_host="127.0.0.1", server_port=12000,
    transport="TCP", elink_id="EKS-Client", elink_server_id="EKS-Server",
    elink_tcp_port=15002, elink_udp_port=25001, elink_broadcast_ip="255.255.255.255",
    elink_token="", serial_port="", auto_connect=False)


def check_port(value, label):
    if type(value) is not int or not 1 <= value <= 65535:
        raise ValueError(f"{label}: port må være 1–65535")
    return value


def check_id(value, label):
    if not isinstance(value,str) or not value.strip() or len(value)>128 or "\x00" in value:
        raise ValueError(f"{label}: ugyldig ID")
    return value


def validate(data, role):
    if role != "Client":raise ValueError("Dette prosjektet inneholder bare klienten.")
    defaults = CLIENT_DEFAULTS
    cfg = copy.deepcopy(defaults)
    cfg.update({k: copy.deepcopy(v) for k,v in data.items() if k in defaults})
    for k,v in defaults.items():
        if type(v) is bool and type(cfg[k]) is not bool:
            raise ValueError(f"{k}: forventet av/på")
        if type(v) is str and not isinstance(cfg[k],str):
            raise ValueError(f"{k}: forventet tekst")
        if type(v) is int:
            check_port(cfg[k], k)
    socket.inet_aton(cfg["elink_broadcast_ip"])
    check_id(cfg["elink_id"], "E-Link-ID")
    if cfg["transport"] not in ("TCP","E-Link"):
        raise ValueError("Velg TCP eller E-Link")
    check_id(cfg["elink_server_id"], "Server-ID")
    if cfg["elink_server_id"] == cfg["elink_id"]:
        raise ValueError("Server og Client må ha ulike E-Link-ID-er")
    if not cfg["server_host"].strip():
        raise ValueError("Serveradresse mangler")
    return cfg


class ConfigStore:
    def __init__(self, role="Client", root=None, legacy=None):
        if role!="Client":raise ValueError("Dette prosjektet inneholder bare klienten.")
        self.role=role
        self.folder=Path(root or DATA_ROOT)/role
        self.path=self.folder/"config.json"
        self.legacy=Path(legacy) if legacy is not None else (LEGACY_CLIENT_CONFIG if root is None else self.folder/"no-legacy.json")
        self.defaults=CLIENT_DEFAULTS
        self.notice=""
        self.data=copy.deepcopy(self.defaults)

    def load(self):
        if self.path.exists():
            try:
                self.data=validate(json.loads(self.path.read_text(encoding="utf-8-sig")),self.role)
            except Exception:
                self.notice="Kunne ikke lese config.json. Standardverdier vises; eksisterende fil bevares til du lagrer."
        elif self.legacy.is_file():
            try:
                cfg=validate(json.loads(self.legacy.read_text(encoding="utf-8-sig")),self.role)
                self.save(cfg)
                self.notice="Tidligere klientinnstillinger er kopiert. Den gamle konfigurasjonen er urørt."
            except Exception:
                self.notice="Kunne ikke importere gamle klientinnstillinger. Kontroller Innstillinger; originalen er urørt."
        return copy.deepcopy(self.data)

    def save(self,data):
        cfg=validate(data,self.role)
        self.folder.mkdir(parents=True,exist_ok=True)
        if self.path.exists():
            import shutil
            shutil.copy2(self.path,self.folder/"config.backup.json")
        fd,tmp=tempfile.mkstemp(prefix=".config-",suffix=".json",dir=self.folder)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                json.dump(cfg,f,ensure_ascii=False,indent=2); f.write("\n")
                f.flush(); os.fsync(f.fileno())
            os.replace(tmp,self.path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
        self.data=copy.deepcopy(cfg)
        return cfg
