#!/usr/bin/env python3
"""Detect this PC's LAN IP, print it, and write it into firmware/LeafGuardCam/config.h (SERVER_IP)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))
import netutil

primary, others = netutil.get_lan_ips()
netutil.print_banner(5000, primary, others,
                     netutil.write_firmware_ip(primary, ROOT / "firmware" / "LeafGuardCam" / "config.h") if primary else None)
