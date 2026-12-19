# # Build a computer-use agent with a Windows desktop in a Modal Sandbox
#
# 这是 Modal 官方示例 computer_use_linux_desktop.py 的 Windows 版：
# - 沙箱是 Modal Windows Sandbox（Windows Server 2025 microVM）
# - 用 TightVNC + noVNC/websockify 提供可在浏览器打开的实时桌面
# - 用 Python/Pillow/pyautogui 完成截图、点击、输入等操作
# - 可选地接上多模态模型做 computer-use agent
#
# 运行：
#   modal run computer_use_windows_desktop.py
#   modal run computer_use_windows_desktop.py --task "Open Notepad and type hello"
#
# 说明：
# - 第一次运行会用基础 Windows 镜像安装 TightVNC、Python、noVNC 等，
#   然后发布为命名镜像 modal-windows-vnc:v1，之后复用，不再重复安装。
# - 浏览器打开实时桌面时，VNC 密码是 modalvnc（TightVNC 的服务密码）。

import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

import modal

app = modal.App("example-computer-use-windows-desktop")

MINUTES = 60  # seconds

BASE_IMAGE = "modal/base/windows-server:latest"
CUSTOM_IMAGE_TAG = "modal-windows-vnc:v1"
PYTHON = r"C:\Program Files\Python312\python.exe"
DESKTOP_PY = r"C:\agent\desktop.py"
VNC_PASSWORD = "modalvnc"

WIDTH, HEIGHT = 1920, 1080
VIEWER_PORT = 6080
VNC_PORT = 5900

# ---------------------------------------------------------------------------
# 在 Windows 沙箱里执行的辅助脚本（截图、鼠标键盘、启动程序）
# ---------------------------------------------------------------------------

DESKTOP_PY_SOURCE = r"""# -*- coding: utf-8 -*-
import base64
import io
import json
import subprocess
import sys
import time

import pyautogui

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.05


def enable_dpi_awareness():
    try:
        import ctypes

        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def grab():
    from PIL import ImageGrab

    img = ImageGrab.grab()
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def screenshot():
    sys.stdout.write(base64.b64encode(grab()).decode())
    sys.stdout.flush()


KEYS = {
    "return": "enter",
    "escape": "esc",
    "control": "ctrl",
    "cmd": "win",
    "super": "win",
    "win": "win",
    "space": "space",
    "delete": "delete",
    "backspace": "backspace",
    "tab": "tab",
}


def press_key(key):
    parts = [KEYS.get(p.strip().lower(), p.strip().lower()) for p in key.split("+") if p.strip()]
    if len(parts) == 1:
        pyautogui.press(parts[0])
    else:
        pyautogui.hotkey(*parts)


def type_text(text):
    import pyperclip

    pyperclip.copy(text)
    pyautogui.hotkey("ctrl", "v")


def launch(app):
    task = "ModalSandboxLaunch"
    subprocess.run(
        [
            "schtasks", "/create", "/tn", task, "/tr", app,
            "/sc", "once", "/st", "00:00", "/it", "/f",
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(["schtasks", "/run", "/tn", task], check=True, capture_output=True)


def action(payload):
    name = payload.pop("action")
    if name == "click":
        pyautogui.click(
            payload["x"], payload["y"],
            button=payload.get("button", "left"),
            clicks=payload.get("count", 1),
            interval=0.1,
        )
    elif name == "move":
        pyautogui.moveTo(payload["x"], payload["y"])
    elif name == "scroll":
        amount = payload.get("notches", 3)
        if payload["direction"] == "down":
            amount = -amount
        pyautogui.scroll(amount, x=payload["x"], y=payload["y"])
    elif name == "drag":
        pyautogui.moveTo(payload["x1"], payload["y1"])
        pyautogui.mouseDown()
        time.sleep(0.1)
        pyautogui.moveTo(payload["x2"], payload["y2"], duration=0.3)
        time.sleep(0.1)
        pyautogui.mouseUp()
    elif name == "type_text":
        type_text(payload["text"])
    elif name == "press_key":
        press_key(payload["key"])
    elif name == "wait":
        time.sleep(min(float(payload.get("seconds", 2)), 10))
    elif name == "launch":
        launch(payload["app"])
    else:
        raise ValueError("unknown action: " + name)


def demo():
    proc = subprocess.Popen(["notepad.exe"])
    time.sleep(2)
    pyautogui.write("Hello from a Modal Windows Sandbox!", interval=0.03)
    time.sleep(0.5)
    pyautogui.hotkey("ctrl", "a")
    time.sleep(0.5)
    data = grab()
    subprocess.run(["taskkill", "/f", "/im", "notepad.exe"], capture_output=True)
    try:
        proc.wait(timeout=5)
    except Exception:
        pass
    sys.stdout.write(base64.b64encode(data).decode())
    sys.stdout.flush()


def main():
    enable_dpi_awareness()
    cmd = sys.argv[1]
    if cmd == "screenshot":
        screenshot()
    elif cmd == "action":
        action(json.loads(sys.argv[2]))
    elif cmd == "demo":
        demo()
    else:
        raise SystemExit("unknown command: " + cmd)


if __name__ == "__main__":
    main()
"""

