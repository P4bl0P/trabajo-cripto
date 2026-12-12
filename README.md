# Cifrado de Imágenes Médicas mediante *High-Speed Scrambling* y *Pixel Adaptive Diffusion*

Trabajo para la asignatura de **Criptografía** basado en el artículo científico de Z. Hua, S. Yi y Y. Zhou (2018), *"Medical image encryption using high-speed scrambling and pixel adaptive diffusion"* (*Signal Processing*, 144, 134–144).

## Estructura del repositorio

```text
.
├── demo/                # Aplicación web interactiva (Streamlit)
│   ├── app.py           # Interfaz gráfica
│   ├── mie_crypto.py    # Implementación de MIE-BX y MIE-MA
│   ├── metrics.py       # Métricas de seguridad y robustez
│   └── requirements.txt # Dependencias de Python
├── memoria/             # Memoria del trabajo (fuentes y PDF final)
└── presentacion/        # Diapositivas de la exposición (fuentes y PDF final)
```

## ¿Qué incluye la demo?

La aplicación web permite probar en directo las dos variantes propuestas en el artículo (**MIE-MA** para software y **MIE-BX** para hardware) sobre imágenes médicas reales (DICOM de 16 bits, Phantom de 8 bits o imágenes propias):

1. **Cifrado, descifrado e histogramas:** Comparación visual, tiempos de ejecución, entropía de la información y verificación de descifrado sin pérdida.
2. **Pruebas de seguridad:**
   - Sensibilidad de la clave de 256 bits (alteración de 1 bit y cálculo de NBCR).
   - Resistencia a ataques de texto plano elegido (CPA) mediante inserción aleatoria.
   - Resistencia a ataques diferenciales (cálculo de NPCR y UACI).
3. **Robustez frente a interferencias:** Simulación de ruido *sal y pimienta* y pérdida de datos (recorte central) con medición de calidad mediante PSNR.

## Instalación y ejecución de la demo

**Requisitos previos:** Python 3.10 o superior.

1. Clonar el repositorio y entrar en la carpeta de la demo:
   ```bash
   git clone https://github.com/P4bl0P/trabajo-cripto.git
   cd trabajo-cripto/demo
   ```

2. Instalar las dependencias (se recomienda usar un entorno virtual o Conda):
   ```bash
   pip install -r requirements.txt
   ```

3. Ejecutar la aplicación:
   ```bash
   streamlit run app.py
   ```

4. Abrir el navegador en `http://localhost:8501`.

## Autores

- Pablo Pérez Mojarro
- Alejandro León Martín Lama
