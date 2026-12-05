"""Lector mínimo de archivos HashFS v2 (.scs de ATS/ETS2 1.50+).
Basado en el formato documentado por sk-zk/TruckLib.HashFs.
Uso:
  hashfs.py ARCHIVO.scs ls RUTA_DIR
  hashfs.py ARCHIVO.scs cat RUTA > salida
  hashfs.py ARCHIVO.scs find PREFIJO        (recorre directorios)
  hashfs.py ARCHIVO.scs info RUTA           (metadatos de la entrada)
Texturas a PNG: tex2png.py (usa gdeflate.py).
"""
import struct, sys, zlib, os

M = (1 << 64) - 1
K0, K1, K2, K3 = 0xc3a5c85c97cb3127, 0xb492b66fbe98f273, 0x9ae16a3b2f90404f, 0xc949d7c7509e6557


def rot(v, s):
    return v if s == 0 else ((v >> s) | (v << (64 - s))) & M


def f64(s, p=0):
    return struct.unpack_from('<Q', s, p)[0]


def f32(s, p=0):
    return struct.unpack_from('<I', s, p)[0]


def smix(v):
    return v ^ (v >> 47)


def h16(u, v):
    k = 0x9ddfea08eb382d69
    a = ((u ^ v) * k) & M
    a ^= a >> 47
    b = ((v ^ a) * k) & M
    b ^= b >> 47
    return (b * k) & M


def weak(w, x, y, z, a, b):
    a = (a + w) & M
    b = rot((b + a + z) & M, 21)
    c = a
    a = (a + x + y) & M
    b = (b + rot(a, 44)) & M
    return ((a + z) & M, (b + c) & M)


def weaks(s, p, a, b):
    return weak(f64(s, p), f64(s, p + 8), f64(s, p + 16), f64(s, p + 24), a, b)


def city64(s):
    n = len(s)
    if n <= 16:
        if n > 8:
            a = f64(s); b = f64(s, n - 8)
            return h16(a, rot((b + n) & M, n)) ^ b
        if n >= 4:
            a = f32(s)
            return h16((n + (a << 3)) & M, f32(s, n - 4))
        if n > 0:
            a, b, c = s[0], s[n >> 1], s[n - 1]
            y = a + (b << 8); z = n + (c << 2)
            return (smix(((y * K2) ^ (z * K3)) & M) * K2) & M
        return K2
    if n <= 32:
        a = (f64(s) * K1) & M; b = f64(s, 8)
        c = (f64(s, n - 8) * K2) & M; d = (f64(s, n - 16) * K0) & M
        return h16((rot((a - b) & M, 43) + rot(c, 30) + d) & M,
                   (a + rot(b ^ K3, 20) - c + n) & M)
    if n <= 64:
        z = f64(s, 24)
        a = (f64(s) + (n + f64(s, n - 16)) * K0) & M
        b = rot((a + z) & M, 52); c = rot(a, 37)
        a = (a + f64(s, 8)) & M; c = (c + rot(a, 7)) & M
        a = (a + f64(s, 16)) & M
        vf = (a + z) & M; vs = (b + rot(a, 31) + c) & M
        a = (f64(s, 16) + f64(s, n - 32)) & M; z = f64(s, n - 8)
        b = rot((a + z) & M, 52); c = rot(a, 37)
        a = (a + f64(s, n - 24)) & M; c = (c + rot(a, 7)) & M
        a = (a + f64(s, n - 16)) & M
        wf = (a + z) & M; ws = (b + rot(a, 31) + c) & M
        r = smix(((vf + ws) * K2 + (wf + vs) * K0) & M)
        return (smix((r * K0 + vs) & M) * K2) & M
    x = f64(s, n - 40)
    y = (f64(s, n - 16) + f64(s, n - 56)) & M
    z = h16((f64(s, n - 48) + n) & M, f64(s, n - 24))
    v = weaks(s, n - 64, n, z)
    w = weaks(s, n - 32, (y + K1) & M, x)
    x = (x * K1 + f64(s)) & M
    pos = 0
    ln = (n - 1) & ~63
    while True:
        x = (rot((x + y + v[0] + f64(s, pos + 8)) & M, 37) * K1) & M
        y = (rot((y + v[1] + f64(s, pos + 48)) & M, 42) * K1) & M
        x ^= w[1]
        y = (y + v[0] + f64(s, pos + 40)) & M
        z = (rot((z + w[0]) & M, 33) * K1) & M
        v = weaks(s, pos, (v[1] * K1) & M, (x + w[0]) & M)
        w = weaks(s, pos + 32, (z + w[1]) & M, (y + f64(s, pos + 16)) & M)
        z, x = x, z
        pos += 64; ln -= 64
        if ln == 0:
            break
    return h16((h16(v[0], w[0]) + smix(y) * K1 + z) & M, (h16(v[1], w[1]) + x) & M)


