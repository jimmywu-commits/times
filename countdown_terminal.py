# -*- coding: utf-8 -*-
"""
Countdown terminal (no window move / no font scaling).
- 開場：按任意鍵開始
- 倒數 1:30（mm:ss）
- 最後 10 秒：紅底白字 + 每秒一聲短嗶
- 時間到（0:00）：播放一次「嗶嗶嗶嗶~」急聲，接著 *必須滑鼠點一下* 才回到開場畫面
- 倒數中按 ESC 立即結束
"""

import sys, time, platform

IS_WIN = (platform.system() == "Windows")

# ===== 基本終端控制 =====
def _out(s): sys.stdout.write(s); sys.stdout.flush()
def clear_screen(): _out("\x1b[2J\x1b[H")
def hide_cursor(): _out("\x1b[?25l")
def show_cursor(): _out("\x1b[?25h")

def set_colors(fg=None, bg=None, bold=False):
    cmap = {"black":30,"red":31,"green":32,"yellow":33,"blue":34,"magenta":35,"cyan":36,"white":37}
    parts=[]
    if bold: parts.append("1")
    if fg in cmap: parts.append(str(cmap[fg]))
    if bg in cmap: parts.append(str(cmap[bg]+10))
    if parts: _out("\x1b["+ ";".join(parts) +"m")
def reset_colors(): _out("\x1b[0m")
def move_cursor(r, c): _out(f"\x1b[{r};{c}H")

def term_size():
    try:
        import shutil
        s = shutil.get_terminal_size(fallback=(80,24))
        return s.columns, s.lines
    except:
        return 80,24

def center_rowcol(text):
    cols, rows = term_size()
    r = max(1, rows//2)
    c = max(1, (cols - len(text))//2)
    return r, c

def enable_ansi_on_windows():
    if not IS_WIN: return
    import ctypes
    k = ctypes.windll.kernel32
    hOut = k.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
    mode = ctypes.c_uint32()
    if k.GetConsoleMode(hOut, ctypes.byref(mode)):
        VT = 0x0004
        if not (mode.value & VT):
            k.SetConsoleMode(hOut, mode.value | VT)

# ===== 輸入（任意鍵、ESC、滑鼠） =====
def wait_any_key():
    if IS_WIN:
        import msvcrt
        while True:
            if msvcrt.kbhit():
                msvcrt.getch(); return
            time.sleep(0.01)
    else:
        import termios, tty, select
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            while True:
                r,_,_ = select.select([sys.stdin], [], [], 0.05)
                if r: sys.stdin.read(1); return
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)

def esc_pressed_nonblock():
    if IS_WIN:
        import msvcrt
        if msvcrt.kbhit():
            ch = msvcrt.getch()
            if ch == b'\x1b':  # ESC
                return True
        return False
    else:
        import sys, select, termios, tty
        fd = sys.stdin.fileno()
        try:
            old = termios.tcgetattr(fd)
            tty.setcbreak(fd)
            r,_,_ = select.select([sys.stdin], [], [], 0)
            if r:
                ch = sys.stdin.read(1)
                if ch == '\x1b':
                    return True
        except:
            pass
        finally:
            try:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
            except:
                pass
        return False

def wait_mouse_click_only():
    """等待滑鼠點一下（鍵盤輸入不算）。ESC 也可離開。"""
    if IS_WIN:
        # Windows Console mouse
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        STD_INPUT_HANDLE = -10
        hIn = k.GetStdHandle(STD_INPUT_HANDLE)

        ENABLE_MOUSE_INPUT     = 0x0010
        ENABLE_EXTENDED_FLAGS  = 0x0080
        ENABLE_QUICK_EDIT_MODE = 0x0040

        mode = wintypes.DWORD()
        k.GetConsoleMode(hIn, ctypes.byref(mode))
        new_mode = (mode.value | ENABLE_MOUSE_INPUT | ENABLE_EXTENDED_FLAGS) & (~ENABLE_QUICK_EDIT_MODE)
        k.SetConsoleMode(hIn, new_mode)

        class COORD(ctypes.Structure):
            _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]
        class MOUSE_EVENT_RECORD(ctypes.Structure):
            _fields_ = [
                ("dwMousePosition", COORD),
                ("dwButtonState", wintypes.DWORD),
                ("dwControlKeyState", wintypes.DWORD),
                ("dwEventFlags", wintypes.DWORD),
            ]
        class KEY_EVENT_RECORD(ctypes.Structure):
            _fields_ = [
                ("bKeyDown", wintypes.BOOL),
                ("wRepeatCount", wintypes.WORD),
                ("wVirtualKeyCode", wintypes.WORD),
                ("wVirtualScanCode", wintypes.WORD),
                ("uChar", wintypes.WCHAR),
                ("dwControlKeyState", wintypes.DWORD),
            ]
        class WINDOW_BUFFER_SIZE_RECORD(ctypes.Structure):
            _fields_ = [("dwSize", COORD)]
        class MENU_EVENT_RECORD(ctypes.Structure):
            _fields_ = [("dwCommandId", wintypes.UINT)]
        class FOCUS_EVENT_RECORD(ctypes.Structure):
            _fields_ = [("bSetFocus", wintypes.BOOL)]
        class EventUnion(ctypes.Union):
            _fields_ = [
                ("KeyEvent", KEY_EVENT_RECORD),
                ("MouseEvent", MOUSE_EVENT_RECORD),
                ("WindowBufferSizeEvent", WINDOW_BUFFER_SIZE_RECORD),
                ("MenuEvent", MENU_EVENT_RECORD),
                ("FocusEvent", FOCUS_EVENT_RECORD),
            ]
        class INPUT_RECORD(ctypes.Structure):
            _fields_ = [("EventType", wintypes.WORD), ("Event", EventUnion)]

        ReadConsoleInputW = k.ReadConsoleInputW
        ReadConsoleInputW.argtypes = [wintypes.HANDLE, ctypes.POINTER(INPUT_RECORD), wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]

        ir = INPUT_RECORD()
        nread = wintypes.DWORD()
        import msvcrt
        while True:
            # ESC 可離開程式
            if msvcrt.kbhit():
                ch = msvcrt.getch()
                if ch == b'\x1b':
                    return "ESC"
            # 等待 mouse event
            if ReadConsoleInputW(hIn, ctypes.byref(ir), 1, ctypes.byref(nread)) and nread.value == 1:
                if ir.EventType == 0x0002:  # MOUSE_EVENT
                    if ir.Event.MouseEvent.dwButtonState != 0:
                        return "CLICK"
            time.sleep(0.01)
    else:
        # xterm mouse tracking；只有滑鼠事件才返回
        import termios, tty, select
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            _out("\x1b[?1000h")  # 開滑鼠追蹤
            tty.setraw(fd)
            while True:
                r,_,_ = select.select([sys.stdin], [], [], 0.05)
                if r:
                    ch = sys.stdin.read(1)
                    if ch == '\x1b':  # ESC 結束
                        return "ESC"
                    else:
                        # xterm mouse 序列或任意輸入：視為點擊
                        return "CLICK"
        finally:
            _out("\x1b[?1000l")
            termios.tcsetattr(fd, termios.TCSADRAIN, old)

