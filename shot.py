import ctypes, os, sys, time, io, winreg, winsound, threading
from ctypes import wintypes
import tkinter as tk
from tkinter import filedialog
from PIL import ImageGrab, ImageTk

ctypes.windll.shcore.SetProcessDpiAwareness(2)
u = ctypes.windll.user32
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
mutex = k32.CreateMutexW(None, False, "IsakScreenShot")
if ctypes.get_last_error() == 183:
    sys.exit()

k32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
k32.GlobalAlloc.restype = k32.GlobalLock.restype = ctypes.c_void_p
k32.GlobalLock.argtypes = k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
u.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]

if getattr(sys, "frozen", False):
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
    winreg.SetValueEx(key, "ScreenShot", 0, winreg.REG_SZ, f'"{sys.executable}"')

root = tk.Tk()
root.withdraw()
overlay = None
keys = []

def copy(img):
    b = io.BytesIO()
    img.save(b, "BMP")
    data = b.getvalue()[14:]
    mem = k32.GlobalAlloc(2, len(data))
    ctypes.memmove(k32.GlobalLock(mem), data, len(data))
    k32.GlobalUnlock(mem)
    u.OpenClipboard(root.winfo_id())
    u.EmptyClipboard()
    u.SetClipboardData(8, mem)
    u.CloseClipboard()

def shot(x, y, w, h):
    from PIL import ImageDraw
    img = ImageGrab.grab((x, y, x + w, y + h), all_screens=True)
    win = tk.Toplevel(root)
    win.title("Screenshot")
    win.attributes("-topmost", True)
    size = (root.winfo_screenwidth() * 2 // 3, root.winfo_screenheight() * 2 // 3)
    tool = tk.StringVar(win, "Pen")
    hist, pts = [], []

    def save():
        f = filedialog.asksaveasfilename(
            parent=win, initialdir=os.path.join(os.path.expanduser("~"), "Pictures"),
            initialfile=time.strftime("shot_%Y-%m-%d_%H-%M-%S.png"),
            defaultextension=".png", filetypes=[("PNG", "*.png"), ("JPG", "*.jpg")])
        if f:
            img.save(f)

    def show():
        v = img.copy()
        v.thumbnail(size)
        c.pic = ImageTk.PhotoImage(v)
        c.config(width=v.width, height=v.height)
        c.delete("all")
        c.create_image(0, 0, anchor="nw", image=c.pic)
        cp.config(text="Copy")

    def undo(e=None):
        if hist:
            img.paste(hist.pop())
            show()

    def press(e):
        pts[:] = [(e.x, e.y)]

    def drag(e):
        if tool.get() != "Pen":
            del pts[1:]
        pts.append((e.x, e.y))
        c.delete("tmp")
        if tool.get() == "Box":
            c.create_rectangle(*pts[0], *pts[-1], outline="red", width=3, tags="tmp")
        else:
            c.create_line(pts, fill="red", width=3, tags="tmp")

    def release(e):
        if len(pts) < 2:
            return
        hist.append(img.copy())
        k = img.width / c.pic.width()
        big = [(px * k, py * k) for px, py in pts]
        d, lw = ImageDraw.Draw(img), max(3, round(3 * k))
        if tool.get() == "Box":
            xs, ys = zip(big[0], big[-1])
            d.rectangle((min(xs), min(ys), max(xs), max(ys)), outline="red", width=lw)
        else:
            d.line(big, fill="red", width=lw, joint="curve")
        show()

    bar = tk.Frame(win)
    bar.pack(pady=5)
    for t in ("Pen", "Line", "Box"):
        tk.Radiobutton(bar, text=t, value=t, variable=tool,
                       indicatoron=False, width=6).pack(side="left")
    tk.Button(bar, text="Undo", command=undo).pack(side="left", padx=5)
    tk.Button(bar, text="Save As", command=save).pack(side="left")
    cp = tk.Button(bar, text="Copy")
    cp.config(command=lambda: (copy(img), cp.config(text="Copied")))
    cp.pack(side="left", padx=5)

    c = tk.Canvas(win, highlightthickness=0, cursor="pencil")
    c.pack()
    c.bind("<ButtonPress-1>", press)
    c.bind("<B1-Motion>", drag)
    c.bind("<ButtonRelease-1>", release)
    win.bind("<Control-z>", undo)
    show()
    win.focus_force()

def select():
    global overlay
    if overlay and overlay.winfo_exists():
        return overlay.destroy()
    overlay = top = tk.Toplevel(root)
    X, Y, W, H = (u.GetSystemMetrics(i) for i in (76, 77, 78, 79))
    top.overrideredirect(True)
    top.geometry(f"{W}x{H}+{X}+{Y}")
    top.attributes("-alpha", 0.4, "-topmost", True)
    c = tk.Canvas(top, bg="gray", cursor="cross", highlightthickness=0)
    c.pack(fill="both", expand=True)
    s = {}

    def press(e):
        s.update(x=e.x_root, y=e.y_root, cx=e.x, cy=e.y,
                 box=c.create_rectangle(e.x, e.y, e.x, e.y, outline="red", width=4))

    def drag(e):
        c.coords(s["box"], s["cx"], s["cy"], e.x, e.y)

    def release(e):
        x, y = min(s["x"], e.x_root), min(s["y"], e.y_root)
        w, h = abs(e.x_root - s["x"]), abs(e.y_root - s["y"])
        top.destroy()
        if w > 5 and h > 5:
            root.after(200, shot, x, y, w, h)

    c.bind("<ButtonPress-1>", press)
    c.bind("<B1-Motion>", drag)
    c.bind("<ButtonRelease-1>", release)
    c.bind("<Button-3>", lambda e: top.destroy())
    top.bind("<Escape>", lambda e: top.destroy())
    top.focus_force()

def listen():
    if not u.RegisterHotKey(None, 1, 0x4002, 0x37):      # Ctrl+7
        u.MessageBoxW(0, "Ctrl+7 is in use. Close old ScreenRec, then open again.", "ScreenShot", 0)
        os._exit(1)
    u.RegisterHotKey(None, 2, 0x4006, 0x37)              # Ctrl+Shift+7
    msg = wintypes.MSG()
    while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == 0x0312:
            keys.append(msg.wParam)

def poll():
    root.after(50, poll)
    if not keys:
        return
    if keys.pop(0) == 2:
        winsound.Beep(300, 500)
        root.destroy()
    else:
        select()

threading.Thread(target=listen, daemon=True).start()
poll()
root.mainloop()