VIEWER_PS1 = r"""$ErrorActionPreference = 'Continue'
Start-Service tvnserver -ErrorAction SilentlyContinue
$ready = $false
for ($i = 0; $i -lt 120; $i++) {
    try {
        $c = New-Object Net.Sockets.TcpClient
        $c.Connect('127.0.0.1', 5900)
        $c.Close()
        $ready = $true
        break
    } catch {
        Start-Sleep -Milliseconds 500
    }
}
Set-Location C:\
& 'C:\Program Files\Python312\python.exe' -m websockify --web C:\novnc 6080 127.0.0.1:5900
"""


CLIPBOARD_BRIDGE_JS = r"""/* MODAL_CLIPBOARD_BRIDGE_START */
function modalSetupClipboardBridge() {
    const panel = document.getElementById("noVNC_clipboard");
    if (!panel || document.getElementById("modal_clipboard_bridge")) {
        return;
    }
    const wrap = document.createElement("div");
    wrap.id = "modal_clipboard_bridge";
    wrap.style.cssText = "margin-top:8px;display:flex;flex-direction:column;gap:6px;";
    const btnStyle = "padding:5px 8px;cursor:pointer;border:1px solid #888;border-radius:4px;background:#2b2b2b;color:#eee;";
    const sendBtn = document.createElement("button");
    sendBtn.type = "button";
    sendBtn.textContent = "\u53d1\u9001\u672c\u673a\u526a\u8d34\u677f";
    sendBtn.title = "Read local clipboard and send to sandbox";
    sendBtn.style.cssText = btnStyle;
    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.textContent = "\u590d\u5236\u8fdc\u7aef\u5230\u672c\u673a";
    copyBtn.title = "Copy sandbox clipboard to local clipboard";
    copyBtn.style.cssText = btnStyle;
    const status = document.createElement("div");
    status.style.cssText = "font-size:12px;opacity:0.85;min-height:1.2em;word-break:break-all;";

    sendBtn.addEventListener("click", async (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        if (!UI.rfb || !UI.connected) {
            status.textContent = "noVNC not connected";
            return;
        }
        if (!navigator.clipboard || !navigator.clipboard.readText) {
            status.textContent = "Browser does not support clipboard.readText (requires HTTPS)";
            return;
        }
        try {
            const text = await navigator.clipboard.readText();
            if (!text) {
                status.textContent = "Local clipboard is empty";
                return;
            }
            document.getElementById("noVNC_clipboard_text").value = text;
            UI.rfb.clipboardPasteFrom(text);
            status.textContent = "Sent to sandbox (" + text.length + " chars)";
        } catch (err) {
            status.textContent = "Read failed: " + err.name + " (allow clipboard permission)";
        }
    });

    copyBtn.addEventListener("click", async (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        const text = document.getElementById("noVNC_clipboard_text").value;
        if (!text) {
            status.textContent = "Sandbox clipboard is empty (copy in sandbox first)";
            return;
        }
        if (!navigator.clipboard || !navigator.clipboard.writeText) {
            status.textContent = "Browser does not support clipboard.writeText";
            return;
        }
        try {
            await navigator.clipboard.writeText(text);
            status.textContent = "Copied to local clipboard (" + text.length + " chars)";
        } catch (err) {
            status.textContent = "Copy failed: " + err.name;
        }
    });

    wrap.appendChild(sendBtn);
    wrap.appendChild(copyBtn);
    wrap.appendChild(status);
    panel.appendChild(wrap);
}
if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", modalSetupClipboardBridge);
} else {
    modalSetupClipboardBridge();
}
/* MODAL_CLIPBOARD_BRIDGE_END */"""


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


