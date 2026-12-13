"""Network helpers: find this computer's LAN IP(s) and print the ESP32 setup banner."""
import re
import socket
from pathlib import Path


def _usable(ip):
    return bool(ip) and not ip.startswith(("127.", "169.254.", "0."))


def get_lan_ips():
    """Return (primary_ip, [other_ips]). primary is the interface used for the default route."""
    primary = None
    for target in (("8.8.8.8", 80), ("192.168.1.1", 80), ("10.0.0.1", 80), ("192.168.137.2", 80)):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.5)
            s.connect(target)          # UDP connect: no packet is actually sent
            ip = s.getsockname()[0]
            s.close()
            if _usable(ip):
                primary = ip
                break
        except OSError:
            continue
    others = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if _usable(ip) and ip != primary and ip not in others:
                others.append(ip)
    except OSError:
        pass
    if primary is None and others:
        primary = others.pop(0)
    return primary, others


def write_firmware_ip(ip, config_path):
    """Rewrite  #define SERVER_IP "..."  in firmware config.h. Returns True on success."""
    p = Path(config_path)
    if not p.exists():
        return False
    text = p.read_text(encoding="utf-8")
    new, n = re.subn(r'(#define\s+SERVER_IP\s+)"[^"]*"', r'\1"%s"' % ip, text)
    if n == 0:
        return False
    p.write_text(new, encoding="utf-8")
    return True


def print_banner(port, primary, others, wrote_config=None):
    line = "=" * 66
    print()
    print(line)
    print("   LeafGuard AI  -  Plant Leaf Disease Detection Server")
    print(line)
    if primary:
        print("   >>> COMPUTER IP  :  %s   <<<" % primary)
        print()
        print("   Type this IP on the camera's Wi-Fi setup page, or put it in")
        print("   firmware/LeafGuardCam/config.h before flashing the ESP32-CAM:")
        print()
        print('       #define SERVER_IP   "%s"' % primary)
        print("       #define SERVER_PORT %d" % port)
        print()
        print("   ESP32 will POST photos to : http://%s:%d/predict" % (primary, port))
        print("   Dashboard (this PC)       : http://127.0.0.1:%d" % port)
        print("   Dashboard (phone / other) : http://%s:%d" % (primary, port))
    else:
        print("   !! Could not detect a LAN IP. Connect this PC to Wi-Fi/hotspot")
        print("      and run  ipconfig  (Windows)  or  ip addr  (Linux) manually.")
    if others:
        print()
        print("   Other adapters found (use one of these if the first does not work,")
        print("   e.g. Windows Mobile Hotspot is usually 192.168.137.1):")
        for ip in others:
            print("       - %s" % ip)
    if wrote_config is True:
        print()
        print("   [OK] firmware/LeafGuardCam/config.h updated with SERVER_IP automatically.")
    elif wrote_config is False:
        print()
        print("   [!] Could not update config.h automatically - edit it by hand.")
    print()
    print("   ESP32-CAM and this PC must be on the SAME Wi-Fi network.")
    print(line)
    print()
