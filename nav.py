import logic_nav
from logic_nav import *
from image import *

def go_builder_base():
    zoom(-20)
    for x in range(3):
        move(-100, 150)
        if capital_gold.find():
            for x in [capital_gold, capital_gold_collect, capital_gold_close]:
                x.click()
                time.sleep(0.15)
        if boat.find():
            boat.click()
            break


def go_to_main():
    zoom(-20)
    for x in range(3):
        move(200, -120)
        time.sleep(0.3)
        if boat_back.find():
            boat_back.click()
            return
    move(250, 250)
    for x in range(3):
        move(200, -120)
        time.sleep(0.3)
        if boat_back.find():
            boat_back.click()
            break

def go_to_challenge():
    a, b =  (300, 300), (300, 400)
    drag(a, b)
    if caravan.find():
        caravan.click()
        return
    drag(a, b)
    if caravan.find():
        caravan.click()

def clash_open():
    if clash_icon.find(): return
    for x in [google_icon, google_clash, google_play]:
        found, count = False, 0
        while not found and count < 50:
            count += 1
            print("Count: ", count)
            if x.find():
                x.click()
                found = True
        if not found:
            print(f"{x} not found")
            return
        time.sleep(1)
    found, count = True, 0
    while count < 120:
        print("Waiting: ", count)
        for x in [home, home_1]:
            if x.find():
                print("Made it")
                return
        if open_okay.find():
            open_okay.click()
        time.sleep(0.5)
        count += 1

def clash_close():
    if not anchor.find():
        clash_icon.click()
        time.sleep(0.3)
    click_at(1160,0)
    if google_icon_1.find():
        google_icon_1.click()
        time.sleep(0.3)
        google_close.click()



# ---- Locations ----
# Not open
not_open_1 = Loc(clash_icon, name="not_open", order=7, absent=True)
not_open_2 = Loc(google_clash, name="not_open_2", order=6)
not_open_3 = Loc(google_play, name="not_open_3", order=5)

path(not_open_1, not_open_2, google_icon.click)
path(not_open_2, not_open_3, google_clash.click)

# Pycharm
pycharm = Loc(pycharm_tools, name="Pycharm", order=8)
logic_nav._current_loc = pycharm

# Attack
attack_1 = Loc(find_a_match, order=3)
attack_2 = Loc(attack_button, order=3)
attack_3 = Loc(attack_next, order=3)

# Home
home = Loc(home_icon, name='home', order=4)
chat = Loc([challenge_button, clan_message], name="Chat", order=3)
build_panel = Loc(buildings_and_heroes, name="build_panel", order=3)
lab_panel = Loc(army_upgrades, name="lab_panel", order=3)
settings = Loc("settings", name="settings", order=3)
switch_panel = Loc('switch_panel', name="settings", order=3)
my_profile = Loc(my_profile_on, name="my_profile", order=3)
l_chat_groups = Loc(chat_groups, name="chat groups", order=3)

# Builder base
home_1 = Loc(home_1_icon, name="builder_base", order=4)
build_panel_1 = Loc(buildings_and_heroes, name="build_panel_1", order=3)
lab_panel_1 = Loc(army_upgrades, name="lab_panel_1", order=3)

# Attack (builder)
attack_b_1 = Loc(attack_b_find, order=3)
attack_b_2 = Loc(builder_attacker, order=3)
attack_b_finish_1 = Loc(attack_b_okay, order=3)
attack_b_finish_2 = Loc(attack_b_return_home, order=3)
saved_recipe = Loc(army_1, order=3)

# Challenges
challenges = Loc(games, order=3)

# Pancakes
l_claim_reward = Loc(claim_reward, order=3)
l_pancakes = Loc(pancakes, name="l_pancakes", order=3)
l_box_room = Loc(box_room, name="l_box_room", order=3)
l_continue = Loc(continue_image, name="l_continue", order=2)

Locs = sort_locs()

# ---- Paths ----

path(not_open_3, home, google_play.click, clash_close)

path(pycharm, home, clash_icon.click)

# Home
path(home, chat, chat_open.click, chat_close.click)
path(home, build_panel, build_image.click, build_panel_close.click)
path(build_panel, lab_panel, lab_icon.click)
path(lab_panel, home, build_panel_close.click)
path(build_panel_1, lab_panel_1, lab_icon_1.click)
path(lab_panel_1, home_1, build_panel_close.click)

path(home, settings, lambda: click_at(25, 85), settings_close.click, name="settings_button")
path(settings, switch_panel, switch_button.click, switch_button.click)
path(my_profile, settings, settings_off.click)
path(home, home_1, go_builder_base, go_to_main)
path(home_1, build_panel_1, build_image.click, build_panel_close.click)

path(l_chat_groups, chat, normal_chat.click)

# Attack
path(home, attack_1, lambda: click_at(45, 640), lambda: click_at(750, 640))
path(attack_1, attack_2, find_a_match.click)
path(attack_2, home, attack_2_close.click)
path(attack_2, attack_3, attack_button.click)
path(attack_3, home, attack_end_battle.click)
path(attack_2, saved_recipe, saved_recipe_off.click, use.click)
path(saved_recipe, attack_3, attack_button.click)

# Attack_b
path(home_1, attack_b_1, lambda: click_at(45, 640), attack_b_close.click)
path(attack_b_1, attack_b_2, attack_b_find.click)
path(attack_b_2, attack_b_finish_1, attack_b_end.click)
path(attack_b_finish_1, attack_b_finish_2, attack_b_okay.click)
path(attack_b_finish_2, home_1, attack_b_return_home.click)

# Games
path(home, challenges, go_to_challenge, caravan_close.click)

# Prizes
path(l_claim_reward, l_box_room, claim_reward.click)
path(l_pancakes, l_continue, pancakes.click)
path(l_box_room, l_continue, box_room.click)
path(l_continue, home, continue_image.click)



# go(challenges)
# go(home)


