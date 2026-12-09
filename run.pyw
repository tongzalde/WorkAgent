import os, sys, json, time, subprocess, urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_BASE = f"https://raw.githubusercontent.com/tongzalde/WorkAgent/main"

def fetch_bytes(filename):
    url = f"{RAW_BASE}/{filename}?t={int(time.time())}"
    req = urllib.request.Request(url, headers={"User-Agent": "WorkAgent-Updater"})
    with urllib.request.urlopen(req, timeout=5) as res:
        return res.read()

def check_and_update():
    local_ver_path = os.path.join(BASE_DIR, "version.json")
    local_ver = "0.0.0"
    if os.path.exists(local_ver_path):
        try:
            with open(local_ver_path, "r", encoding="utf-8") as f:
                local_ver = json.load(f).get("version", "0.0.0")
        except Exception:
            pass

    try:
        remote_raw = fetch_bytes("version.json")
        remote_info = json.loads(remote_raw.decode("utf-8"))
        if remote_info.get("version", "0.0.0") != local_ver:
            downloaded = {fname: fetch_bytes(fname) for fname in remote_info.get("files", [])}
            for fname, content in downloaded.items():
                target = os.path.join(BASE_DIR, fname)
                tmp = target + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(content)
                os.replace(tmp, target)
            with open(local_ver_path, "wb") as f:
                f.write(remote_raw)
    except Exception:
        pass

if __name__ == "__main__":
    check_and_update()
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    main_script = os.path.join(BASE_DIR, "WorkAgent.pyw")
    subprocess.Popen([pythonw if os.path.exists(pythonw) else "pythonw", main_script], cwd=BASE_DIR)