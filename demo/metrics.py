import math
import numpy as np


def entropy(img: np.ndarray, bit_depth: int = 8) -> float:
    """Entropía de la información con 256 bins (Ec. 9). Máximo teórico = 8.0."""
    F = 1 << bit_depth
    counts, _ = np.histogram(img.ravel(), bins=256, range=(0, F))
    probs = counts[counts > 0] / img.size
    return float(-np.sum(probs * np.log2(probs)))


def nbcr(img1: np.ndarray, img2: np.ndarray, bit_depth: int = 8) -> float:
    """Number of Bit Change Rate en % (Ec. 10). Ideal ≈ 50%."""
    xor = np.bitwise_xor(img1.astype(np.int64), img2.astype(np.int64))
    diff_bits = sum(int(x).bit_count() for x in xor.ravel())
    total_bits = img1.size * bit_depth
    return (diff_bits / total_bits) * 100.0


def npcr_uaci(c1: np.ndarray, c2: np.ndarray, bit_depth: int = 8) -> tuple[float, float]:
    """Métricas de resistencia a ataque diferencial (Ec. 11 y 12)."""
    L = 1 << bit_depth
    diff_pixels = np.count_nonzero(c1 != c2)
    npcr = (diff_pixels / c1.size) * 100.0

    abs_diff = np.abs(c1.astype(np.float64) - c2.astype(np.float64))
    uaci = (np.sum(abs_diff) / ((L - 1) * c1.size)) * 100.0
    return float(npcr), float(uaci)


def psnr(orig: np.ndarray, dec: np.ndarray, bit_depth: int = 8) -> float:
    """Peak Signal-to-Noise Ratio en dB (Ec. 13 y 14)."""
    mse = float(np.mean((orig.astype(np.float64) - dec.astype(np.float64)) ** 2))
    if mse == 0:
        return float("inf")
    max_val = (1 << bit_depth) - 1
    return 10.0 * math.log10((max_val ** 2) / mse)


def flip_key_bit(key_hex: str, bit_pos: int) -> str:
    """Invierte un único bit (0..255) de la clave hexadecimal de 256 bits."""
    val = int(key_hex, 16) ^ (1 << (255 - bit_pos))
    return f"{val:064X}"


def add_salt_and_pepper(cipher: np.ndarray, ratio: float, bit_depth: int = 8) -> np.ndarray:
    """Añade ruido sal y pimienta a un porcentaje (0.0 a 1.0) de píxeles."""
    noisy = cipher.copy()
    max_val = (1 << bit_depth) - 1
    rand = np.random.random(cipher.shape)
    noisy[rand < ratio / 2] = 0
    noisy[(rand >= ratio / 2) & (rand < ratio)] = max_val
    return noisy


def add_data_loss(cipher: np.ndarray, ratio: float) -> np.ndarray:
    """Pone a 0 un cuadrado central equivalente al porcentaje de pérdida (como Fig. 14)."""
    corrupted = cipher.copy()
    H, W = cipher.shape
    side = int(math.sqrt(ratio * H * W))
    if side > 0:
        r0, c0 = (H - side) // 2, (W - side) // 2
        corrupted[r0:r0 + side, c0:c0 + side] = 0
    return corrupted