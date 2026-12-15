import secrets
import time
import matplotlib.pyplot as plt
import numpy as np
import pydicom
import streamlit as st
from PIL import Image
from pydicom.data import get_testdata_file
from skimage.data import shepp_logan_phantom
from skimage.filters import median

from metrics import (
    add_salt_pepper,
    crop_center,
    entropy,
    flip_key_bit,
    nbcr,
    npcr_uaci,
    psnr,
)
from mie_crypto import decrypt, encrypt, is_valid_key


DEFAULT_KEY = "5295BA0009046C9825358AE378554C4258C223090F5D14F06E2993D9145A0C59"


def to_display(img, ref=None):
    arr = np.asarray(img, dtype=np.float64)
    base = np.asarray(ref, dtype=np.float64) if ref is not None else arr
    lo, hi = float(base.min()), float(base.max())
    if hi <= lo:
        return np.zeros_like(arr)
    return np.clip((arr - lo) / (hi - lo), 0.0, 1.0)


@st.cache_data
def load_sample_image(choice):
    if choice == "TAC Pulmonar (DICOM 16 bits)":
        ds = pydicom.dcmread(get_testdata_file("CT_small.dcm"))
        arr = ds.pixel_array.astype(np.int64)
        if arr.min() < 0:
            arr = arr - arr.min()
        return np.clip(arr, 0, 65535), 16
    if choice == "Resonancia Magnética (DICOM 16 bits)":
        ds = pydicom.dcmread(get_testdata_file("MR_small.dcm"))
        arr = ds.pixel_array.astype(np.int64)
        if arr.min() < 0:
            arr = arr - arr.min()
        return np.clip(arr, 0, 65535), 16
    phantom = (shepp_logan_phantom()[::2, ::2] * 255).astype(np.int64)
    return phantom, 8


def load_uploaded_image(uploaded_file):
    name = uploaded_file.name.lower()
    if name.endswith(".dcm"):
        ds = pydicom.dcmread(uploaded_file)
        arr = ds.pixel_array.astype(np.int64)
        if arr.min() < 0:
            arr = arr - arr.min()
        bits = 16 if int(getattr(ds, "BitsAllocated", 16)) > 8 else 8
        max_val = (1 << bits) - 1
        return np.clip(arr, 0, max_val), bits

    pil_img = Image.open(uploaded_file).convert("L")
    pil_img.thumbnail((256, 256))
    return np.asarray(pil_img, dtype=np.int64), 8


def plot_histogram(data, bits, title, color):
    fig, ax = plt.subplots(figsize=(5.2, 2.7))
    ax.hist(np.asarray(data).ravel(), bins=256, range=(0, 1 << bits), color=color)
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("Nivel de intensidad", fontsize=9)
    ax.set_ylabel("Frecuencia", fontsize=9)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    return fig


st.set_page_config(
    page_title="MIE — Cifrado de Imágenes Médicas",
    layout="wide",
)

st.title("Cifrado de Imágenes Médicas (MIE-MA / MIE-BX)")
st.caption(
    "Implementación interactiva del esquema de Hua, Yi y Zhou (Signal Processing, 2018) "
    "con high-speed scrambling y pixel adaptive diffusion."
)

with st.expander("¿Cómo funciona esta demostración? (Guía rápida en 3 pasos)"):
    st.markdown(
        "- **Paso 1 (Barra lateral):** Elige una imagen médica de ejemplo (8 o 16 bits) o sube la tuya, "
        "selecciona la variante de difusión (**MIE-MA** con suma modular o **MIE-BX** con XOR) y define una clave de 256 bits.\n"
        "- **Pestaña 1 — Cifrado e histogramas:** Comprueba cómo la imagen se transforma en ruido uniforme "
        "con entropía cercana a 8 y se recupera sin pérdida bit a bit.\n"
        "- **Pestaña 2 — Pruebas de seguridad:** Altera un solo bit de la clave (NBCR ≈ 50 %) o simula "
        "ataques de texto claro elegido y diferencial (NPCR y UACI).\n"
        "- **Pestaña 3 — Robustez:** Simula ruido o pérdida de datos durante el envío y observa cómo "
        "el esquema dispersa los errores en píxeles sueltos en lugar de perder regiones enteras."
    )

if "key_hex" not in st.session_state:
    st.session_state.key_hex = DEFAULT_KEY

