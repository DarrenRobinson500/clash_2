from nav import *

def build_panel_up():
    a = (1000, 600)
    b = (1000, 250)
    drag(a, b, dur=2.5)
    time.sleep(0.5)

def build_panel_up_half():
    result = suggested_upgrades.find_rel()
    if result:
        drag(result, (1008, 90), dur=1)

def build_panel_dowb():
    a = (1000, 600)
    b = (1000, 100)
    for x in range(4):
        drag(a, b, dur=0.5)

def click_building(image, base):
    if base == 0: go(build_panel)
    elif base == 1: go(build_panel_1)
    else: return
    build_panel_up_half()
    found, count = image.find(), 0
    print("Click building:", found, count)
    while not found and count < 4:
        print("Lifting panel up")
        build_panel_up()
        found = image.find()
        count += 1
    if found:
        image.click()
        return True

def confirm(building_name):
    # print("Confirm:", building_name)
    if building_name == "wall_g":
        time.sleep(2)
        result = upgrade.find_all()
        if result:
            result = result[0]
            pyautogui.click(result[0] + 10, result[1] + 10)
        else:
            print("Couldn't find upgrade")
            return
    if building_name == "wall_e":
        time.sleep(2)
        result = upgrade.find_all()
        if result:
            result = result[-1]
            pyautogui.click(result[0] + 10, result[1] + 10)
        else: return

    building_confirm.click()
    time.sleep(0.3)