INSTALL_SCRIPT = r"""$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
New-Item -ItemType Directory -Force -Path C:\agent | Out-Null

# --- TightVNC Server (VNC on port 5900) ---
Invoke-WebRequest -UseBasicParsing 'https://www.tightvnc.com/download/2.8.84/tightvnc-2.8.84-gpl-setup-64bit.msi' -OutFile C:\tightvnc.msi
$p = Start-Process msiexec.exe -Wait -PassThru -ArgumentList '/i C:\tightvnc.msi /qn /norestart ADDLOCAL=Server SET_USEVNCAUTHENTICATION=1 VALUE_OF_USEVNCAUTHENTICATION=1 SET_PASSWORD=1 VALUE_OF_PASSWORD=__VNC_PASSWORD__ SET_VIEWONLY=0 VALUE_OF_VIEWONLY=0 SET_RFBPORT=1 VALUE_OF_RFBPORT=5900'
if ($p.ExitCode -ne 0) { throw "TightVNC install failed: $($p.ExitCode)" }
Set-Service -Name tvnserver -StartupType Automatic -ErrorAction SilentlyContinue
New-ItemProperty -Path 'HKLM:\SOFTWARE\TightVNC\Server' -Name 'AllowLoopback' -Value 1 -PropertyType DWord -Force | Out-Null

# --- Python 3.12 ---
Invoke-WebRequest -UseBasicParsing 'https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe' -OutFile C:\python-installer.exe
$p = Start-Process C:\python-installer.exe -Wait -PassThru -ArgumentList '/quiet InstallAllUsers=1 PrependPath=1 Include_test=0 Include_launcher=0'
if ($p.ExitCode -ne 0) { throw "Python install failed: $($p.ExitCode)" }
& 'C:\Program Files\Python312\python.exe' -m pip install --no-cache-dir --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed: $LASTEXITCODE" }
& 'C:\Program Files\Python312\python.exe' -m pip install --no-cache-dir websockify pillow pyautogui pyperclip
if ($LASTEXITCODE -ne 0) { throw "pip install failed: $LASTEXITCODE" }

# --- noVNC static web client ---
Invoke-WebRequest -UseBasicParsing 'https://github.com/novnc/noVNC/archive/refs/tags/v1.6.0.zip' -OutFile C:\novnc.zip
Expand-Archive C:\novnc.zip -DestinationPath C:\novnc-extract -Force
if (Test-Path C:\novnc) { Remove-Item -Recurse -Force C:\novnc }
Move-Item C:\novnc-extract\noVNC-1.6.0 C:\novnc
Remove-Item -Recurse -Force C:\novnc-extract

# --- helper scripts ---
[IO.File]::WriteAllBytes('C:\agent\desktop.py', [Convert]::FromBase64String('__DESKTOP_B64__'))
[IO.File]::WriteAllBytes('C:\agent\start_viewer.ps1', [Convert]::FromBase64String('__VIEWER_B64__'))
[IO.File]::WriteAllBytes('C:\agent\clipboard_bridge.js', [Convert]::FromBase64String('__CLIPBOARD_B64__'))
$uiPath = 'C:\novnc\app\ui.js'
if ((Get-Content -Raw -Path $uiPath) -notmatch 'MODAL_CLIPBOARD_BRIDGE_START') { Add-Content -Path $uiPath -Value (Get-Content -Raw -Path 'C:\agent\clipboard_bridge.js') -Encoding UTF8 }

# --- cleanup installers ---
Remove-Item -Force C:\tightvnc.msi, C:\python-installer.exe, C:\novnc.zip
"""
INSTALL_SCRIPT = (
    INSTALL_SCRIPT.replace("__VNC_PASSWORD__", VNC_PASSWORD)
    .replace("__DESKTOP_B64__", _b64(DESKTOP_PY_SOURCE))
    .replace("__VIEWER_B64__", _b64(VIEWER_PS1))
    .replace("__CLIPBOARD_B64__", _b64(CLIPBOARD_BRIDGE_JS))
)

CLIPBOARD_PATCH_PS = (
    "New-Item -ItemType Directory -Force -Path C:\\agent | Out-Null; "
    "[IO.File]::WriteAllBytes('C:\\agent\\clipboard_bridge.js', [Convert]::FromBase64String('"
    + _b64(CLIPBOARD_BRIDGE_JS)
    + "')); $uiPath = 'C:\\novnc\\app\\ui.js'; "
    "if ((Get-Content -Raw -Path $uiPath) -notmatch 'MODAL_CLIPBOARD_BRIDGE_START') "
    "{ Add-Content -Path $uiPath -Value (Get-Content -Raw -Path 'C:\\agent\\clipboard_bridge.js') -Encoding UTF8 }"
)


