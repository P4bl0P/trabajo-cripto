import secrets
import time
import matplotlib.pyplot as plt
import numpy as np
import pydicom
from pydicom.data import get_testdata_file
from PIL import Image
from skimage.data import shepp_logan_phantom
import streamlit as st

from mie_crypto import decrypt, encrypt
from metrics import (
    add_data_loss, add_salt_and_pepper, entropy,
    flip_key_bit, nbcr, npcr_uaci, psnr,
)

st.set_page_config(page_title="Demo MIE-BX / MIE-MA", layout="wide")
DEFAULT_KEY = "5295BA0009046C9825358AE378554C4258C223090F5D14F06E2993D9145A0C59"


def to_display(img: np.ndarray, ref: np.ndarray | None = None) -> np.ndarray:
    """Normaliza la imagen a [0, 1] usando el rango de referencia si se indica."""
    arr = img.astype(np.float64)
    base = ref.astype(np.float64) if ref is not None else arr
    lo, hi = base.min(), base.max()
    if hi <= lo:
        return np.zeros_like(arr)
    return np.clip((arr - lo) / (hi - lo), 0.0, 1.0)


def plot_histogram(img: np.ndarray, bit_depth: int, title: str):
    """Dibuja el histograma de intensidades (como en las Figs. 8 y 9 del paper)."""
    fig, ax = plt.subplots(figsize=(4.5, 2.5))
    ax.hist(img.ravel(), bins=256, range=(0, 1 << bit_depth), color="#2b5c8f")
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("Nivel de intensidad")
    ax.set_ylabel("Píxeles")
    plt.tight_layout()
    return fig


@st.cache_data
def load_sample_image(choice: str) -> tuple[np.ndarray, int]:
    """Carga imágenes médicas de prueba (DICOM 16-bit o Phantom 8-bit)."""
    if choice == "TAC Pulmonar (DICOM 16-bit)":
        arr = pydicom.dcmread(get_testdata_file("CT_small.dcm")).pixel_array.astype(np.int64)
        return np.clip(arr - min(0, arr.min()), 0, 65535), 16
    if choice == "Resonancia Magnética (DICOM 16-bit)":
        arr = pydicom.dcmread(get_testdata_file("MR_small.dcm")).pixel_array.astype(np.int64)
        return np.clip(arr - min(0, arr.min()), 0, 65535), 16
    # Escáner cerebral Shepp-Logan (reducido a 200x200 para que sea instantáneo)
    arr = (shepp_logan_phantom()[::2, ::2] * 255).astype(np.int64)
    return arr, 8


# --- BARRA LATERAL ---
st.sidebar.title("Configuración")
source = st.sidebar.selectbox(
    "Imagen médica",
    ["TAC Pulmonar (DICOM 16-bit)", "Resonancia Magnética (DICOM 16-bit)",
     "Escáner Cerebral Phantom (8-bit)", "Subir imagen propia"],
)

if source == "Subir imagen propia":
    uploaded = st.sidebar.file_uploader("Sube .dcm, .png o .jpg", type=["dcm", "png", "jpg", "jpeg"])
    if uploaded is None:
        st.info("Sube una imagen en la barra lateral o elige una de ejemplo.")
        st.stop()
    if uploaded.name.lower().endswith(".dcm"):
        arr = pydicom.dcmread(uploaded).pixel_array.astype(np.int64)
        img, bit_depth = np.clip(arr - min(0, arr.min()), 0, 65535), 16
    else:
        pil_img = Image.open(uploaded).convert("L")
        pil_img.thumbnail((256, 256))
        img, bit_depth = np.array(pil_img, dtype=np.int64), 8
else:
    img, bit_depth = load_sample_image(source)

mode = st.sidebar.radio(
    "Variante de difusión",
    ["MA", "BX"],
    format_func=lambda m: "MIE-MA (Aritmética Modular - Software)" if m == "MA" else "MIE-BX (XOR - Hardware)",
)

if "key_hex" not in st.session_state:
    st.session_state.key_hex = DEFAULT_KEY

if st.sidebar.button("Generar clave aleatoria (256 bits)"):
    st.session_state.key_hex = secrets.token_hex(32).upper()

key_hex = st.sidebar.text_input("Clave secreta (64 hex)", value=st.session_state.key_hex).strip().upper()
if len(key_hex) != 64 or any(c not in "0123456789ABCDEF" for c in key_hex):
    st.sidebar.error("La clave debe tener exactamente 64 caracteres hexadecimales.")
    st.stop()

st.sidebar.caption(f"Dimensiones: {img.shape[0]}×{img.shape[1]} px | Profundidad: {bit_depth} bits")

# --- TÍTULO Y PESTAÑAS ---
st.title("Cifrado de Imágenes Médicas (Hua et al., 2018)")
tab1, tab2, tab3 = st.tabs(["1. Cifrado e Histogramas", "2. Pruebas de Seguridad", "3. Robustez (Ruido y Pérdida)"])

