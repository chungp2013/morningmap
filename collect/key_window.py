"""Small window on your desktop: paste the Anthropic API key once (shown as dots), press Run.

    pyw collect/key_window.py

The first key you paste is saved in Windows Credential Manager (keystore.py), so later runs
only need Run. It is never written to a file or shown to Claude.
Run makes the Claude notes for one day (a few cents from your API credits) and shows the cost.
"""
import os, pathlib, subprocess, sys, threading, tkinter as tk
import keystore

HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE.parent / "data"

root = tk.Tk()
root.title("Anthropic API key · 이 PC의 모든 프로젝트용")
root.geometry("560x290")
root.attributes("-topmost", True)
root.after(1500, lambda: root.attributes("-topmost", False))

saved = keystore.load() is not None
head = tk.Label(root, font=("Malgun Gothic", 11),
                text="✅ 저장된 키 있음 · Run만 누르세요 (바꿀 때만 새 키 붙여넣기)" if saved
                else "Anthropic API key 붙여넣기 (Ctrl+V 또는 우클릭 → 붙여넣기) · 한 번만 넣으면 저장돼요")
head.pack(pady=(18, 6))
key = tk.Entry(root, show="•", width=52, font=("Consolas", 11))
key.pack(padx=18)
key.focus_set()

menu = tk.Menu(root, tearoff=0)
menu.add_command(label="붙여넣기", command=lambda: key.event_generate("<<Paste>>"))
key.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))

status = tk.Label(root, text="", font=("Malgun Gothic", 10), wraplength=480, justify="left")
btn = tk.Button(root, text="Run", width=14, font=("Malgun Gothic", 11, "bold"))
btn.pack(pady=12)
status.pack(padx=18)


def work(k):
    env = {**os.environ, "ANTHROPIC_API_KEY": k, "PYTHONIOENCODING": "utf-8"}
    py = pathlib.Path(sys.executable).with_name("python.exe")
    r = subprocess.run([str(py), str(HERE / "notes_ai.py"), str(DATA / "brief-2026-12-19.json"), str(DATA / "notes-test.json")],
                       capture_output=True, text=True, encoding="utf-8", env=env,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    out = (r.stdout or "").strip().splitlines()
    line = out[-1] if out else (r.stderr or "no output").strip().splitlines()[-1]
    (DATA / "notes-test.log").write_text(line + "\n", encoding="utf-8")
    ok = line.startswith("mode=ai")
    root.after(0, lambda: (status.config(text=("✅ 성공\n" if ok else "⚠️ 실패 (기본 문장으로 대체됨)\n") + line,
                                         fg="#2b8a3e" if ok else "#c92a2a"),
                           btn.config(state="normal", text="Run again")))


def run(_=None):
    k = key.get().strip()
    if not k:
        k = keystore.load() or ""
        if not k:
            status.config(text="저장된 키가 없어요. 키를 붙여넣어 주세요.", fg="#c92a2a"); return
    elif not k.startswith("sk-ant-"):
        status.config(text="키는 sk-ant- 로 시작해야 해요. 다시 붙여넣어 주세요.", fg="#c92a2a"); return
    else:
        keystore.save(k)
        head.config(text="✅ 키 저장됨 · 다음부터는 Run만 누르세요")
    key.delete(0, "end")
    btn.config(state="disabled", text="Running…")
    status.config(text="Claude가 조사하고 쓰는 중… 1~3분 걸려요. 이 창을 닫지 마세요.", fg="#495057")
    threading.Thread(target=work, args=(k,), daemon=True).start()


def copy_key(target=keystore.TARGET, name="ANTHROPIC_API_KEY"):
    """Put a saved key on the clipboard for pasting into GitHub Secrets; wiped after 60 s."""
    k = keystore.load(target)
    if not k:
        status.config(text="저장된 키가 없어요.", fg="#c92a2a"); return
    root.clipboard_clear(); root.clipboard_append(k)
    status.config(text=f"📋 복사됨 · GitHub Secret 이름 {name} 의 값 칸에 Ctrl+V 하세요 (60초 뒤 지워져요)", fg="#2b8a3e")
    def wipe():
        try:
            if root.clipboard_get() == k: root.clipboard_clear(); root.clipboard_append(" ")
        except tk.TclError: pass
        status.config(text="클립보드에서 키를 지웠어요.", fg="#495057")
    root.after(60000, wipe)


row = tk.Frame(root); row.pack(pady=(0, 6), before=status)
tk.Button(row, text="API 키 복사 (GitHub용)", font=("Malgun Gothic", 10), command=copy_key).pack(side="left", padx=4)
tk.Button(row, text="알림 키 복사 (GitHub용)", font=("Malgun Gothic", 10),
          command=lambda: copy_key("MorningMap/VAPIDPrivateKey", "VAPID_PRIVATE_KEY")).pack(side="left", padx=4)
btn.config(command=run)
key.bind("<Return>", run)
root.mainloop()
