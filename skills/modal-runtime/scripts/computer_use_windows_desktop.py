# Modal Windows 桌面沙箱（基于官方 computer_use_linux_desktop.py 的 Windows 版）
# 功能：Windows Server 2025 microVM + TightVNC/noVNC 浏览器实时桌面 + 剪贴板按钮 + Python 桌面操作 + 可选 Agent
# 运行：modal run computer_use_windows_desktop.py [--task "..."]；VNC 密码 modalvnc，Ctrl-C 结束并销毁沙箱

import base64, json, os, subprocess, sys, time, urllib.error, urllib.request
from collections.abc import Callable
from pathlib import Path
import modal

app = modal.App("example-computer-use-windows-desktop")
MINUTES = 60
BASE_IMAGE = "modal/base/windows-server:latest"
CUSTOM_IMAGE_TAG = "modal-windows-vnc:v1"
PYTHON = r"C:\Program Files\Python312\python.exe"
DESKTOP_PY = r"C:\agent\desktop.py"
VNC_PASSWORD = "modalvnc"
WIDTH, HEIGHT = 1920, 1080
VIEWER_PORT = 6080

# 沙箱内 C:\agent\desktop.py：截图、鼠标键盘、启动程序、演示
DESKTOP_PY_SOURCE = r"""import base64, io, json, subprocess, sys, time
import pyautogui, pyperclip
from PIL import ImageGrab

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.05
KEYS = {"return": "enter", "escape": "esc", "control": "ctrl", "cmd": "win", "super": "win"}

def shot():
    buf = io.BytesIO(); ImageGrab.grab().save(buf, "PNG")
    sys.stdout.write(base64.b64encode(buf.getvalue()).decode()); sys.stdout.flush()

def press(key):
    parts = [KEYS.get(p.strip().lower(), p.strip().lower()) for p in key.split("+") if p.strip()]
    (pyautogui.press if len(parts) == 1 else pyautogui.hotkey)(*parts)

def act(p):
    a = p.pop("action")
    if a == "click": pyautogui.click(p["x"], p["y"], button=p.get("button", "left"), clicks=p.get("count", 1), interval=.1)
    elif a == "move": pyautogui.moveTo(p["x"], p["y"])
    elif a == "scroll": pyautogui.scroll(p.get("notches", 3) * (-1 if p["direction"] == "down" else 1), x=p["x"], y=p["y"])
    elif a == "drag":
        pyautogui.moveTo(p["x1"], p["y1"]); pyautogui.mouseDown(); time.sleep(.1)
        pyautogui.moveTo(p["x2"], p["y2"], duration=.3); time.sleep(.1); pyautogui.mouseUp()
    elif a == "type_text": pyperclip.copy(p["text"]); pyautogui.hotkey("ctrl", "v")
    elif a == "press_key": press(p["key"])
    elif a == "wait": time.sleep(min(float(p.get("seconds", 2)), 10))
    elif a == "launch":
        subprocess.run(["schtasks", "/create", "/tn", "ModalSandboxLaunch", "/tr", p["app"], "/sc", "once", "/st", "00:00", "/it", "/f"], check=True, capture_output=True)
        subprocess.run(["schtasks", "/run", "/tn", "ModalSandboxLaunch"], check=True, capture_output=True)
    else: raise ValueError(a)

def demo():
    subprocess.Popen(["notepad.exe"]); time.sleep(2)
    pyautogui.write("Hello from a Modal Windows Sandbox!", interval=.03); time.sleep(.5)
    pyautogui.hotkey("ctrl", "a"); time.sleep(.5); shot()
    subprocess.run(["taskkill", "/f", "/im", "notepad.exe"], capture_output=True)

if __name__ == "__main__":
    try: import ctypes; ctypes.windll.user32.SetProcessDPIAware()
    except Exception: pass
    cmd = sys.argv[1]
    if cmd == "screenshot": shot()
    elif cmd == "action": act(json.loads(sys.argv[2]))
    elif cmd == "demo": demo()
    else: raise SystemExit("unknown command: " + cmd)
"""

