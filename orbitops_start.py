"""Start the local OrbitOps server and explicitly open its URL when ready."""
import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from http.client import HTTPConnection

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"

def available_port():
    for port in range(8527, 8550):
        with socket.socket() as sock:
            try:
                sock.bind((HOST, port))
                return port
            except OSError:
                continue
    raise RuntimeError("Ports 8527-8549 are busy. Close older launcher windows.")

def ready(port):
    conn = HTTPConnection(HOST, port, timeout=1)
    try:
        conn.request("GET", "/_stcore/health")
        response = conn.getresponse()
        return response.status == 200 and response.read().strip() == b"ok"
    except (OSError, ConnectionError):
        return False
    finally:
        conn.close()

def main():
    port = available_port()
    url = f"http://{HOST}:{port}/"
    print("Starting OrbitOps at", url)
    proc = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py",
        "--global.developmentMode=false", "--server.headless=true",
        "--server.address="+HOST, "--browser.serverAddress="+HOST,
        "--server.port="+str(port)], cwd=ROOT)
    try:
        for i in range(240):
            if proc.poll() is not None:
                print("Startup failed. Please share the error above.")
                return 1
            if ready(port):
                print("Ready. If your browser does not open, paste this into Chrome:", url)
                try:
                    if os.name == "nt":
                        os.startfile(url)
                    else:
                        webbrowser.open(url)
                except OSError as exc:
                    print("Browser error:", exc)
                print("Keep this window open. Press Ctrl+C to stop.")
                break
            time.sleep(.25)
        else:
            print("Startup is slow. Check the messages above and try", url)
        return proc.wait()
    except KeyboardInterrupt:
        return 0
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait()

if __name__ == "__main__":
    sys.exit(main())
