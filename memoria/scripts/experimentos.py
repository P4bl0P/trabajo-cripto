"""Experimentos propios para la memoria y la presentación.

Usa la implementación de la demo (demo/mie_crypto.py y demo/metrics.py) SIN
modificarla: solo la importa. Genera figuras en memoria/figs/ y un resumen de
resultados numéricos en memoria/tablas/resultados.json.

Uso (desde la raíz del repositorio):
    python memoria/scripts/experimentos.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pydicom
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
try:  # CFB se movió a 'decrepit' en cryptography >= 43
    from cryptography.hazmat.decrepit.ciphers.modes import CFB
except ImportError:  # pragma: no cover
    CFB = modes.CFB
from pydicom.data import get_testdata_file
from skimage.data import shepp_logan_phantom
from skimage.filters import median

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "demo"))
from mie_crypto import decrypt, encrypt  # noqa: E402
from metrics import entropy, flip_key_bit, nbcr, npcr_uaci, psnr  # noqa: E402

FIGS = RAIZ / "memoria" / "figs"
TABLAS = RAIZ / "memoria" / "tablas"
FIGS.mkdir(parents=True, exist_ok=True)
TABLAS.mkdir(parents=True, exist_ok=True)

K1 = "5295BA0009046C9825358AE378554C4258C223090F5D14F06E2993D9145A0C59"  # clave del paper
AES_KEY = bytes.fromhex(K1)
AES_IV = bytes(range(16))

plt.rcParams.update({"font.size": 13, "axes.spines.top": False, "axes.spines.right": False})
AZUL, NARANJA, GRIS = "#2b5c8f", "#d9822b", "#8a8a8a"


# --------------------------------------------------------------------------- imágenes
def cargar_imagenes() -> dict[str, tuple[np.ndarray, int]]:
    ct = pydicom.dcmread(get_testdata_file("CT_small.dcm")).pixel_array.astype(np.int64)
    mr = pydicom.dcmread(get_testdata_file("MR_small.dcm")).pixel_array.astype(np.int64)
    ph = (shepp_logan_phantom()[::2, ::2] * 255).astype(np.int64)
    return {"TAC (16 bits)": (ct, 16), "RM (16 bits)": (mr, 16), "Phantom (8 bits)": (ph, 8)}


def ver(img: np.ndarray) -> np.ndarray:
    a = img.astype(np.float64)
    return (a - a.min()) / (a.max() - a.min()) if a.max() > a.min() else a * 0


# --------------------------------------------------------------------------- AES
def aes(img: np.ndarray, bits: int, modo: str, descifrar: bool) -> np.ndarray:
    dtype = np.uint8 if bits == 8 else np.uint16
    datos = img.astype(dtype).tobytes()
    m = {"CBC": modes.CBC(AES_IV), "CFB": CFB(AES_IV), "ECB": modes.ECB()}[modo]
    c = Cipher(algorithms.AES(AES_KEY), m)
    op = c.decryptor() if descifrar else c.encryptor()
    salida = op.update(datos) + op.finalize()
    return np.frombuffer(salida, dtype=dtype).reshape(img.shape).astype(np.int64)


# --------------------------------------------------------------------------- daños
def sal_pimienta(c: np.ndarray, ratio: float, bits: int, rng: np.random.Generator) -> np.ndarray:
    out = c.copy()
    r = rng.random(c.shape)
    out[r < ratio / 2] = 0
    out[(r >= ratio / 2) & (r < ratio)] = (1 << bits) - 1
    return out


def perdida_1d(c: np.ndarray, ratio: float) -> np.ndarray:
    """Como la Sec. 4.3 del paper: 2D -> 1D, poner a 0 la parte inicial, 1D -> 2D."""
    flat = c.ravel(order="F").copy()
    flat[: int(round(ratio * flat.size))] = 0
    return flat.reshape(c.shape, order="F")


def perdida_central(c: np.ndarray, ratio: float) -> np.ndarray:
    """Como la Fig. 14 del paper: cuadrado central a 0."""
    out = c.copy()
    h, w = c.shape
    lado = int(np.sqrt(ratio * h * w))
    r0, c0 = (h - lado) // 2, (w - lado) // 2
    out[r0:r0 + lado, c0:c0 + lado] = 0
    return out


# --------------------------------------------------------------------------- experimentos
def fig_cifrado(imgs) -> dict:
    """Original / cifrada / descifrada + histogramas (análogo a Figs. 8-9)."""
    res = {}
    fig, ax = plt.subplots(len(imgs), 4, figsize=(11, 2.6 * len(imgs)))
    for fila, (nombre, (img, bits)) in enumerate(imgs.items()):
        c = encrypt(img, K1, bits, "MA")
        d = decrypt(c, K1, bits, "MA")
        res[nombre] = {
            "tam": list(img.shape),
            "H_plana": entropy(img, bits),
            "H_MA": entropy(c, bits),
            "H_BX": entropy(encrypt(img, K1, bits, "BX"), bits),
            "exacto": bool(np.array_equal(img, d)),
        }
        ax[fila, 0].imshow(ver(img), cmap="gray"); ax[fila, 0].set_title(f"{nombre}: original")
        ax[fila, 1].hist(img.ravel(), bins=256, range=(0, 1 << bits), color=AZUL)
        ax[fila, 1].set_title(f"Histograma (H = {res[nombre]['H_plana']:.2f})")
        ax[fila, 2].imshow(ver(c), cmap="gray"); ax[fila, 2].set_title("Cifrada (MIE-MA)")
        ax[fila, 3].hist(c.ravel(), bins=256, range=(0, 1 << bits), color=NARANJA)
        ax[fila, 3].set_title(f"Histograma (H = {res[nombre]['H_MA']:.4f})")
        for k in (0, 2):
            ax[fila, k].axis("off")
        for k in (1, 3):
            ax[fila, k].set_yticks([]); ax[fila, k].set_xticks([])
    fig.tight_layout()
    fig.savefig(FIGS / "cifrado_histogramas.pdf")
    plt.close(fig)
    return res


def fig_problema_aes(img: np.ndarray, bits: int) -> None:
    """AES-CBC/CFB frente a MIE-MA con un 2 % de pérdida de datos central."""
    casos = []
    for nombre in ("CBC", "CFB"):
        c = aes(img, bits, nombre, False)
        casos.append((f"AES-{nombre}", aes(perdida_central(c, 0.02), bits, nombre, True)))
    c = encrypt(img, K1, bits, "MA")
    d_mie = decrypt(perdida_central(c, 0.02), K1, bits, "MA")
    casos.append(("MIE-MA", d_mie))
    casos.append(("MIE-MA + mediana 3×3", median(d_mie, np.ones((3, 3), dtype=bool)).astype(np.int64)))

    fig, ax = plt.subplots(1, 4, figsize=(12, 3.6))
    for a, (t, d) in zip(ax, casos):
        a.imshow(ver(np.clip(d, img.min(), img.max())), cmap="gray")
        a.set_title(f"{t}\nPSNR = {psnr(img, d, bits):.1f} dB")
        a.axis("off")
    fig.tight_layout()
    fig.savefig(FIGS / "aes_vs_mie_perdida.pdf")
    plt.close(fig)


def exp_clave(img: np.ndarray, bits: int) -> dict:
    """NBCR al cambiar cada uno de los 256 bits de la clave (análogo a Fig. 10)."""
    pos = np.arange(256)
    nb_c, nb_d = [], []
    c1 = encrypt(img, K1, bits, "MA")
    d1 = decrypt(c1, K1, bits, "MA")
    for b in pos:
        k2 = flip_key_bit(K1, int(b))
        np.random.seed(7); ca = encrypt(img, K1, bits, "MA")
        np.random.seed(7); cb = encrypt(img, k2, bits, "MA")  # mismo borde aleatorio
        nb_c.append(nbcr(ca, cb, bits))
        nb_d.append(nbcr(d1, decrypt(c1, k2, bits, "MA"), bits))
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.4), sharey=True)
    for a, y, t in ((ax[0], nb_c, "Cifrado: NBCR(C1, C2)"), (ax[1], nb_d, "Descifrado: NBCR(D1, D2)")):
        a.plot(pos, y, color=AZUL, lw=0.9)
        a.axhline(50, color=GRIS, ls="--", lw=0.8)
        a.set_ylim(45, 55); a.set_xlim(0, 255)
        a.set_xlabel("Bit de la clave modificado"); a.set_title(t)
    ax[0].set_ylabel("NBCR (%)")
    fig.tight_layout()
    fig.savefig(FIGS / "sensibilidad_clave.pdf")
    plt.close(fig)
    return {"NBCR_C_min": min(nb_c), "NBCR_C_max": max(nb_c),
            "NBCR_D_min": min(nb_d), "NBCR_D_max": max(nb_d)}


def exp_diferencial(img: np.ndarray, bits: int) -> dict:
    """CPA y diferencial; y control: diferencial con el borde aleatorio fijado."""
    c1 = encrypt(img, K1, bits, "MA")
    c2 = encrypt(img, K1, bits, "MA")
    mod = img.copy(); mod[img.shape[0] // 2, img.shape[1] // 2] ^= 1
    npcr, uaci = npcr_uaci(c1, encrypt(mod, K1, bits, "MA"), bits)
    # Control: mismo borde aleatorio en las dos ejecuciones -> mide solo la difusión
    res_fijo = {}
    for modo in ("MA", "BX"):
        np.random.seed(3); a = encrypt(img, K1, bits, modo)
        np.random.seed(3); b = encrypt(mod, K1, bits, modo)
        res_fijo[modo] = npcr_uaci(a, b, bits)
    return {"NBCR_mismaP_mismaK": nbcr(c1, c2, bits), "NPCR": npcr, "UACI": uaci,
            "NPCR_UACI_borde_fijo": res_fijo}


def exp_robustez(img: np.ndarray, bits: int) -> dict:
    rng = np.random.default_rng(0)
    esquemas = {
        "MIE-MA": (lambda p: encrypt(p, K1, bits, "MA"), lambda c: decrypt(c, K1, bits, "MA")),
        "MIE-BX": (lambda p: encrypt(p, K1, bits, "BX"), lambda c: decrypt(c, K1, bits, "BX")),
        "AES-CBC": (lambda p: aes(p, bits, "CBC", False), lambda c: aes(c, bits, "CBC", True)),
        "AES-CFB": (lambda p: aes(p, bits, "CFB", False), lambda c: aes(c, bits, "CFB", True)),
        "AES-ECB": (lambda p: aes(p, bits, "ECB", False), lambda c: aes(c, bits, "ECB", True)),
    }
    pct = [0.005, 0.01, 0.05, 0.1, 0.5, 1, 5]
    out = {"pct": pct, "ruido": {}, "perdida": {}}
    for n, (enc, dec) in esquemas.items():
        c = enc(img)
        out["ruido"][n] = [psnr(img, dec(sal_pimienta(c, p / 100, bits, rng)), bits) for p in pct]
        out["perdida"][n] = [psnr(img, dec(perdida_1d(c, p / 100)), bits) for p in pct]
    return out


def exp_tiempos(bits_img: dict) -> dict:
    """Tiempo de cifrado (s) en Python frente a AES (C, OpenSSL). Solo tendencias."""
    out = {}
    rng = np.random.default_rng(0)
    for lado in (64, 128, 256):
        img = rng.integers(0, 1 << 16, size=(lado, lado))
        fila = {}
        for n, f in (("MIE-MA", lambda: encrypt(img, K1, 16, "MA")),
                     ("MIE-BX", lambda: encrypt(img, K1, 16, "BX")),
                     ("AES-CBC", lambda: aes(img, 16, "CBC", False))):
            t0 = time.perf_counter(); f(); fila[n] = time.perf_counter() - t0
        out[f"{lado}x{lado}x16"] = fila
    return out


def main() -> None:
    np.random.seed(2026)  # resultados reproducibles (el marco aleatorio usa np.random)
    imgs = cargar_imagenes()
    ct, bits = imgs["TAC (16 bits)"]
    res = {"cifrado": fig_cifrado(imgs)}
    fig_problema_aes(ct, bits)
    res["clave"] = exp_clave(imgs["RM (16 bits)"][0], 16)
    res["diferencial"] = exp_diferencial(ct, bits)
    res["robustez"] = exp_robustez(ct, bits)
    res["tiempos"] = exp_tiempos(imgs)
    (TABLAS / "resultados.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