VIEWER_PS1 = r"""Start-Service tvnserver -ErrorAction SilentlyContinue
for ($i = 0; $i -lt 120; $i++) {
  try { $c = New-Object Net.Sockets.TcpClient; $c.Connect('127.0.0.1', 5900); $c.Close(); break } catch { Start-Sleep -Milliseconds 500 }
}
Set-Location C:\
& 'C:\Program Files\Python312\python.exe' -m websockify --web C:\novnc 6080 127.0.0.1:5900
"""

# 注入 noVNC app/ui.js：剪贴板面板增加“本机->沙箱 / 沙箱->本机”按钮
CLIPBOARD_BRIDGE_JS = r"""/* MODAL_CLIPBOARD_BRIDGE_START */
(() => {
  const setup = () => {
    const panel = document.getElementById("noVNC_clipboard");
    if (!panel || document.getElementById("modal_clipboard_bridge")) return;
    const wrap = document.createElement("div");
    wrap.id = "modal_clipboard_bridge"; wrap.style.cssText = "margin-top:8px;display:flex;flex-direction:column;gap:6px;";
    const btn = (label, title) => {
      const b = document.createElement("button"); b.type = "button"; b.textContent = label; b.title = title;
      b.style.cssText = "padding:5px 8px;cursor:pointer;border:1px solid #888;border-radius:4px;background:#2b2b2b;color:#eee;";
      return b;
    };
    const send = btn("\u53d1\u9001\u672c\u673a\u526a\u8d34\u677f", "Read local clipboard and send to sandbox");
    const copy = btn("\u590d\u5236\u8fdc\u7aef\u5230\u672c\u673a", "Copy sandbox clipboard to local clipboard");
    const status = document.createElement("div"); status.style.cssText = "font-size:12px;opacity:0.85;min-height:1.2em;word-break:break-all;";
    const ta = () => document.getElementById("noVNC_clipboard_text");
    send.onclick = async (e) => {
      e.preventDefault(); e.stopPropagation();
      if (!UI.rfb || !UI.connected) return status.textContent = "noVNC not connected";
      if (!navigator.clipboard?.readText) return status.textContent = "clipboard.readText unsupported";
      try {
        const text = await navigator.clipboard.readText();
        if (!text) return status.textContent = "Local clipboard is empty";
        ta().value = text; UI.rfb.clipboardPasteFrom(text);
        status.textContent = "Sent to sandbox (" + text.length + " chars)";
      } catch (err) { status.textContent = "Read failed: " + err.name + " (allow clipboard permission)"; }
    };
    copy.onclick = async (e) => {
      e.preventDefault(); e.stopPropagation();
      const text = ta().value;
      if (!text) return status.textContent = "Sandbox clipboard is empty";
      if (!navigator.clipboard?.writeText) return status.textContent = "clipboard.writeText unsupported";
      try { await navigator.clipboard.writeText(text); status.textContent = "Copied to local clipboard (" + text.length + " chars)"; }
      catch (err) { status.textContent = "Copy failed: " + err.name; }
    };
    [send, copy, status].forEach(n => wrap.appendChild(n)); panel.appendChild(wrap);
  };
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", setup) : setup();
})();
/* MODAL_CLIPBOARD_BRIDGE_END */
"""