def build_image() -> modal.Image:
    """一次性构建带 TightVNC + Python + noVNC 的 Windows 命名镜像。"""
    print(f"Building Windows desktop image {CUSTOM_IMAGE_TAG} (first run only, takes a few minutes)...", flush=True)
    base = modal.Image.from_name(BASE_IMAGE)
    sandbox = modal.Sandbox.create(
        app=app,
        image=base,
        memory=8192,
        timeout=30 * MINUTES,
    )
    try:
        process = sandbox.exec(
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-Command", INSTALL_SCRIPT,
            text=True,
        )
        code = process.wait()
        if code != 0:
            raise RuntimeError(f"image build failed with exit code {code}: {process.stderr.read()}")
        snapshot = sandbox.snapshot_filesystem(ttl=None)
        snapshot.publish(CUSTOM_IMAGE_TAG)
    finally:
        sandbox.terminate()
    print(f"Published image {CUSTOM_IMAGE_TAG}.", flush=True)
    return modal.Image.from_name(CUSTOM_IMAGE_TAG)


def _create_desktop_sandbox(image: modal.Image) -> modal.Sandbox:
    return modal.Sandbox.create(
        "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
        "-File", r"C:\agent\start_viewer.ps1",
        app=app,
        image=image,
        memory=8192,
        timeout=30 * MINUTES,
        readiness_probe=modal.Probe.with_tcp(VIEWER_PORT),
    )


def start_desktop() -> modal.Sandbox:
    """启动 Windows 桌面沙箱，入口脚本启动 TightVNC 与 noVNC/websockify。"""
    try:
        sandbox = _create_desktop_sandbox(modal.Image.from_name(CUSTOM_IMAGE_TAG))
    except modal.exception.NotFoundError:
        # 命名镜像还不存在：先构建一次
        sandbox = _create_desktop_sandbox(build_image())
    sandbox.wait_until_ready(timeout=3 * MINUTES)
    # noVNC/websockify 通过 127.0.0.1 连接 TightVNC，需要允许 loopback
    run(
        sandbox,
        "powershell", "-NoProfile", "-Command",
        "New-ItemProperty -Path 'HKLM:\\SOFTWARE\\TightVNC\\Server' -Name 'AllowLoopback' "
        "-Value 1 -PropertyType DWord -Force | Out-Null; Restart-Service tvnserver; "
        + CLIPBOARD_PATCH_PS,
    )
    return sandbox


def live_view(sandbox: modal.Sandbox) -> str:
    credentials = sandbox.create_connect_token(port=VIEWER_PORT)
    return (
        f"{credentials.url}/vnc.html?autoconnect=1&resize=scale&show_dot=true"
        f"&_modal_connect_token={credentials.token}"
    )


# ---------------------------------------------------------------------------
# 通过 Sandbox.exec 控制 Windows 桌面
# ---------------------------------------------------------------------------

def run(sandbox: modal.Sandbox, *command) -> str:
    process = sandbox.exec(*map(str, command), text=True)
    output = process.stdout.read()
    error = process.stderr.read()
    if process.wait() != 0:
        raise RuntimeError(f"{command[0]} failed: {error}")
    return output


def _action(sandbox: modal.Sandbox, payload: dict) -> None:
    run(sandbox, PYTHON, DESKTOP_PY, "action", json.dumps(payload))


def screenshot(sandbox: modal.Sandbox) -> bytes:
    """The screen as PNG bytes."""
    process = sandbox.exec(PYTHON, DESKTOP_PY, "screenshot", text=True)
    output = process.stdout.read()
    error = process.stderr.read()
    if process.wait() != 0:
        raise RuntimeError(f"screenshot failed: {error}")
    return base64.b64decode(output.strip())


def click(sandbox: modal.Sandbox, x: int, y: int, button: str = "left", count: int = 1):
    """Click the left, middle or right mouse button at a point. count=2 double-clicks."""
    _action(sandbox, {"action": "click", "x": x, "y": y, "button": button, "count": count})


