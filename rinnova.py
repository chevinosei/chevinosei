"""Chiede a Instagram un token valido altri 60 giorni e lo scrive su stdout."""
import json, os, sys, urllib.error, urllib.parse, urllib.request

token = os.environ["IG_TOKEN"].strip()
host = os.environ.get("IG_HOST", "https://graph.instagram.com")
q = urllib.parse.urlencode({"grant_type": "ig_refresh_token", "access_token": token})
try:
    with urllib.request.urlopen(f"{host}/refresh_access_token?{q}", timeout=60) as r:
        print(json.load(r)["access_token"], end="")
except urllib.error.HTTPError as e:
    sys.exit(f"Rinnovo non riuscito ({e.code}): " + e.read().decode(errors="replace").replace(token, "***"))