def _b64(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


INSTALL_SCRIPT = r"""$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
New-Item -ItemType Directory -Force -Path C:\agent | Out-Null
Invoke-WebRequest -UseBasicParsing 'https://www.tightvnc.com/download/2.8.84/tightvnc-2.8.84-gpl-setup-64bit.msi' -OutFile C:\tightvnc.msi
$p = Start-Process msiexec.exe -Wait -PassThru -ArgumentList '/i C:\tightvnc.msi /qn /norestart ADDLOCAL=Server SET_USEVNCAUTHENTICATION=1 VALUE_OF_USEVNCAUTHENTICATION=1 SET_PASSWORD=1 VALUE_OF_PASSWORD=__VNC_PASSWORD__ SET_VIEWONLY=0 VALUE_OF_VIEWONLY=0 SET_RFBPORT=1 VALUE_OF_RFBPORT=5900'
if ($p.ExitCode -ne 0) { throw "TightVNC install failed: $($p.ExitCode)" }
Set-Service -Name tvnserver -StartupType Automatic -ErrorAction SilentlyContinue
Invoke-WebRequest -UseBasicParsing 'https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe' -OutFile C:\python-installer.exe
$p = Start-Process C:\python-installer.exe -Wait -PassThru -ArgumentList '/quiet InstallAllUsers=1 PrependPath=1 Include_test=0 Include_launcher=0'
if ($p.ExitCode -ne 0) { throw "Python install failed: $($p.ExitCode)" }
& 'C:\Program Files\Python312\python.exe' -m pip install --no-cache-dir --upgrade pip
& 'C:\Program Files\Python312\python.exe' -m pip install --no-cache-dir websockify pillow pyautogui pyperclip
if ($LASTEXITCODE -ne 0) { throw "pip install failed: $LASTEXITCODE" }
Invoke-WebRequest -UseBasicParsing 'https://github.com/novnc/noVNC/archive/refs/tags/v1.6.0.zip' -OutFile C:\novnc.zip
Expand-Archive C:\novnc.zip -DestinationPath C:\novnc-extract -Force
if (Test-Path C:\novnc) { Remove-Item -Recurse -Force C:\novnc }
Move-Item C:\novnc-extract\noVNC-1.6.0 C:\novnc; Remove-Item -Recurse -Force C:\novnc-extract
[IO.File]::WriteAllBytes('C:\agent\desktop.py', [Convert]::FromBase64String('__DESKTOP_B64__'))
[IO.File]::WriteAllBytes('C:\agent\start_viewer.ps1', [Convert]::FromBase64String('__VIEWER_B64__'))
Remove-Item -Force C:\tightvnc.msi, C:\python-installer.exe, C:\novnc.zip
""".replace("__VNC_PASSWORD__", VNC_PASSWORD).replace("__DESKTOP_B64__", _b64(DESKTOP_PY_SOURCE)).replace("__VIEWER_B64__", _b64(VIEWER_PS1))

CLIPBOARD_PATCH_PS = (
    "New-Item -ItemType Directory -Force -Path C:\\agent | Out-Null; "
    "$js = 'C:\\agent\\clipboard_bridge.js'; $ui = 'C:\\novnc\\app\\ui.js'; "
    "[IO.File]::WriteAllBytes($js, [Convert]::FromBase64String('" + _b64(CLIPBOARD_BRIDGE_JS) + "')); "
    "$enc = New-Object System.Text.UTF8Encoding($false); "
    "$b = [IO.File]::ReadAllText($js, $enc); $t = [IO.File]::ReadAllText($ui, $enc); "
    "$i = $t.IndexOf('/* MODAL_CLIPBOARD_BRIDGE_START */'); if ($i -ge 0) { $t = $t.Substring(0, $i) }; "
    "[IO.File]::WriteAllText($ui, $t.TrimEnd() + \"`n`n\" + $b, $enc)"
)


def _exec(sb: modal.Sandbox, *cmd) -> str:
    p = sb.exec(*map(str, cmd), text=True)
    out, err = p.stdout.read(), p.stderr.read()
    if p.wait() != 0: raise RuntimeError(f"{cmd[0]} failed: {err}")
    return out

def _ps(sb: modal.Sandbox, script: str) -> str:
    return _exec(sb, "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script)

def build_image() -> modal.Image:
    print(f"Building {CUSTOM_IMAGE_TAG} (first run only, a few minutes)...", flush=True)
    sb = modal.Sandbox.create(app=app, image=modal.Image.from_name(BASE_IMAGE), memory=8192, timeout=30 * MINUTES)
    try:
        _ps(sb, INSTALL_SCRIPT)
        sb.snapshot_filesystem(ttl=None).publish(CUSTOM_IMAGE_TAG)
    finally:
        sb.terminate()
    print(f"Published {CUSTOM_IMAGE_TAG}.", flush=True)
    return modal.Image.from_name(CUSTOM_IMAGE_TAG)


def start_desktop() -> modal.Sandbox:
    def create(image):
        return modal.Sandbox.create(
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", r"C:\agent\start_viewer.ps1",
            app=app, image=image, memory=8192, timeout=30 * MINUTES,
            readiness_probe=modal.Probe.with_tcp(VIEWER_PORT),
        )
    try:
        sb = create(modal.Image.from_name(CUSTOM_IMAGE_TAG))
    except modal.exception.NotFoundError:
        sb = create(build_image())
    sb.wait_until_ready(timeout=3 * MINUTES)
    # 允许 websockify 通过 loopback 连 TightVNC，并注入剪贴板按钮
    _ps(sb, "New-ItemProperty -Path 'HKLM:\\SOFTWARE\\TightVNC\\Server' -Name 'AllowLoopback' -Value 1 "
            "-PropertyType DWord -Force | Out-Null; Restart-Service tvnserver; Start-Sleep -Milliseconds 800; "
            "Get-Process tvnserver -ErrorAction SilentlyContinue | Where-Object { $_.SessionId -ne 0 } | "
            "Stop-Process -Force -ErrorAction SilentlyContinue; " + CLIPBOARD_PATCH_PS)
    return sb


def live_view(sb: modal.Sandbox) -> str:
    c = sb.create_connect_token(port=VIEWER_PORT)
    return f"{c.url}/vnc.html?autoconnect=1&resize=scale&show_dot=true&_modal_connect_token={c.token}"

def _act(sb: modal.Sandbox, **kw):
    _exec(sb, PYTHON, DESKTOP_PY, "action", json.dumps(kw))

def screenshot(sb: modal.Sandbox) -> bytes:
    return base64.b64decode(_exec(sb, PYTHON, DESKTOP_PY, "screenshot").strip())

def scripted_demo(sb: modal.Sandbox) -> bytes:
    png = base64.b64decode(_exec(sb, PYTHON, DESKTOP_PY, "demo").strip())
    assert png.startswith(b"\x89PNG"), "not a PNG"
    return png


def click(sb, x, y, button="left", count=1): _act(sb, action="click", x=x, y=y, button=button, count=count)
def move(sb, x, y): _act(sb, action="move", x=x, y=y)
def scroll(sb, x, y, direction, notches=3): _act(sb, action="scroll", x=x, y=y, direction=direction, notches=notches)
def drag(sb, x1, y1, x2, y2): _act(sb, action="drag", x1=x1, y1=y1, x2=x2, y2=y2)
def type_text(sb, text): _act(sb, action="type_text", text=text)
def press_key(sb, key): _act(sb, action="press_key", key=key)
def launch(sb, app): _act(sb, action="launch", app=app)
def wait(sb, seconds=2): time.sleep(min(seconds, 10))


MODEL = "deepseek-ai/DeepSeek-V4.1-Flash-1214-Fast"
ENDPOINT_NAME = "example-deepseek-v4-1-flash-1214-fast"
try:
    proxy_token_secret = modal.Secret.from_name("example-proxy-token", required_keys=["MODAL_PROXY_TOKEN_ID", "MODAL_PROXY_TOKEN_SECRET"])
    proxy_token_secret.hydrate()
except modal.exception.NotFoundError:
    proxy_token_secret = None
def create_endpoint_if_missing():
    cmd = [sys.executable, "-m", "modal", "endpoint"]
    eps = json.loads(subprocess.check_output([*cmd, "list", "--json"], text=True))
    if not any(e["name"] == ENDPOINT_NAME for e in eps):
        subprocess.run([*cmd, "create", "--shared", "--name", ENDPOINT_NAME, "--model", MODEL], check=True)
def _token() -> str:
    return f"{os.environ['MODAL_PROXY_TOKEN_ID']}.{os.environ['MODAL_PROXY_TOKEN_SECRET']}"
def wait_for_endpoint() -> str:
    server = modal.Server.from_name(f"ep-{ENDPOINT_NAME}", "Server")
    headers = {"Authorization": f"Bearer {_token()}"}
    deadline = time.monotonic() + 5 * MINUTES
    while time.monotonic() < deadline:
        try:
            if url := server.get_url():
                with urllib.request.urlopen(urllib.request.Request(f"{url}/v1/models", headers=headers), timeout=10):
                    return url
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise PermissionError("The Model API rejected the Proxy Token.")
        except (modal.exception.NotFoundError, urllib.error.URLError):
            pass
        time.sleep(2)
    raise TimeoutError(f"Model API {ENDPOINT_NAME!r} is not ready.")
def ask_model(url: str, system: str, prompt: str, png: bytes) -> dict:
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(png).decode()}},
            ]},
        ],
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(
        f"{url}/v1/chat/completions", data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {_token()}", "Content-Type": "application/json"},
    )
    for delay in (2, 5, 15):
        try:
            with urllib.request.urlopen(req, timeout=3 * MINUTES) as r:
                return json.loads(json.load(r)["choices"][0]["message"]["content"])
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                raise
            time.sleep(delay)
    raise RuntimeError("The model is busy. Try again in a minute.")


