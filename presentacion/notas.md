# Guion de la exposición (unos 19 minutos)

Diapositivas: `slides.pdf`, generado con `tectonic slides.tex` desde esta carpeta.
Las figuras salen de `../memoria/figs/` y se regeneran con `python memoria/scripts/experimentos.py` desde la raíz del repositorio. Los números de las tablas están en `memoria/tablas/resultados.json`.

Los números de página son los del pie de las diapositivas.

| Pág. | Diapositiva | Min | Idea clave que hay que decir |
|---|---|---|---|
| 1 | Portada | 0,3 | Presentar el grupo y el paper (Hua, Yi y Zhou, *Signal Processing*, 2018). |
| 2 | Índice | 0,5 | «Os vamos a contar…»: anunciar los 7 bloques. |
| 3 | Imágenes médicas sensibles | 1,2 | Datos de salud = categoría especial del RGPD. Caso ProPublica 2019: 187 servidores sin protección en EE. UU., con datos de más de 5 millones de pacientes. Una TAC tiene 12–16 bits por píxel, no 8. |
| 4 | El problema | 1,2 | Dos requisitos: eficiencia con cualquier profundidad de bits y robustez. Señalar la figura: con AES se pierde **toda** la región. |
| 5 | Visión general | 1,2 | SPN de 2 rondas; trabaja a nivel de píxel; BX es para hardware y MA para software. |
| 6 | Clave, LSS e inserción aleatoria | 1,5 | 256 bits → dos estados $(X_0^i, r^i)$ que generan S y Q. No explicar el caos: ya se vio en clase. El marco aleatorio es nuevo en cada cifrado y al descifrar se quita. |
| 7 | Ejemplo 4×4 | 2 | Explicar brevemente cómo salen S, I y J y luego seguir **un** color de principio a fin (p. ej. el rojo: desplazamiento 2). Filas y columnas se mezclan a la vez. |
| 8 | Difusión | 1,2 | Orden por columnas; cada píxel depende del anterior ya cifrado. Se opera con el píxel completo, por eso el coste no depende de los bits. |
| 9 | Asimetría | 1,2 | Cifrar propaga a toda la imagen; descifrar usa solo 2 píxeles. **De aquí sale la robustez.** |
| 10 | Demo | 2,5 | Ver el guion de la demo más abajo. |
| 11 | Seguridad | 1 | Nuestros resultados coinciden con los del paper (la entropía y los histogramas ya se han visto en la demo). Recalcar que las imágenes de prueba son distintas: TAC de 128×128 y, para la clave, RM de 64×64. |
| 12 | Robustez | 1 | Con ruido, MIE gana desde el 0,1 % (MIE-BX queda por debajo de AES-ECB en esa celda), como en la Tabla 7 del paper. Con pérdida de datos, en la Tabla 8 gana AES desde el 0,05 %; en nuestra prueba gana MIE porque borramos por columnas y AES cifra por filas. Lo importante: el daño está **repartido** y un filtro de mediana lo limpia. |
| 13 | Comparativa | 1 | Datos del paper. MIE-MA es el más rápido (unas 4 veces más que TMW) y el más robusto al ruido, junto con MIE-BX. Con pérdida de datos, AES queda por encima. No leer la tabla entera. |
| 14 | Crítica 1 | 1,5 | Nuestro hallazgo principal: con el marco fijado, BX tiene UACI ≈ 0 porque XOR es lineal. |
| 15 | Crítica 2 | 0,8 | Velocidad frente a AES por hardware; sin integridad; claves equivalentes. El punto «Otros» se nombra y ya. |
| 16 | Conclusiones | 0,7 | «Os hemos contado…»: volver a la motivación del principio. |
| 17–18 | Bibliografía y preguntas | — | |

Total ≈ 18,8 min, sin contar las preguntas: deja algo más de 1 minuto de margen sobre los 20. Si en el ensayo sale largo, lo primero que se recorta es el punto «Otros» de la Crítica 2 y la explicación de I y J del ejemplo 4×4.

## Guion de la demo (2,5 min)

1. `cd demo && streamlit run app.py`. **Arrancarla antes de empezar la exposición** para no esperar a que cargue.
2. Pestaña 1, con la TAC DICOM de 16 bits y MIE-MA: imagen cifrada, histograma plano, entropía y «Descifrado exacto».
3. Pestaña 2: mover el *slider* del bit de la clave y ver que el descifrado es ruido con NBCR ≈ 50 %. Las pruebas de ataque no se ejecutan: salen en la diapositiva de resultados.
4. Pestaña 3: ruido sal y pimienta al 2 % y después pérdida de datos. La imagen sigue siendo legible y se ve el PSNR.
5. Plan B: un vídeo grabado de la demo (grabarlo el 15/12), con copia en USB.

## Preguntas probables y respuestas

- **¿Por qué no usar AES-CTR o AES-GCM, que tampoco propagan errores?**
  AES-CTR tampoco propaga errores: 1 bit dañado = 1 bit erróneo, y además es mucho más rápido con AES por hardware. Es una comparación que el paper no hace. GCM rechaza el texto cifrado si está dañado, lo que va en contra de la robustez buscada. El valor del paper está en el contexto de los esquemas caóticos de imagen, no frente a AES bien usado.
- **¿Qué pasa si se quita el marco aleatorio?**
  El esquema se vuelve determinista y la difusión no basta: con BX, la diferencia de 1 bit solo se propaga como ese mismo bit (diapositiva «Crítica 1»). Se vuelve vulnerable a ataques de texto claro elegido y diferenciales.
- **¿No es el marco aleatorio como un IV?**
  Sí, cumple un papel parecido, pero va mezclado dentro de la imagen en lugar de enviarse aparte. Por eso añade 2(H+W)+4 píxeles.
- **¿Es reproducible LSS en coma flotante?**
  Depende de que se use IEEE 754 doble precisión y de cómo se implemente `sin`. Plataformas distintas podrían divergir tras muchas iteraciones; por eso lo planteamos como problema abierto.
- **¿Por qué MA es más rápido en software y BX en hardware?**
  En hardware, la XOR es una puerta por bit sin acarreo. En software, ambas cuestan casi lo mismo; el paper mide casi 5 veces de diferencia, pero no la explica. Creemos que se debe a MATLAB. En nuestra implementación en Python apenas difieren (~60 ms).
- **¿Cómo descifráis si no conocéis los valores aleatorios?**
  No hace falta: el descifrado invierte la difusión y el scrambling y al final se descarta el marco.
- **¿Por qué decís que hay menos de 2^206 claves?**
  Las rondas solo dependen de d₁, d₂ y de las sumas x₀+Rᵢ y r+Rᵢ. Si sumamos δ a x₀ y a r y lo restamos a R₁ y R₂, las sumas no cambian: son claves distintas que descifran lo mismo (comprobado con nuestra implementación). Contando las sumas posibles salen como mucho 3·2^204. Sigue siendo suficiente frente a fuerza bruta.
- **¿La robustez no va en contra de la seguridad?**
  Es un compromiso: que un error al descifrar no se propague es justo lo que da la robustez. A cambio, el texto cifrado se puede manipular de forma local y sin que se detecte; de ahí que propongamos añadir un MAC.

## Pendiente antes de exponer

- [ ] Ensayo 1 (14/12 por la tarde, con todo terminado) con la hoja de evaluación de la *checklist* y una persona que cronometre.
- [ ] Ensayo 2 (15/12) y grabación del vídeo de respaldo.
- [ ] Copias del PDF: USB y correo.
