"""listtex.py ARCHIVO.scs RUTA_DIR  -> lista las texturas empaquetadas (tobj+dds) bajo RUTA_DIR con tamaño y formato."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hashfs import HashFS

fs = HashFS(sys.argv[1])
for p in fs.walk(sys.argv[2]):
    e = fs.entry(p)
    if e and e['types'][0] == 1:
        fmt = (e['imgf'] >> 4) & 0xFF
        print(p, e['tw'], e['th'], 'fmt', fmt, 'comp', e['comp'], e['cs'], e['size'])
