from core import *
import architecture
import shops
import fir
import street
import planting
import cars
import context
import signage
import finish


def make():
    architecture.towers()
    architecture.endblocks()
    architecture.arcade()
    shops.shops()
    fir.tree()
    mat("bluebox", "182343", 0.239, 0.2)
    street.street()
    planting.plant()
    cars.parking()
    context.outskirts()
    signage.make()
    finish.flurries()
    finish.panorama()