with st.sidebar:
    st.header("Configuración")

    st.subheader("1. Imagen médica")
    source_options = [
        "TAC Pulmonar (DICOM 16 bits)",
        "Resonancia Magnética (DICOM 16 bits)",
        "Maniquí Shepp-Logan (8 bits)",
        "Subir imagen propia (.dcm, .png, .jpg)",
    ]
    selected_source = st.selectbox(
        "Selecciona la imagen de entrada",
        source_options,
        help="El algoritmo trabaja directamente sobre el valor entero de cada píxel, tenga 8 o 16 bits.",
    )

    uploaded = None
    if selected_source == "Subir imagen propia (.dcm, .png, .jpg)":
        uploaded = st.file_uploader("Archivo de imagen", type=["dcm", "png", "jpg", "jpeg"])

    st.subheader("2. Variante de difusión")
    variant_label = st.radio(
        "Operación de difusión",
        ["MIE-MA (Suma modular — software)", "MIE-BX (XOR bit a bit — hardware)"],
        help="MIE-MA usa suma módulo 2^b; MIE-BX usa XOR sobre el píxel completo.",
    )
    mode = "MA" if "MIE-MA" in variant_label else "BX"

    st.subheader("3. Clave secreta (256 bits)")
    if st.button("Generar clave aleatoria nueva", use_container_width=True):
        st.session_state.key_hex = secrets.token_hex(32).upper()

    key_input = st.text_input(
        "Clave en hexadecimal (64 dígitos)",
        key="key_hex",
        max_chars=64,
    ).strip()

    st.caption(f"Longitud actual: {len(key_input)} / 64 caracteres hexadecimales")

if selected_source == "Subir imagen propia (.dcm, .png, .jpg)":
    if uploaded is None:
        st.info("Sube un fichero .dcm, .png o .jpg en la barra lateral para comenzar.")
        st.stop()
    img, bits = load_uploaded_image(uploaded)
else:
    img, bits = load_sample_image(selected_source)

with st.sidebar:
    st.divider()
    h, w = img.shape
    st.markdown(
        f"**Dimensiones originales:** {h} × {w} px  \n"
        f"**Profundidad:** {bits} bits/píxel  \n"
        f"**Tamaño cifrado (+marco):** {h + 2} × {w + 2} px"
    )

if not is_valid_key(key_input):
    st.error("La clave secreta debe tener exactamente 64 caracteres hexadecimales (0–9, A–F).")
    st.stop()

t0 = time.perf_counter()
cipher = encrypt(img, key_input, bits=bits, mode=mode)
enc_time = time.perf_counter() - t0

t1 = time.perf_counter()
decrypted = decrypt(cipher, key_input, bits=bits, mode=mode)
dec_time = time.perf_counter() - t1

tab1, tab2, tab3 = st.tabs([
    "1. Cifrado e histogramas",
    "2. Pruebas de seguridad",
    "3. Robustez frente a daños",
])

with tab1:
    st.write(
        "Comparación visual y estadística entre la imagen médica original, "
        "el texto cifrado (con marco aleatorio añadido) y la imagen recuperada."
    )

    col1, col2, col3 = st.columns(3)
    col1.image(
        to_display(img),
        caption=f"Original ({img.shape[0]}×{img.shape[1]} px, {bits} bits)",
        use_container_width=True,
    )
    col2.image(
        to_display(cipher),
        caption=f"Cifrada con {variant_label.split()[0]} ({cipher.shape[0]}×{cipher.shape[1]} px)",
        use_container_width=True,
    )
    col3.image(
        to_display(decrypted, ref=img),
        caption="Descifrada (sin marco)",
        use_container_width=True,
    )

    h_orig = entropy(img, bits)
    h_ciph = entropy(cipher, bits)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Tiempo de cifrado", f"{enc_time * 1000:.1f} ms")
    m2.metric("Tiempo de descifrado", f"{dec_time * 1000:.1f} ms")
    m3.metric(
        "Entropía original",
        f"{h_orig:.4f}",
        help="Mide la dispersión de niveles de gris (máximo teórico = 8,0).",
    )
    m4.metric(
        "Entropía cifrada (máx. 8)",
        f"{h_ciph:.4f}",
        delta=f"{h_ciph - h_orig:+.4f}",
        help="Un valor cercano a 8 indica un histograma prácticamente uniforme.",
    )

    if np.array_equal(img, decrypted):
        st.success("Descifrado exacto sin pérdida: la imagen recuperada coincide bit a bit con la original.")
    else:
        st.error("Atención: la imagen descifrada no coincide con la original.")

    st.subheader("Distribución de intensidades (histogramas)")
    hc1, hc2 = st.columns(2)
    hc1.pyplot(
        plot_histogram(img, bits, f"Histograma original (H = {h_orig:.2f})", "#2b5c8f"),
        use_container_width=True,
    )
    hc2.pyplot(
        plot_histogram(cipher, bits, f"Histograma cifrado (H = {h_ciph:.4f})", "#d9822b"),
        use_container_width=True,
    )