def hpath(p, salt):
    if p.startswith('/'):
        p = p[1:]
    if salt:
        p = str(salt) + p
    return city64(p.encode())


class HashFS:
    def __init__(self, path):
        self.f = open(path, 'rb')
        h = self.f.read(64)
        magic, ver, self.salt = struct.unpack_from('<IHH', h)
        assert magic == 0x23534353 and ver == 2, 'no es HashFS v2'
        (_m, nent, etlen, nmeta, mtlen, etstart, mtstart) = struct.unpack_from('<4sIIIIQQ', h, 8)
        self.f.seek(etstart); et = zlib.decompress(self.f.read(etlen))
        self.f.seek(mtstart); mt = zlib.decompress(self.f.read(mtlen))
        self.entries = {}
        for i in range(len(et) // 16):
            hsh, midx, mcnt, flags = struct.unpack_from('<QIHH', et, i * 16)
            p = midx * 4
            types = []
            for _ in range(mcnt):
                types.append(mt[p + 3]); p += 4
            e = {'types': types}
            if types[0] == 1:  # imagen (tobj+dds empaquetado)
                w, hgt, imgf, smpf = struct.unpack_from('<HHII', mt, p); p += 12
                e.update(tw=w + 1, th=hgt + 1, imgf=imgf, smpf=smpf)
            if types[0] in (1, 128, 129):
                b = mt[p:p + 16]
                cs = b[0] | b[1] << 8 | b[2] << 16 | (b[3] & 0xF) << 24
                sz = b[4] | b[5] << 8 | b[6] << 16 | (b[7] & 0xF) << 24
                comp = bool(b[3] & 0x10)
                off = struct.unpack_from('<I', b, 12)[0] * 16
                e.update(cs=cs, size=sz, comp=comp, off=off, dir=types[0] == 129)
            self.entries[hsh] = e

    def entry(self, path):
        return self.entries.get(hpath(path, self.salt))

    def raw(self, e):
        self.f.seek(e['off'])
        return self.f.read(e['cs'])

    def read(self, path):
        e = self.entry(path)
        if e is None:
            return None
        d = self.raw(e)
        if e['types'][0] == 1:
            return d  # textura: devuelve datos crudos
        return zlib.decompress(d) if e['comp'] else d

    def ls(self, path):
        d = self.read(path)
        if d is None:
            return None
        n = struct.unpack_from('<I', d)[0]
        lens = d[4:4 + n]
        p = 4 + n
        out = []
        for L in lens:
            out.append(d[p:p + L].decode('utf-8', 'replace')); p += L
        return out

    def walk(self, path):
        items = self.ls(path) or []
        for it in items:
            if it.startswith('/'):
                sub = path.rstrip('/') + '/' + it[1:]
                yield sub + '/'
                yield from self.walk(sub)
            else:
                yield path.rstrip('/') + '/' + it


if __name__ == '__main__':
    fs = HashFS(sys.argv[1])
    cmd, arg = sys.argv[2], sys.argv[3]
    if cmd == 'ls':
        print('\n'.join(fs.ls(arg) or ['(no existe)']))
    elif cmd == 'find':
        for p in fs.walk(arg):
            print(p)
    elif cmd == 'cat':
        sys.stdout.buffer.write(fs.read(arg) or b'')
    elif cmd == 'info':
        print(fs.entry(arg))