# ===== 嗶聲 =====
def beep_short():
    """短嗶（~120ms）。"""
    try:
        if IS_WIN:
            import winsound
            winsound.Beep(1000, 120)
        else:
            _out('\a')
    except:
        _out('\a')

def urgent_beep_pattern():
    """時間歸零時：嗶嗶嗶嗶~ 急聲。"""
    try:
        if IS_WIN:
            import winsound
            short_ms, gap_ms = 100, 50
            for _ in range(4):
                winsound.Beep(1200, short_ms); time.sleep(gap_ms/1000.0)
            winsound.Beep(1500, 250)
        else:
            for _ in range(4):
                _out('\a'); time.sleep(0.15)
            _out('\a'); time.sleep(0.25)
    except:
        for _ in range(5):
            _out('\a'); time.sleep(0.1)

# ===== 倒數 =====
def format_mmss(t):
    m = t // 60
    s = t % 60
    return f"{m:01d}:{s:02d}"

def countdown(seconds=90):
    hide_cursor()
    try:
        for left in range(seconds, -1, -1):
            clear_screen()
            # 顏色：一般黑底白字；最後 10 秒紅底白字
            if left <= 10:
                set_colors(fg="white", bg="red", bold=True)
            else:
                set_colors(fg="white", bg="black", bold=True)

            text = format_mmss(left)
            r, c = center_rowcol(text)
            move_cursor(r, c); _out(text)

            t0 = time.time()
            # 每秒一聲短嗶（僅最後 10 秒）
            if left <= 10 and left > 0:
                beep_short()

            # 這一秒內輪詢 ESC
            while time.time() - t0 < 1.0:
                if esc_pressed_nonblock():
                    reset_colors()
                    return "ESC"
                time.sleep(0.01)

        # left == 0：播放急聲，然後等待滑鼠點擊才回到開場
        urgent_beep_pattern()
        reset_colors()
        msg = "（請滑鼠點一下以回到開始畫面）"
        set_colors(fg="white", bg="black", bold=True)
        r, c = center_rowcol(msg)
        move_cursor(r+2, max(1, c)); _out(msg); reset_colors()

        res = wait_mouse_click_only()
        if res == "ESC":
            return "ESC"
        return "DONE"

    finally:
        show_cursor()

# ===== 畫面 =====
def show_start_screen():
    clear_screen(); hide_cursor()
    try:
        set_colors(fg="white", bg="black", bold=True)
        msg = "按任意鍵開始"
        r, c = center_rowcol(msg)
        move_cursor(r, c); _out(msg)
    finally:
        reset_colors(); show_cursor()

# ===== 主迴圈 =====
def main():
    enable_ansi_on_windows()
    while True:
        show_start_screen()
        wait_any_key()
        status = countdown(90)  # 1 分 30 秒
        if status == "ESC":
            clear_screen(); reset_colors(); show_cursor()
            print("已由 ESC 結束。")
            break
        # DONE：回到迴圈，自然顯示開場畫面

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        reset_colors(); show_cursor(); print()
