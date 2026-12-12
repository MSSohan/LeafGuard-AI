#!/usr/bin/env python3
"""Send one leaf photo to the running server:  python tools/test_api.py leaf.jpg [server_ip]"""
import sys
import requests

if len(sys.argv) < 2:
    sys.exit("Usage: python tools/test_api.py path/to/leaf.jpg [server_ip]")
host = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"
with open(sys.argv[1], "rb") as f:
    r = requests.post("http://%s:5000/predict" % host, data=f.read(),
                      headers={"Content-Type": "image/jpeg"}, timeout=60)
print(r.status_code)
print(r.text)