ACTIONS: dict[str, Callable] = dict(click=click, move=move, scroll=scroll, drag=drag, type_text=type_text, press_key=press_key, launch=launch, wait=wait)

SYSTEM = f"""You operate a Windows Server desktop to complete a task.
Each turn you get a {WIDTH}x{HEIGHT} screenshot; positions are pixels from the top-left.
Reply with one JSON object only, holding thought, action name and arguments:
{{"thought": "<what you see and will do>", "action": "click", "x": 512, "y": 384}}

Actions:
- click(x, y, button="left", count=1) - click mouse button at a point
- move(x, y) - move mouse without clicking
- scroll(x, y, direction="up"|"down", notches=3) - mouse wheel at a point
- drag(x1, y1, x2, y2) - press left button, move, release
- type_text(text) - type text into focused window
- press_key(key) - press key/shortcut, e.g. enter, esc, ctrl+s
- launch(app) - launch executable, e.g. notepad.exe
- wait(seconds=2) - pause up to 10s
- done(answer) - finish once screenshot shows task complete

Take one action per turn. You only see the current screen and earlier thoughts."""


@app.function(secrets=[proxy_token_secret] if proxy_token_secret else [], timeout=30 * MINUTES)
def run_agent(sandbox_id: str, task: str, max_steps: int = 50) -> str:
    sb = modal.Sandbox.from_id(sandbox_id)
    url = wait_for_endpoint()
    notes: list[str] = []
    for step in range(1, max_steps + 1):
        prompt = f"Task: {task}\n\nYour steps so far:\n" + "\n".join(notes)
        args = ask_model(url, SYSTEM, prompt, screenshot(sb))
        thought, action = args.pop("thought", ""), args.pop("action", None)
        print(f"{step:>2}. {thought}\n    {action}({args})")
        if action == "done":
            return args.get("answer", "")
        try:
            ACTIONS[action](sb, **args)
            result = "ok"
        except Exception as e:
            result = f"error: {e!r}"
        notes.append(f"{step}. {thought} -> {action}({args}): {result}")
        time.sleep(.25)
    return "Ran out of steps."


@app.local_entrypoint()
def main(task: str = "", keep_open: bool = True):
    out_dir = Path("/tmp/computer-use-windows-desktop")
    out_dir.mkdir(exist_ok=True)
    sb = start_desktop()
    try:
        print(f"\nWatch desktop live (VNC password: {VNC_PASSWORD}):\n{live_view(sb)}\n", flush=True)
        (out_dir / "scripted.png").write_bytes(scripted_demo(sb))
        print(f"Typed into Notepad: {out_dir / 'scripted.png'}", flush=True)
        if task:
            if proxy_token_secret is None:
                raise RuntimeError("Secret 'example-proxy-token' is required for --task.")
            create_endpoint_if_missing()
            print(f"\nTask: {task}")
            answer = run_agent.remote(sb.object_id, task)
            (out_dir / "agent.png").write_bytes(screenshot(sb))
            print(f"\nAgent finished: {answer}\nFinal screen: {out_dir / 'agent.png'}")
        if keep_open:
            print("\nSandbox is running. Open the live view link above. Press Ctrl-C to terminate.", flush=True)
            while True:
                time.sleep(60)
    except KeyboardInterrupt:
        pass
    finally:
        sb.terminate()
        print("Sandbox terminated.")
