"""Walk the bot to every safe nav Loc and back, reporting which routes work.

Skips Locs that start a real battle or have no way back (attack_3, saved_recipe,
builder attack steps) and Locs with no incoming path (my_profile).
Each hop is bounded so a missing template can't hang the run.
"""
import time
import logic_nav
from nav import *

MAX_STEPS = 8
STEP_TIMEOUT = 4.0

# Test run is supervised, so don't wait 10 min before reloading a disconnected game
for _a in logic_nav.autos:
    _a.delay = 0


def identify(timeout=STEP_TIMEOUT):
    """Like current_loc() but gives up instead of looping forever."""
    end = time.time() + timeout
    expected = logic_nav._current_loc
    while time.time() < end:
        if expected and expected.find():
            return expected
        for loc in Locs:
            if loc.find():
                return logic_nav._disambiguate(loc, expected)
        check_autos()
        time.sleep(0.3)
    return None


def safe_go(dest):
    check_autos()
    current = identify()
    for step in range(MAX_STEPS):
        if current is None:
            current = identify(timeout=20)  # e.g. game still reloading
        if current is None:
            return False, "lost (no Loc recognised)"
        logic_nav._current_loc = current
        if current is dest:
            return True, f"{step} step(s)"
        route = find_path(current, dest)
        if not route:
            return False, f"no path from {current} to {dest}"
        action = route[0]
        print(f"    {current} -> {action.dests[0]} via {action}")
        try:
            action()
        except Exception as e:
            return False, f"action {action} raised {type(e).__name__}: {e}"
        logic_nav._current_loc = action.dests[0]
        time.sleep(0.3)
        wait_for(action.dests[0])
        current = identify()
        if current is not action.dests[0]:
            print(f"    !! expected {action.dests[0]}, saw {current}")
            if check_autos():
                time.sleep(2)
                current = identify()
    return False, f"gave up after {MAX_STEPS} steps (at {current})"


# (target, base to return to afterwards)
TESTS = [
    (home, None),
    (chat, home),
    (build_panel, home),
    (lab_panel, home),
    (settings, home),
    (switch_panel, home),
    (attack_1, home),
    (attack_2, home),
    (challenges, home),
    (home_1, home),
    (build_panel_1, home_1),
    (lab_panel_1, home_1),
    (attack_b_1, home_1),
    (home, None),
]


def run():
    results = []
    for target, base in TESTS:
        print(f"\n== {target} ==")
        ok, info = safe_go(target)
        results.append((f"-> {target}", ok, info))
        if ok and base is not None:
            ok_b, info_b = safe_go(base)
            results.append((f"{target} -> {base}", ok_b, info_b))
            ok = ok_b
        if not ok:
            # try to recover to home before the next test
            ok_home, _ = safe_go(home)
            if not ok_home:
                print("Can't get back home - stopping")
                break

    print("\n==== Nav test results ====")
    for name, ok, info in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<28} {info}")
    print(f"{sum(r[1] for r in results)}/{len(results)} passed")


if __name__ == '__main__':
    run()
