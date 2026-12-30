"""What the chat's messages are signed and closed with (scripts/mp_chat.py): Ed25519 (RFC 8032), X25519 (RFC 7748) and
ChaCha20-Poly1305 (RFC 8439), in plain Python, for the Kit's has no library that does them. Each is held to its RFC's
examples by tests/test_mp_chat.py. Not written to hide its timing from another program on the same PC, which could read
the player's key from its file anyway.
"""
import hashlib
import hmac
import os
import struct

# -- Ed25519 (RFC 8032) ----------------------------------------------------------------------------------------------
# A signature or a check takes some milliseconds; there are a few a minute, and the chat looks at no more than
# VERIFY_RATE a second.

P = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
ROOT = pow(2, (P - 1) // 4, P)
ZERO = (0, 1, 1, 0)


def _add(p, q):
    a, b = (p[1] - p[0]) * (q[1] - q[0]) % P, (p[1] + p[0]) * (q[1] + q[0]) % P
    c, d = 2 * p[3] * q[3] * D % P, 2 * p[2] * q[2] % P
    e, f, g, h = b - a, d - c, d + c, b + a
    return e * f % P, g * h % P, f * g % P, e * h % P


def _mul(n, p):
    out = ZERO
    while n:
        if n & 1:
            out = _add(out, p)
        p = _add(p, p)
        n >>= 1
    return out


def _same(p, q):
    return (p[0] * q[2] - q[0] * p[2]) % P == 0 and (p[1] * q[2] - q[1] * p[2]) % P == 0


def _x_of(y, odd):
    if y >= P:
        return None
    xx = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    if xx == 0:
        return None if odd else 0
    x = pow(xx, (P + 3) // 8, P)
    if (x * x - xx) % P:
        x = x * ROOT % P
    if (x * x - xx) % P:
        return None
    return P - x if x & 1 != odd else x


_y = 4 * pow(5, P - 2, P) % P
BASE = (_x_of(_y, 0), _y, 1, _x_of(_y, 0) * _y % P)


def _pack(p):
    z = pow(p[2], P - 2, P)
    x, y = p[0] * z % P, p[1] * z % P
    return (y | (x & 1) << 255).to_bytes(32, "little")


def _unpack(b):
    y = int.from_bytes(b, "little")
    x = _x_of(y & (1 << 255) - 1, y >> 255)
    return None if x is None else (x, y & (1 << 255) - 1, 1, x * (y & (1 << 255) - 1) % P)


def _hash(*parts):
    return int.from_bytes(hashlib.sha512(b"".join(parts)).digest(), "little")


class Key:
    """A player's key, of 32 random bytes."""

    def __init__(self, seed):
        h = hashlib.sha512(seed).digest()
        self.a = int.from_bytes(h[:32], "little") & (1 << 254) - 8 | 1 << 254
        self.prefix = h[32:]
        self.public = _pack(_mul(self.a, BASE))

    def sign(self, data):
        r = _hash(self.prefix, data) % L
        big_r = _pack(_mul(r, BASE))
        s = (r + _hash(big_r, self.public, data) % L * self.a) % L
        return big_r + s.to_bytes(32, "little")


def verify(public, data, sig):
    if len(public) != 32 or len(sig) != 64:
        return False
    a, r = _unpack(public), _unpack(sig[:32])
    s = int.from_bytes(sig[32:], "little")
    if a is None or r is None or s >= L or _same(_mul(8, a), ZERO):     # that last: a key that signs anything
        return False
    return _same(_mul(s, BASE), _add(r, _mul(_hash(sig[:32], public, data) % L, a)))


# -- X25519 (RFC 7748) -----------------------------------------------------------------------------------------------

def x25519(scalar, u):
    """The secret two players have in common: one's 32 random bytes and the other's public ones. None for a public key
    that gives the same with everybody."""
    n = int.from_bytes(scalar, "little") & (1 << 254) - 8 | 1 << 254
    x1 = int.from_bytes(u, "little") & (1 << 255) - 1
    x2, z2, x3, z3, swap = 1, 0, x1, 1, 0
    for i in range(254, -1, -1):
        bit = n >> i & 1
        if swap != bit:
            x2, x3, z2, z3 = x3, x2, z3, z2
        swap = bit
        a, b, c, d = x2 + z2, x2 - z2, x3 + z3, x3 - z3
        aa, bb, da, cb = a * a % P, b * b % P, d * a % P, c * b % P
        t = aa - bb
        x3, z3 = (da + cb) ** 2 % P, x1 * (da - cb) ** 2 % P
        x2, z2 = aa * bb % P, t * (aa + 121665 * t) % P
    if swap:
        x2, z2 = x3, z3
    out = (x2 * pow(z2, P - 2, P) % P).to_bytes(32, "little")
    return out if any(out) else None


NINE = (9).to_bytes(32, "little")


class Box:
    """A pair of keys for one start of a node: when it is gone, nobody can open what was closed with it."""

    def __init__(self, secret=None):
        self.secret = secret or os.urandom(32)
        self.public = x25519(self.secret, NINE)


def expand(secret, info):
    """A key of 32 bytes (HKDF-SHA256, RFC 5869)."""
    return hmac.new(hmac.new(b"ascension-r private 1", secret, hashlib.sha256).digest(), info + b"\x01", hashlib.sha256).digest()


# -- ChaCha20-Poly1305 (RFC 8439) ------------------------------------------------------------------------------------

M32 = 0xFFFFFFFF
ROUNDS = ((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15),
          (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14))


def chacha20(key, nonce, data, counter=1):
    out = bytearray()
    first = (0x61707865, 0x3320646E, 0x79622D32, 0x6B206574) + struct.unpack("<8I", key)
    last = struct.unpack("<3I", nonce)
    for at in range(0, len(data), 64):
        start = first + (counter + at // 64 & M32,) + last
        s = list(start)
        for _ in range(10):
            for a, b, c, d in ROUNDS:
                w, x, y, z = s[a], s[b], s[c], s[d]
                w = w + x & M32
                z ^= w
                z = z << 16 & M32 | z >> 16
                y = y + z & M32
                x ^= y
                x = x << 12 & M32 | x >> 20
                w = w + x & M32
                z ^= w
                z = z << 8 & M32 | z >> 24
                y = y + z & M32
                x ^= y
                s[a], s[b], s[c], s[d] = w, x << 7 & M32 | x >> 25, y, z
        stream = struct.pack("<16I", *(p + q & M32 for p, q in zip(s, start)))
        out += bytes(p ^ q for p, q in zip(data[at:at + 64], stream))
    return bytes(out)


def poly1305(key, data):
    r = int.from_bytes(key[:16], "little") & 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF
    n = 0
    for at in range(0, len(data), 16):
        n = (n + int.from_bytes(data[at:at + 16] + b"\x01", "little")) * r % ((1 << 130) - 5)
    return (n + int.from_bytes(key[16:], "little") & (1 << 128) - 1).to_bytes(16, "little")


def _tag(key, nonce, data, beside):
    pad = lambda b: b + bytes(-len(b) % 16)
    return poly1305(chacha20(key, nonce, bytes(32), 0), pad(beside) + pad(data) + struct.pack("<QQ", len(beside), len(data)))


def close(key, nonce, text, beside=b""):
    """text closed with key, for one nonce once; beside is not in it, and has to be the same to open it."""
    data = chacha20(key, nonce, text)
    return data + _tag(key, nonce, data, beside)


def open_it(key, nonce, data, beside=b""):
    """What close was given, or None when anything of it is not as it was."""
    if len(data) < 16 or not hmac.compare_digest(_tag(key, nonce, data[:-16], beside), data[-16:]):
        return None
    return chacha20(key, nonce, data[:-16])