with tab2:
    st.subheader("A. Sensibilidad de la clave (efecto avalancha)")
    st.write(
        "Invierte un único bit de la clave de 256 bits y comprueba que el descifrado "
        "se convierte en ruido sin relación con la imagen original (NBCR ideal ≈ 50 %)."
    )

    bit_pos = st.slider(
        "Posición del bit de la clave a invertir (0 – 255)",
        min_value=0,
        max_value=255,
        value=0,
    )
    altered_key = flip_key_bit(key_input, bit_pos)
    wrong_dec = decrypt(cipher, altered_key, bits=bits, mode=mode)
    nbcr_key = nbcr(decrypted, wrong_dec, bits=bits)

    st.caption(f"Clave alterada (bit {bit_pos} invertido): `{altered_key}`")

    sc1, sc2, sc3 = st.columns([1.2, 1.2, 1])
    sc1.image(
        to_display(decrypted, ref=img),
        caption="Descifrado con clave correcta",
        use_container_width=True,
    )
    sc2.image(
        to_display(wrong_dec),
        caption=f"Descifrado con 1 bit erróneo (bit {bit_pos})",
        use_container_width=True,
    )
    with sc3:
        st.metric(
            "NBCR (bits distintos)",
            f"{nbcr_key:.2f} %",
            delta=f"{nbcr_key - 50.0:+.2f} % vs ideal (50 %)",
            help="Porcentaje de bits distintos entre ambos descifrados.",
        )
        if 48.0 <= nbcr_key <= 52.0:
            st.success("Sensibilidad correcta: cambiar 1 bit destruye por completo la recuperación.")

    st.divider()
    st.subheader("B. Pruebas frente a ataques (CPA y diferencial)")
    st.write(
        "Compara dos cifrados de la misma imagen con la misma clave (resistencia a texto claro elegido) "
        "y dos cifrados tras cambiar 1 bit del píxel central de la imagen (NPCR y UACI)."
    )

    if st.button("Ejecutar pruebas de ataque", type="primary"):
        cipher_again = encrypt(img, key_input, bits=bits, mode=mode)
        nbcr_cpa = nbcr(cipher, cipher_again, bits=bits)

        modified_img = img.copy()
        modified_img[img.shape[0] // 2, img.shape[1] // 2] ^= 1
        cipher_diff = encrypt(modified_img, key_input, bits=bits, mode=mode)
        npcr_val, uaci_val = npcr_uaci(cipher, cipher_diff, bits=bits)

        ac1, ac2, ac3 = st.columns(3)
        ac1.metric(
            "NBCR (misma P y misma K)",
            f"{nbcr_cpa:.2f} %",
            help="Ideal: ~50 %. Gracias al marco aleatorio nuevo en cada cifrado.",
        )
        ac2.metric(
            "NPCR (1 bit distinto en P)",
            f"{npcr_val:.4f} %",
            help="Porcentaje de píxeles que cambian en el texto cifrado (ideal: ~100 %).",
        )
        ac3.metric(
            "UACI (1 bit distinto en P)",
            f"{uaci_val:.2f} %",
            help="Diferencia media de intensidad entre ambos cifrados (ideal: ~33,33 %).",
        )

with tab3:
    st.subheader("Simulación de ruido y pérdida de datos en el texto cifrado")
    st.write(
        "Gracias a la difusión asimétrica, cada píxel cifrado dañado afecta solo a unos "
        "pocos píxeles dispersos al descifrar, evitando perder regiones anatómicas enteras."
    )

    rc_ctrl1, rc_ctrl2 = st.columns(2)
    with rc_ctrl1:
        damage_type = st.radio(
            "Tipo de daño sobre el texto cifrado",
            [
                "Ruido sal y pimienta (píxeles aleatorios)",
                "Pérdida de datos (recorte central a 0)",
            ],
        )
    with rc_ctrl2:
        damage_pct = st.slider(
            "Porcentaje de píxeles cifrados dañados (%)",
            min_value=0.1,
            max_value=10.0,
            value=2.0,
            step=0.1,
        )
        apply_median = st.checkbox(
            "Aplicar filtro de mediana 3×3 al descifrar (postprocesado)",
            value=False,
            help="Limpia los puntos sueltos dispersos tras el descifrado.",
        )

    if "Ruido" in damage_type:
        damaged_cipher = add_salt_pepper(cipher, damage_pct / 100.0, bits=bits, seed=42)
    else:
        damaged_cipher = crop_center(cipher, damage_pct / 100.0)

    recovered = decrypt(damaged_cipher, key_input, bits=bits, mode=mode)
    if apply_median:
        recovered = median(recovered, np.ones((3, 3), dtype=bool)).astype(np.int64)

    psnr_val = psnr(img, recovered, bits=bits)

    dc1, dc2 = st.columns(2)
    dc1.image(
        to_display(damaged_cipher),
        caption=f"Texto cifrado dañado ({damage_pct:.1f} %)",
        use_container_width=True,
    )
    cap_suffix = " + filtro mediana 3×3" if apply_median else ""
    dc2.image(
        to_display(recovered, ref=img),
        caption=f"Imagen descifrada{cap_suffix} (PSNR = {psnr_val:.2f} dB)",
        use_container_width=True,
    )

    st.metric(
        "Calidad recuperada (PSNR)",
        f"{psnr_val:.2f} dB",
        help="Cuanto mayor es el PSNR, más fiel es la imagen recuperada respecto a la original.",
    )