def move(sandbox: modal.Sandbox, x: int, y: int):
    """Move the mouse to a point without clicking, to hover over it."""
    _action(sandbox, {"action": "move", "x": x, "y": y})


def scroll(sandbox: modal.Sandbox, x: int, y: int, direction: str, notches: int = 3):
    """Turn the mouse wheel "up" or "down" at a point, a number of notches."""
    _action(sandbox, {"action": "scroll", "x": x, "y": y, "direction": direction, "notches": notches})


def drag(sandbox: modal.Sandbox, x1: int, y1: int, x2: int, y2: int):
    """Press the left mouse button at one point, move to another, and release."""
    _action(sandbox, {"action": "drag", "x1": x1, "y1": y1, "x2": x2, "y2": y2})


def type_text(sandbox: modal.Sandbox, text: str):
    """Type text into the window that has keyboard focus."""
    _action(sandbox, {"action": "type_text", "text": text})


def press_key(sandbox: modal.Sandbox, key: str):
    """Press a key or shortcut by pyautogui name, like enter, esc or ctrl+s."""
    _action(sandbox, {"action": "press_key", "key": key})


def launch(sandbox: modal.Sandbox, app: str):
    """Launch an executable on the Windows desktop (e.g. notepad.exe)."""
    _action(sandbox, {"action": "launch", "app": app})


def wait(sandbox: modal.Sandbox, seconds: float = 2):
    """Do nothing for up to ten seconds, while something loads."""
    time.sleep(min(seconds, 10))


def scripted_demo(sandbox: modal.Sandbox) -> bytes:
    """打开记事本、输入文字并截图，然后关闭记事本。"""
    process = sandbox.exec(PYTHON, DESKTOP_PY, "demo", text=True)
    output = process.stdout.read()
    error = process.stderr.read()
    if process.wait() != 0:
        raise RuntimeError(f"scripted demo failed: {error}")
    png = base64.b64decode(output.strip())
    assert png.startswith(b"\x89PNG"), "the screenshot is not a PNG"
    return png


# ---------------------------------------------------------------------------
# 可选的 computer-use agent（与原 Linux 示例相同的 Model API 用法）
# ---------------------------------------------------------------------------

MODEL = "deepseek-ai/DeepSeek-V4.1-Flash-1214-Fast"
ENDPOINT_NAME = "example-deepseek-v4-1-flash-1214-fast"


def create_endpoint_if_missing():
    command = [sys.executable, "-m", "modal", "endpoint"]
    endpoints = json.loads(
        subprocess.check_output([*command, "list", "--json"], text=True)
    )
    if not any(endpoint["name"] == ENDPOINT_NAME for endpoint in endpoints):
        subprocess.run(
            [*command, "create", "--shared", "--name", ENDPOINT_NAME, "--model", MODEL],
            check=True,
        )


try:
    proxy_token_secret = modal.Secret.from_name(
        "example-proxy-token",
        required_keys=["MODAL_PROXY_TOKEN_ID", "MODAL_PROXY_TOKEN_SECRET"],
    )
    proxy_token_secret.hydrate()
except modal.exception.NotFoundError:
    # 只做桌面/实时查看时不需要 Model API 的 Secret
    proxy_token_secret = None


def proxy_token() -> str:
    return (
        f"{os.environ['MODAL_PROXY_TOKEN_ID']}.{os.environ['MODAL_PROXY_TOKEN_SECRET']}"
    )


def wait_for_endpoint() -> str:
    server = modal.Server.from_name(f"ep-{ENDPOINT_NAME}", "Server")
    headers = {"Authorization": f"Bearer {proxy_token()}"}
    deadline = time.monotonic() + 5 * MINUTES
    while time.monotonic() < deadline:
        try:
            if url := server.get_url():
                request = urllib.request.Request(f"{url}/v1/models", headers=headers)
                with urllib.request.urlopen(request, timeout=10):
                    return url
        except urllib.error.HTTPError as error:
            if error.code in (401, 403):
                raise PermissionError("The Model API rejected the Proxy Token.")
        except (modal.exception.NotFoundError, urllib.error.URLError):
            pass
        time.sleep(2)
    raise TimeoutError(f"Model API {ENDPOINT_NAME!r} is not ready.")