# Cifrado y descifrado base
t0 = time.perf_counter()
cipher = encrypt(img, key_hex, bit_depth, mode)
t_enc = time.perf_counter() - t0

t0 = time.perf_counter()
decrypted = decrypt(cipher, key_hex, bit_depth, mode)
t_dec = time.perf_counter() - t0

# --- PESTAÑA 1: CIFRADO E HISTOGRAMAS ---
with tab1:
    c1, c2, c3 = st.columns(3)
    c1.image(to_display(img), caption="Imagen Original (P)", use_container_width=True)
    c2.image(to_display(cipher), caption=f"Imagen Cifrada (C) - MIE-{mode}", use_container_width=True)
    c3.image(to_display(decrypted), caption="Imagen Descifrada (D)", use_container_width=True)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Tiempo cifrado", f"{t_enc:.3f} s")
    m2.metric("Tiempo descifrado", f"{t_dec:.3f} s")
    m3.metric("Entropía Original", f"{entropy(img, bit_depth):.4f}")
    m4.metric("Entropía Cifrada (máx 8.0)", f"{entropy(cipher, bit_depth):.4f}")

    st.success("Descifrado exacto sin pérdida (P == D)" if np.array_equal(img, decrypted) else "Error al descifrar")

    h1, h2 = st.columns(2)
    h1.pyplot(plot_histogram(img, bit_depth, "Histograma Original"))
    h2.pyplot(plot_histogram(cipher, bit_depth, "Histograma Cifrado (Uniforme)"))

# --- PESTAÑA 2: PRUEBAS DE SEGURIDAD ---
with tab2:
    st.subheader("Sensibilidad de la clave (cambiar 1 solo bit)")
    bit_pos = st.slider("Posición del bit a alterar en la clave (0–255)", 0, 255, 0)
    wrong_key = flip_key_bit(key_hex, bit_pos)
    wrong_dec = decrypt(cipher, wrong_key, bit_depth, mode)
    nbcr_key = nbcr(decrypted, wrong_dec, bit_depth)

    k1, k2 = st.columns(2)
    k1.image(to_display(wrong_dec), caption=f"Descifrado con clave alterada en el bit {bit_pos}", use_container_width=True)
    k2.metric("NBCR frente al descifrado correcto (ideal ≈ 50%)", f"{nbcr_key:.2f}%")
    k2.info("Cambiar un único bit de la clave de 256 bits destruye por completo la imagen recuperada.")

    st.divider()
    st.subheader("Resistencia a Texto Plano Elegido (CPA) y Ataque Diferencial")
    if st.button("Ejecutar pruebas de ataque"):
        # 1) CPA: misma imagen y misma clave -> debe dar cifrado distinto por el borde aleatorio
        cipher_again = encrypt(img, key_hex, bit_depth, mode)
        nbcr_cpa = nbcr(cipher, cipher_again, bit_depth)

        # 2) Diferencial: cambiar 1 bit en el píxel central de la imagen original
        img_mod = img.copy()
        img_mod[img.shape[0] // 2, img.shape[1] // 2] ^= 1
        cipher_mod = encrypt(img_mod, key_hex, bit_depth, mode)
        npcr_val, uaci_val = npcr_uaci(cipher, cipher_mod, bit_depth)

        a1, a2, a3 = st.columns(3)
        a1.metric("NBCR mismo P y misma K (ideal ≈ 50%)", f"{nbcr_cpa:.2f}%")
        a2.metric("NPCR (cambio de píxeles)", f"{npcr_val:.4f}%")
        a3.metric("UACI (cambio de intensidad)", f"{uaci_val:.4f}%")
        st.caption("Gracias a la inserción de datos aleatorios, cada cifrado es único aunque se repita imagen y clave.")

# --- PESTAÑA 3: ROBUSTEZ ---
with tab3:
    attack_type = st.radio("Tipo de interferencia en la imagen cifrada", ["Ruido Sal y Pimienta", "Pérdida de datos (recorte central)"], horizontal=True)
    ratio_pct = st.slider("Porcentaje afectado (%)", 0.1, 10.0, 2.0, step=0.1)

    if attack_type == "Ruido Sal y Pimienta":
        corrupted = add_salt_and_pepper(cipher, ratio_pct / 100.0, bit_depth)
    else:
        corrupted = add_data_loss(cipher, ratio_pct / 100.0)

    recovered = decrypt(corrupted, key_hex, bit_depth, mode)
    psnr_val = psnr(img, recovered, bit_depth)

    r1, r2 = st.columns(2)
    r1.image(to_display(corrupted), caption=f"Imagen Cifrada dañada ({ratio_pct:.1f}%)", use_container_width=True)
    r2.image(to_display(recovered, ref=img), caption=f"Imagen Descifrada (PSNR = {psnr_val:.2f} dB)", use_container_width=True)
    st.info("Por la difusión asimétrica, cada píxel cifrado dañado solo afecta a 2 píxeles al descifrar, manteniendo la imagen legible.")