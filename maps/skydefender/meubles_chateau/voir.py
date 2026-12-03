"""python voir.py x0 x1 z0 z1 y0 y1 [-q] : plans par couche d'une zone du chateau en ligne."""
import sys
import lib
a = [int(v) for v in sys.argv[1:7]]
lib.show(a[0], a[1], a[2], a[3], range(a[4], a[5] + 1), details="-q" not in sys.argv)