def ask_model(url: str, system: str, prompt: str, png: bytes) -> dict:
    image_url = "data:image/png;base64," + base64.b64encode(png).decode()
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": image_url}},
                ],
            },
        ],
        "response_format": {"type": "json_object"},
    }
    request = urllib.request.Request(
        f"{url}/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {proxy_token()}",
            "Content-Type": "application/json",
        },
    )
    for delay in (2, 5, 15):
        try:
            with urllib.request.urlopen(request, timeout=3 * MINUTES) as response:
                reply = json.load(response)
            return json.loads(reply["choices"][0]["message"]["content"])
        except urllib.error.HTTPError as error:
            if error.code not in (429, 503):
                raise
            time.sleep(delay)
    raise RuntimeError("The model is busy. Try again in a minute.")


ACTIONS: dict[str, Callable] = {
    "click": click,
    "move": move,
    "scroll": scroll,
    "drag": drag,
    "type_text": type_text,
    "press_key": press_key,
    "launch": launch,
    "wait": wait,
}

SYSTEM = f"""You operate a Windows Server desktop to complete a task.
Each turn you get a screenshot of the screen, which is {WIDTH}x{HEIGHT} pixels.
Give positions in pixels from the top-left corner of the screenshot.

Reply with one JSON object and nothing else, holding your thought,
the name of one action, and that action's arguments:
{{"thought": "<what you see and what you will do next>", "action": "click", "x": 512, "y": 384}}

Actions:
- click(x: int, y: int, button: str = "left", count: int = 1) - {click.__doc__}
- move(x: int, y: int) - {move.__doc__}
- scroll(x: int, y: int, direction: str, notches: int = 3) - {scroll.__doc__}
- drag(x1: int, y1: int, x2: int, y2: int) - {drag.__doc__}
- type_text(text: str) - {type_text.__doc__}
- press_key(key: str) - {press_key.__doc__}
- launch(app: str) - {launch.__doc__}
- wait(seconds: float = 2) - {wait.__doc__}
- done(answer: str) - Finish, once the screenshot shows the task is complete.

Take one action per turn. You only see the current screen and your earlier thoughts."""


@app.function(
    secrets=[proxy_token_secret] if proxy_token_secret else [],
    timeout=30 * MINUTES,
)
def run_agent(sandbox_id: str, task: str, max_steps: int = 50) -> str:
    sandbox = modal.Sandbox.from_id(sandbox_id)
    url = wait_for_endpoint()
    notes: list[str] = []
    for step in range(1, max_steps + 1):
        prompt = f"Task: {task}\n\nYour steps so far:\n" + "\n".join(notes)
        arguments = ask_model(url, SYSTEM, prompt, screenshot(sandbox))
        thought, action = arguments.pop("thought", ""), arguments.pop("action", None)
        print(f"{step:>2}. {thought}\n    {action}({arguments})")

        if action == "done":
            return arguments.get("answer", "")
        try:
            ACTIONS[action](sandbox, **arguments)
            result = "ok"
        except Exception as error:
            result = f"error: {error!r}"
        notes.append(f"{step}. {thought} -> {action}({arguments}): {result}")
        time.sleep(0.25)
    return "Ran out of steps."


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

@app.local_entrypoint()
def main(task: str = "", keep_open: bool = True):
    output_dir = Path("/tmp/computer-use-windows-desktop")
    output_dir.mkdir(exist_ok=True)

    sandbox = start_desktop()
    try:
        print(f"\nWatch the desktop live (VNC password: {VNC_PASSWORD}):\n{live_view(sandbox)}\n", flush=True)

        (output_dir / "scripted.png").write_bytes(scripted_demo(sandbox))
        print(f"Typed into Notepad: {output_dir / 'scripted.png'}", flush=True)

        if task:
            if proxy_token_secret is None:
                raise RuntimeError(
                    "Secret 'example-proxy-token' is required for --task. "
                    "Create it with: modal secret create example-proxy-token "
                    "MODAL_PROXY_TOKEN_ID=... MODAL_PROXY_TOKEN_SECRET=..."
                )
            create_endpoint_if_missing()
            print(f"\nTask: {task}")
            answer = run_agent.remote(sandbox.object_id, task)
            (output_dir / "agent.png").write_bytes(screenshot(sandbox))
            print(f"\nAgent finished: {answer}\nFinal screen: {output_dir / 'agent.png'}")

        if keep_open:
            print("\nSandbox is running. Open the live view link above. Press Ctrl-C to terminate.", flush=True)
            while True:
                time.sleep(60)
    except KeyboardInterrupt:
        pass
    finally:
        sandbox.terminate()
        print("Sandbox terminated.")
