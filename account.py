from logic_account import *
from logic_building import Destroy
from image import *
from troop import *


ragnar = Account("ragnar", id_ragnar, switch_ragnar)
daz = Account("daz", id_daz, switch_daz)
sinner = Account("sinner", id_sinner, switch_sinner)
# daz.resources_max = [10000000, 4000000, 0]
# sinner.resources_max = [21000000, 14000000, 0]

ragnar.gold_max = [9750000, 4700000]
ragnar.elixir_max = [9000000, 4300000]
ragnar.dark_max = [240000, 0]

daz.gold_max = [16000000, 5600000]
daz.elixir_max = [16000000, 6500000]
daz.dark_max = [300000, 0]

sinner.gold_max = [26000000, 6500000]
sinner.elixir_max = [26000000, 6500000]
sinner.dark_max = [430000, 0]

# ragnar.build_type = 1


def war_prep():
    # Also run by the website's War button (actions.py)
    for account in [ragnar, daz, sinner]:
        account.war_prep()
    sinner.donate()
    daz.donate()

