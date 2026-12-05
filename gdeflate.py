"""Descompresor GDeflate en Python puro (lento pero suficiente para unas pocas texturas).
Port de la lógica de sk-zk/GisDeflate (32 flujos de bits intercalados, copias diferidas)."""
import struct

NUM = 32
TILE = 64 * 1024
PERM = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15]
LBASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59,
         67, 83, 99, 115, 131, 163, 195, 227, 3]  # GDeflate: 285 = 3 + 16 bits extra
LEXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 16]
DBASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769,
         1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577, 32769, 49153]
DEXTRA = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10,
          11, 11, 12, 12, 13, 13, 14, 14]


def build(lens, maxbits):
    """Tabla plana: índice = siguientes maxbits bits (LSB primero) -> (sym, len)."""
    counts = [0] * 16
    for L in lens:
        counts[L] += 1
    counts[0] = 0
    code = 0
    nxt = [0] * 16
    for b in range(1, 16):
        code = (code + counts[b - 1]) << 1
        nxt[b] = code
    size = 1 << maxbits
    table = [None] * size
    for sym, L in enumerate(lens):
        if L == 0:
            continue
        c = nxt[L]; nxt[L] += 1
        r = int('{:0{}b}'.format(c, L)[::-1], 2)
        ent = (sym, L)
        for k in range(r, size, 1 << L):
            table[k] = ent
    return table


def decompress_tile(page, out, outpos, outend):
    buf = [0] * NUM
    left = [0] * NUM
    copies = [None] * NUM
    st = {'idx': 0, 'inp': 0, 'iscopy': 0}

    def ensure(n=32):
        i = st['idx']
        if left[i] < n:
            buf[i] |= struct.unpack_from('<I', page, st['inp'])[0] << left[i] if st['inp'] + 4 <= len(page) \
                else int.from_bytes(page[st['inp']:st['inp'] + 4].ljust(4, b'\0'), 'little') << left[i]
            st['inp'] += 4
            left[i] += 32

    def advance():
        ensure()
        st['idx'] = (st['idx'] + 1) % NUM
        ic = st['iscopy']
        st['iscopy'] = ((ic >> 1) | (ic << 31)) & 0xFFFFFFFF

    def pop(n):
        i = st['idx']
        v = buf[i] & ((1 << n) - 1)
        buf[i] >>= n
        left[i] -= n
        return v

    def decode(table, maxbits):
        i = st['idx']
        sym, L = table[buf[i] & ((1 << maxbits) - 1)]
        buf[i] >>= L
        left[i] -= L
        return sym

    def do_copy(dtab):
        length, dst = copies[st['idx']]
        sym = decode(dtab, 15)
        off = DBASE[sym] + pop(DEXTRA[sym])
        src = dst - off
        for k in range(length):
            out[dst + k] = out[src + k]

    st['idx'] = 0
    for _ in range(32):
        advance()
    pos = outpos
    static = None
    while True:
        if st['inp'] > len(page) + 4 * NUM:
            raise ValueError('GDeflate: datos corruptos o truncados')
        st['idx'] = 0
        final = pop(1)
        btype = pop(2)
        ensure()
        if btype == 2:
            nlit = pop(5) + 257
            ndist = pop(5) + 1
            npre = pop(4) + 4
            ensure()
            plens = [0] * 19
            for i in range(npre):
                plens[PERM[i]] = pop(3)
                advance()
            ptab = build(plens, 7)
            st['idx'] = 0
            lens = []
            while len(lens) < nlit + ndist:
                s = decode(ptab, 7)
                if s < 16:
                    lens.append(s)
                elif s == 16:
                    lens += [lens[-1]] * (3 + pop(2))
                elif s == 17:
                    lens += [0] * (3 + pop(3))
                else:
                    lens += [0] * (11 + pop(7))
                advance()
            ltab = build(lens[:nlit], 15)
            dtab = build(lens[nlit:nlit + ndist], 15)
        elif btype == 0:
            n = pop(16)
            for _ in range(n):
                out[pos] = pop(8); pos += 1
                advance()
            ltab = None
        elif btype == 1:
            if static is None:
                sl = [8] * 144 + [9] * 112 + [7] * 24 + [8] * 8
                static = (build(sl, 15), build([5] * 32, 15))
            ltab, dtab = static
        else:
            raise ValueError('bloque inválido')

        if ltab is not None:
            st['idx'] = 0
            while True:
                if st['iscopy'] & 1 == 0:
                    sym = decode(ltab, 15)
                    if sym < 256:
                        out[pos] = sym; pos += 1
                        advance()
                        continue
                    if sym == 256:
                        break
                    s = sym - 257
                    length = LBASE[s] + pop(LEXTRA[s])
                    copies[st['idx']] = (length, pos)
                    st['iscopy'] |= 1
                    pos += length
                else:
                    do_copy(dtab)
                    st['iscopy'] &= ~1
                advance()
        for _ in range(NUM):
            if st['iscopy'] & 1:
                do_copy(dtab)
                st['iscopy'] &= ~1
            advance()
        if final:
            return pos


def decompress(data, max_out=None):
    tid, magic, ntiles, bits = struct.unpack_from('<BBHI', data)
    assert tid == 4 and magic == tid ^ 0xFF, 'no es GDeflate'
    last = (bits >> 2) & 0x3FFFF
    size = ntiles * TILE - (0 if last == 0 else TILE - last)
    offs = struct.unpack_from('<%di' % ntiles, data, 8)
    base = 8 + ntiles * 4
    out = bytearray(size)
    need = size if max_out is None else min(size, max_out)
    for t in range(ntiles):
        if t * TILE >= need:
            break
        start = offs[t] if t > 0 else 0
        end = offs[t + 1] if t < ntiles - 1 else start + offs[0]   # offs[0] = tamaño del último tile
        page = data[base + start: base + end] + b'\0' * 8
        decompress_tile(page, out, t * TILE, min(size, (t + 1) * TILE))
    return bytes(out[:need])
