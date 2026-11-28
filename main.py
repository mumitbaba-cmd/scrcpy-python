from pathlib import Path
import socket
import subprocess
import time
import av
import cv2

BASE_DIR = Path(__file__).resolve().parent
ADB = BASE_DIR / ("adb.exe" if (BASE_DIR / "adb.exe").exists() else "adb")
SERVER_PATH = BASE_DIR / "server"
REMOTE_SERVER = "/data/local/tmp/scrcpy-server.jar"
LOCAL_PORT = 27183
TARGET_WIDTH = 350


def run_adb(*args):
  return subprocess.run([str(ADB), *args], check=True, text=True)


def start_stream():
  if not ADB.exists():
    raise FileNotFoundError(f"ADB bulunamadı: {ADB}")
  if not SERVER_PATH.exists():
    raise FileNotFoundError(f"server dosyası bulunamadı: {SERVER_PATH}")

  run_adb("push", str(SERVER_PATH), REMOTE_SERVER)
  run_adb("forward", f"tcp:{LOCAL_PORT}", "localabstract:scrcpy")

  server_proc = subprocess.Popen([
      str(ADB),
      "shell",
      f"CLASSPATH={REMOTE_SERVER}",
      "app_process",
      "/",
      "com.genymobile.scrcpy.Server",
      "5.0.1",
      "log_level=info",
      "tunnel_forward=true",
      "audio=false",
      "control=false",
      "control=false",
  ])

  time.sleep(1.0)
  sock = socket.create_connection(("127.0.0.1", LOCAL_PORT), timeout=5)
  sock.settimeout(None)

  _dummy = sock.recv(1)
  _device_name = sock.recv(64)

  return server_proc, sock
  
  def has_connected_device() -> bool:
   res = subprocess.run([str(ADB), "devices"], capture_output=True, text=True)
  for line in res.stdout.splitlines()[1:]:
    parts = line.strip().split("\t")
    if len(parts) == 2 and parts[1] == "device":
      return True
  return False


def main():
  server_proc = None
  sock = None
  try:
    server_proc, sock = start_stream()

    sock_file = sock.makefile("rb", buffering=0)
    container = av.open(sock_file, format="h264")

    for frame in container.decode(video=0):
      img = frame.to_ndarray(format="bgr24")
      
      h, w = img.shape[:2]
      if w > TARGET_WIDTH:
          scale = TARGET_WIDTH / w
          new_size = (TARGET_WIDTH, int(h * scale))
          img = cv2.resize(img, new_size, interpolation=cv2.INTER_AREA)
          
      cv2.imshow("scrcpy-py-cv2", img)

      key = cv2.waitKey(1) & 0xFF
      if key in (ord("q"), 27):
        break
  except (av.error.EOFError, TimeoutError, OSError):
      pass

  except KeyboardInterrupt:
    pass
  finally:
    cv2.destroyAllWindows()
    if sock is not None:
      sock.close()
    if server_proc is not None:
      server_proc.terminate()
    try:
      run_adb("forward", "--remove", f"tcp:{LOCAL_PORT}")
    except Exception:
      pass


if __name__ == "__main__":
  main()