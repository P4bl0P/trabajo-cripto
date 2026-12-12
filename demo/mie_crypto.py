import math
import numpy as np


def lss_prng(x0: float, r: float, length: int) -> np.ndarray:
    """Generador caótico Logistic-Sine System (Ec. 1)."""
    seq = np.empty(length, dtype=np.float64)
    x = x0
    for i in range(length):
        x = (r * x * (1.0 - x) + (4.0 - r) * math.sin(math.pi * x) / 4.0) % 1.0
        seq[i] = x
    return seq


def key_distribution(key_hex: str) -> list[tuple[float, float]]:
    """Divide la clave de 256 bits (64 hex) en sub-claves para las 2 rondas (Ec. 2)."""
    bits = bin(int(key_hex, 16))[2:].zfill(256)

    x0 = int(bits[0:52], 2) / (2**52)
    r  = int(bits[52:104], 2) / (2**52)
    d1 = int(bits[104:128], 2)
    d2 = int(bits[128:152], 2)
    R1 = int(bits[152:204], 2) / (2**52)
    R2 = int(bits[204:256], 2) / (2**52)

    round1 = ((d1 * (x0 + R1)) % 1.0, (d1 * (r + R1)) % 4.0)
    round2 = ((d2 * (x0 + R2)) % 1.0, (d2 * (r + R2)) % 4.0)
    return [round1, round2]


def build_scrambling_matrix(M: int, N: int, x0: float, r: float) -> np.ndarray:
    """Construye la matriz de permutación S de tamaño M x N (Algoritmo 1)."""
    seq = lss_prng(x0, r, M + N)
    I = np.argsort(seq[:M])
    J = np.argsort(seq[M:])
    return np.array([np.roll(J, -int(shift)) for shift in I], dtype=np.int64)


def scramble(img: np.ndarray, S: np.ndarray, inverse: bool = False) -> np.ndarray:
    """Permutación rápida de filas y columnas simultánea (Ec. 3 y 4)."""
    M, N = img.shape
    out = np.empty_like(img)
    rows = np.arange(M)

    for j in range(N):
        src_cols = S[:, j]
        dst_rows = (rows - (int(S[0, j]) + 1)) % M
        dst_cols = S[dst_rows, j]
        if not inverse:
            out[dst_rows, dst_cols] = img[rows, src_cols]
        else:
            out[rows, src_cols] = img[dst_rows, dst_cols]
    return out


def diffuse(img: np.ndarray, x0: float, r: float, F: int,
            mode: str = "MA", inverse: bool = False) -> np.ndarray:
    """Difusión adaptativa de píxeles con XOR (BX) o aritmética modular (MA) (Ec. 5-8)."""
    M, N = img.shape
    total = M * N
    Q = np.floor(lss_prng(x0, r, total) * F).astype(np.int64)
    flat = img.ravel(order="F").astype(np.int64)
    out = np.empty(total, dtype=np.int64)

    if not inverse:
        if mode == "BX":
            out[0] = flat[0] ^ flat[-1] ^ Q[0]
            for k in range(1, total):
                out[k] = flat[k] ^ out[k - 1] ^ Q[k]
        else:  # MA
            out[0] = (flat[0] + flat[-1] + Q[0]) % F
            for k in range(1, total):
                out[k] = (flat[k] + out[k - 1] + Q[k]) % F
    else:
        if mode == "BX":
            out[1:] = flat[1:] ^ flat[:-1] ^ Q[1:]
            out[0] = flat[0] ^ out[-1] ^ Q[0]
        else:  # MA
            out[1:] = (flat[1:] - flat[:-1] - Q[1:]) % F
            out[0] = (flat[0] - out[-1] - Q[0]) % F

    return out.reshape((M, N), order="F")


def encrypt(img: np.ndarray, key_hex: str, bit_depth: int = 8, mode: str = "MA") -> np.ndarray:
    """Cifrado completo: inserción aleatoria + 2 rondas de (scrambling + difusión)."""
    F = 1 << bit_depth
    H, W = img.shape

    # 1. Inserción de borde aleatorio (Sección 2.2)
    state = np.random.randint(0, F, size=(H + 2, W + 2), dtype=np.int64)
    state[1:-1, 1:-1] = img.astype(np.int64)

    # 2. Dos rondas de scrambling y difusión
    M, N = state.shape
    for x0, r in key_distribution(key_hex):
        S = build_scrambling_matrix(M, N, x0, r)
        state = scramble(state, S, inverse=False)
        state = diffuse(state, x0, r, F, mode=mode, inverse=False)

    return state


def decrypt(cipher: np.ndarray, key_hex: str, bit_depth: int = 8, mode: str = "MA") -> np.ndarray:
    """Descifrado completo: 2 rondas inversas + recorte del borde aleatorio."""
    F = 1 << bit_depth
    state = cipher.astype(np.int64)
    M, N = state.shape

    for x0, r in reversed(key_distribution(key_hex)):
        state = diffuse(state, x0, r, F, mode=mode, inverse=True)
        S = build_scrambling_matrix(M, N, x0, r)
        state = scramble(state, S, inverse=True)

    return state[1:-1, 1:-1]