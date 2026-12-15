import numpy as np


def entropy(img, bits=8):
    arr = np.asarray(img, dtype=np.int64).ravel()
    hist, _ = np.histogram(arr, bins=256, range=(0, 1 << bits))
    probs = hist[hist > 0] / arr.size
    return float(-np.sum(probs * np.log2(probs)))


def flip_key_bit(key_hex, bit_pos):
    cleaned = key_hex.strip()
    if bit_pos < 0 or bit_pos >= 256:
        raise ValueError("La posicion del bit debe estar entre 0 y 255.")
    val = int(cleaned, 16)
    flipped = val ^ (1 << (255 - bit_pos))
    return f"{flipped:064X}"


def nbcr(img1, img2, bits=8):
    a = np.asarray(img1, dtype=np.int64)
    b = np.asarray(img2, dtype=np.int64)
    xor_val = np.bitwise_xor(a, b)
    diff_bits = 0
    for shift in range(bits):
        diff_bits += int(np.count_nonzero((xor_val >> shift) & 1))
    total_bits = a.size * bits
    return float(100.0 * diff_bits / total_bits)


def npcr_uaci(img1, img2, bits=8):
    a = np.asarray(img1, dtype=np.int64)
    b = np.asarray(img2, dtype=np.int64)
    max_val = float((1 << bits) - 1)
    npcr_val = float(100.0 * np.count_nonzero(a != b) / a.size)
    uaci_val = float(100.0 * np.mean(np.abs(a - b)) / max_val)
    return npcr_val, uaci_val


def psnr(orig, dec, bits=8):
    a = np.asarray(orig, dtype=np.float64)
    b = np.asarray(dec, dtype=np.float64)
    mse = float(np.mean((a - b) ** 2))
    if mse == 0.0:
        return float("inf")
    max_val = float((1 << bits) - 1)
    return float(10.0 * np.log10((max_val ** 2) / mse))


def add_salt_pepper(cipher, ratio, bits=8, seed=None):
    rng = np.random.default_rng(seed)
    out = np.asarray(cipher, dtype=np.int64).copy()
    mask = rng.random(out.shape)
    out[mask < (ratio / 2.0)] = 0
    out[(mask >= (ratio / 2.0)) & (mask < ratio)] = (1 << bits) - 1
    return out


def crop_center(cipher, ratio):
    out = np.asarray(cipher, dtype=np.int64).copy()
    h, w = out.shape
    side = int(np.sqrt(ratio * h * w))
    if side < 1 and ratio > 0:
        side = 1
    r0 = (h - side) // 2
    c0 = (w - side) // 2
    out[r0:r0 + side, c0:c0 + side] = 0
    return out
