"""Küçük ThingsBoard REST yardımcısı (yalnızca Python standart kütüphanesi).

Kullanım:
    from tb_client import TB, load_env
    env = load_env("config.local.env")
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
"""
import json
import os
import urllib.error
import urllib.request


def load_env(path):
    """KEY=VALUE satırlarını okur (# ile başlayan satırlar yorumdur)."""
    env = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    env[key.strip()] = value.strip()
    return env


class TB:
    def __init__(self, url, username, password):
        self.url = url.rstrip("/")
        self.token = None
        reply = self.req("POST", "/api/auth/login",
                         {"username": username, "password": password}, auth=False)
        self.token = reply["token"]

    def req(self, method, path, body=None, auth=True, timeout=60):
        data = None if body is None else json.dumps(body).encode()
        headers = {"Content-Type": "application/json"}
        if auth and self.token:
            headers["X-Authorization"] = "Bearer " + self.token
        request = urllib.request.Request(self.url + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                text = response.read().decode()
        except urllib.error.HTTPError as err:
            raise RuntimeError(f"{method} {path} -> HTTP {err.code}: {err.read().decode()[:800]}") from None
        return json.loads(text) if text else None

    # --- cihaz yardımcıları -------------------------------------------------
    def find_device_profile(self, name):
        page = self.req("GET", "/api/deviceProfiles?pageSize=100&page=0")
        for item in page["data"]:
            if item["name"] == name:
                return item
        return None

    def find_device(self, name):
        try:
            return self.req("GET", "/api/tenant/devices?deviceName=" + urllib.request.quote(name))
        except RuntimeError:
            return None

    def device_token(self, device_id):
        creds = self.req("GET", f"/api/device/{device_id}/credentials")
        return creds["credentialsId"]
