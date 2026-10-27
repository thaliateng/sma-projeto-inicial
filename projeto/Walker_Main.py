from maspy import *
from gui.start import start_interface

from Map_Env import Map
from Walker_Ag import Walker
from Pygame_Screens import MapVisualizer, MenuScreen
from threading import Thread

from time import sleep

def run_simulation(map):
    # [NOVO] start_system bloqueia até todos os walkers pararem; depois imprime o resumo
    Admin().start_system()
    map.print_summary()

if __name__ == '__main__':
    Admin(listener_log=True)
    Channel().show_exec = True
    menu = MenuScreen()
    settings = menu.loop()
    if settings:
        # [ALTERADO] O menu agora também devolve o limite de passos
        map_size, walls_perc, num_walkers, episodes, max_steps = settings
        map = Map(map_size, walls_perc, max_steps=max_steps)
        walkers = []
        for _ in range(num_walkers):
            wlk = Walker("wk", map, episodes)
            walkers.append(wlk)
        Admin().slow_cycle_by(0.2)
        Thread(target=run_simulation, args=(map,), daemon=True).start() # [ALTERADO] Roda a simulação e imprime o resumo no fim
        #Thread(target=start_interface, daemon=True).start()
        vis = MapVisualizer(map)
        vis.loop()