"""tex2png.py ARCHIVO.scs RUTA.tobj SALIDA.png  -> mip 0 de una textura empaquetada.
Formatos: BC1/BC2/BC3/BC4/BC5/BC7 (vía DDS + Pillow) y RGBA/BGRA sin comprimir."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hashfs import HashFS
from gdeflate import decompress
from PIL import Image

RAW = {28: 'RGBA', 29: 'RGBA', 87: 'BGRA', 91: 'BGRA'}          # DXGI sin comprimir, 4 bytes por píxel
BC8 = (70, 71, 72, 79, 80, 81)                                    # BC1 y BC4: 8 bytes por bloque de 4x4

fs = HashFS(sys.argv[1])
e = fs.entry(sys.argv[2])
if not e or e['types'][0] != 1:
    sys.exit('no es una textura empaquetada: ' + sys.argv[2])
w, h = e['tw'], e['th']
fmt = (e['imgf'] >> 4) & 0xFF
if fmt in RAW:
    rowb, rows = w * 4, h
else:
    rowb, rows = max(1, (w + 3) // 4) * (8 if fmt in BC8 else 16), max(1, (h + 3) // 4)
pitch = ((rowb + 255) // 256) * 256                                # cada fila va alineada a 256 bytes
raw = fs.raw(e)
data = decompress(raw, e['size']) if e['comp'] else raw          # la última fila no lleva relleno
surf = b''.join(data[r * pitch:r * pitch + rowb] for r in range(rows))
print('fmt', fmt, w, h)
if fmt in RAW:
    Image.frombytes('RGBA', (w, h), surf, 'raw', RAW[fmt]).save(sys.argv[3])
    sys.exit()
hdr = struct.pack('<4sIIIIIII44s', b'DDS ', 124, 0x1007, h, w, rowb * rows, 0, 1, b'\0' * 44)
hdr += struct.pack('<II4s5I', 32, 4, b'DX10', 0, 0, 0, 0, 0)
hdr += struct.pack('<5I', 0x1000, 0, 0, 0, 0)
hdr += struct.pack('<5I', {72: 71, 78: 77, 99: 98}.get(fmt, fmt), 3, 0, 1, 0)   # *_SRGB -> UNORM (Pillow)
tmp = sys.argv[3] + '.dds'
open(tmp, 'wb').write(hdr + surf)
try:
    Image.open(tmp).convert('RGBA').save(sys.argv[3])
finally:
    os.remove(tmp)
