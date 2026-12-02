# Small always-on-top window shown while utilities.wait() is running, letting
# the user trigger actions (e.g. switching accounts) instead of just waiting.
#
# Everything runs on the main thread: wait() calls panel.update() in its loop
# instead of sleeping, and button clicks only queue an action. The action is
# run from wait() (via run_pending) so pyautogui/go() aren't called from
# inside a Tk callback.
import json
import os
import time
import tkinter as tk
from tkinter import ttk
from utilities import BASE_DIR

# Remembers where the user last left the panel, across waits and runs
POSITION_FILE = os.path.join(BASE_DIR, 'control_panel.json')


def _load_position():
    try:
        with open(POSITION_FILE) as f:
            data = json.load(f)
        return int(data['x']), int(data['y'])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _save_position(x, y):
    try:
        with open(POSITION_FILE, 'w') as f:
            json.dump({'x': x, 'y': y}, f)
    except OSError as e:
        print(f"Control panel: couldn't save position: {e}")

_active = False  # guards against a nested panel (an action can call wait())


class ControlPanel:
    def __init__(self, minutes):
        self.pending = None
        self.closed = False
        self.root = tk.Tk()
        self.root.title("Clash control")
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._close)

        # Wait progress / queued action stays above the tabs so it's always visible
        self.status = tk.Label(self.root, text=f"Waiting {minutes} minutes", anchor="w")
        self.status.pack(fill="x", padx=8, pady=(8, 4))

        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=4, pady=(0, 4))
        main = tk.Frame(notebook)
        notebook.add(main, text="Main")
        location_tab = tk.Frame(notebook)
        notebook.add(location_tab, text="Location")
        self._build_location_tab(location_tab)

        top = tk.Frame(main)
        top.pack(fill="x", padx=8, pady=(4, 0))
        self.account_label = tk.Label(top, text="", anchor="w")
        self.account_label.pack(side="left", fill="x", expand=True)
        from logic_nav import detect_loc
        tk.Button(top, text="Location", command=lambda: self._queue(detect_loc, "Detect location")
                  ).pack(side="right")

        # Status (same lines as status_by_next_build); monospace keeps the columns aligned
        frame = tk.LabelFrame(main, text="Status")
        frame.pack(fill="x", padx=8, pady=(8, 0))
        self.status_text = tk.Label(frame, text="", font=("Consolas", 9), justify="left", anchor="w")
        self.status_text.pack(fill="x", padx=4, pady=4)
        self._last_status_refresh = 0
        self._refresh_status()
        buttons = tk.Frame(frame)
        buttons.pack(fill="x", padx=4, pady=(0, 4))
        from logic_account import Accounts
        tk.Label(buttons, text="Read:").pack(side="left", padx=(0, 4))
        for account in Accounts:
            tk.Button(buttons, text=account.name,
                      command=lambda a=account: self._queue(a.read_status, f"Read status ({a.name})")
                      ).pack(side="left", padx=(0, 4))

        def read_all():
            for account in Accounts:
                account.read_status()
        tk.Button(buttons, text="all", command=lambda: self._queue(read_all, "Read status (all)")
                  ).pack(side="left", padx=(0, 4))

        # Switch, Attack and Build boxes side by side (every method switches to the account first)
        row_frame = tk.Frame(main)
        row_frame.pack(fill="x", padx=8, pady=8)

        frame = tk.LabelFrame(row_frame, text="Switch account")
        frame.pack(side="left", fill="y", padx=(0, 4))
        from logic_account import Accounts
        for account in Accounts:
            tk.Button(frame, text=account.name, width=14,
                      command=lambda a=account: self._queue(a.switch, f"Switch to {a.name}")
                      ).pack(fill="x", padx=4, pady=2)

        self._account_box(row_frame, "Attack", [
            ("Home", "attack", "Home attack"),
            ("Builder", "attack_builder_5", "Builder attack"),
        ]).pack(side="left", fill="y", padx=4)
        self._account_box(row_frame, "Build", [
            ("Home", "build", "Home build"),
            ("Builder", "build_b", "Builder build"),
        ]).pack(side="left", fill="y", padx=(4, 0))

        self._refresh_account()
        self._restore_position()

    def _restore_position(self):
        position = _load_position()
        if position is None: return
        x, y = position
        # Ignore a saved spot that's now off-screen (e.g. a monitor was unplugged)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        if 0 <= x < sw - 50 and 0 <= y < sh - 50:
            self.root.geometry(f"+{x}+{y}")

    def _build_location_tab(self, parent):
        top = tk.Frame(parent)
        top.pack(fill="x", padx=8, pady=(8, 4))
        self.loc_label = tk.Label(top, text="", anchor="w", font=("TkDefaultFont", 10, "bold"))
        self.loc_label.pack(side="left", fill="x", expand=True)
        from logic_nav import detect_loc
        tk.Button(top, text="Detect", command=lambda: self._queue(detect_loc, "Detect location")
                  ).pack(side="right")

        self.paths_frame = tk.LabelFrame(parent, text="Paths from here")
        self.paths_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self._paths_for = object()  # loc the rows were built for (sentinel forces first build)

    def _refresh_location_tab(self):
        import logic_nav
        loc = logic_nav._current_loc
        self.loc_label.config(text=f"Location: {loc if loc else 'unknown'}")
        # Only rebuild the rows when the location changes, so the periodic
        # refresh doesn't make the buttons flicker under the mouse
        if loc is self._paths_for: return
        self._paths_for = loc
        for child in self.paths_frame.winfo_children():
            child.destroy()

        if loc is None or not loc.actions:
            text = "Location unknown — press Detect" if loc is None else "No paths from this location"
            tk.Label(self.paths_frame, text=text, anchor="w").grid(row=0, column=0, sticky="w", padx=4, pady=4)
            return
        # One row per action: [Run] name -> dests. waypoint=False actions are
        # only used by go() when that dest is the final target.
        for row, action in enumerate(loc.actions):
            dests = ", ".join(str(d) for d in action.dests) or "(no destination)"
            note = "  [direct only]" if not action.waypoint else ""
            tk.Button(self.paths_frame, text="Run",
                      command=lambda a=action, d=dests: self._queue(lambda: logic_nav.run_action(a), f"Path {a} -> {d}")
                      ).grid(row=row, column=0, padx=(4, 6), pady=2)
            tk.Label(self.paths_frame, text=f"{str(action):<28} -> {dests}{note}",
                     font=("Consolas", 9), anchor="w").grid(row=row, column=1, sticky="w", padx=(0, 4))

    def _account_box(self, parent, title, actions):
        # One row per account: "Name: [button] [button]". actions is a list of
        # (button text, Account method name, label shown when queued).
        from logic_account import Accounts
        frame = tk.LabelFrame(parent, text=title)
        for row, account in enumerate(Accounts):
            tk.Label(frame, text=f"{account.name}:", anchor="w").grid(row=row, column=0, sticky="w", padx=4, pady=2)
            for col, (text, method, label) in enumerate(actions, start=1):
                tk.Button(frame, text=text,
                          command=lambda a=account, m=method, l=label: self._queue(getattr(a, m), f"{l} ({a.name})")
                          ).grid(row=row, column=col, sticky="ew", padx=2, pady=2)
        return frame

    def _queue(self, fn, label):
        self.pending = (fn, label)
        self.status.config(text=f"Queued: {label}")

    def _close(self):
        self.closed = True
        try:
            _save_position(self.root.winfo_x(), self.root.winfo_y())
        except tk.TclError:
            pass
        self.root.destroy()

    def _refresh_account(self):
        # Uses the last known account/location rather than re-detecting, so the
        # panel never takes screenshots or navigates on its own.
        import logic_account, logic_nav
        current = logic_account._current_account
        loc = logic_nav._current_loc
        self.account_label.config(text=f"Current account: {current.name if current else 'unknown'}"
                                       f"    Location: {loc if loc else 'unknown'}")
        self._refresh_location_tab()

    def _refresh_status(self):
        # Times are relative to now ("in 2h 5m"), so this is re-run periodically
        from logic_account import status_lines
        try:
            text = "\n".join(status_lines())
        except Exception as e:
            text = f"Status unavailable: {e}"
        self.status_text.config(text=text)
        self._last_status_refresh = time.time()

    def set_status(self, text):
        if self.closed: return
        if self.pending is None:
            self.status.config(text=text)
        if time.time() - self._last_status_refresh >= 30:
            self._refresh_status()
            self._refresh_account()

    def update(self):
        if self.closed: return
        try:
            self.root.update()
        except tk.TclError:
            self.closed = True

    def run_pending(self):
        if self.closed or self.pending is None: return
        fn, label = self.pending
        self.pending = None
        print(f"\nControl panel: {label}")
        import remote
        try:
            with remote.busy():
                self.run_action(fn, label)
        except Exception as e:
            print(f"Control panel: {label} failed: {e}")
        remote.report(activity=f"Done: {label}", force=True)

    def run_action(self, fn, label):
        """Run fn with the panel hidden, so the window can't cover anything the
        bot looks for. Returns fn's result; exceptions propagate to the caller.
        Also used to run commands from the website."""
        if self.closed:
            return fn()
        self.status.config(text=f"Running: {label}")
        self.root.withdraw()
        try:
            return fn()
        finally:
            if not self.closed:
                self.root.deiconify()
                self._refresh_account()
                self._refresh_status()

    def destroy(self):
        if not self.closed:
            self._close()


def open_panel(minutes):
    # Returns None if a panel is already open or Tk can't start.
    global _active
    if _active: return None
    try:
        panel = ControlPanel(minutes)
    except Exception as e:
        print(f"Control panel unavailable: {e}")
        return None
    _active = True
    return panel


def close_panel(panel):
    global _active
    if panel is None: return
    panel.destroy()
    _active = False
