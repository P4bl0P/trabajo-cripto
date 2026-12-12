# Guion de la exposición (unos 18 minutos)

Diapositivas: `slides.pdf`, generado con `tectonic slides.tex` desde esta carpeta.
Las figuras salen de `../memoria/figs/` y se regeneran con `python memoria/scripts/experimentos.py` desde la raíz del repositorio. Los números de las tablas están en `memoria/tablas/resultados.json`.

Los números de página son los del pie de las diapositivas.

Ponentes: **Pablo** (Pablo Pérez Mojarro) y **Alejandro** (Alejandro León Martín Lama).

| Pág. | Diapositiva | Ponente | Min | Idea clave que hay que decir |
|---|---|---|---|---|
| 1 | Portada | Pablo | 0,3 | Presentar el grupo y el paper (Hua, Yi y Zhou, *Signal Processing*, 2018). |
| 2 | Índice | Pablo | 0,5 | «Os vamos a contar…»: anunciar los 7 bloques y quién presenta cada uno. |
| 3 | Imágenes médicas sensibles | Pablo | 1,2 | Datos de salud = categoría especial del RGPD. Caso ProPublica 2019: 187 servidores sin protección en EE. UU., con datos de más de 5 millones de pacientes. Una TAC tiene 12–16 bits por píxel, no 8. |
| 4 | El problema | Pablo | 1,2 | Dos requisitos: eficiencia con cualquier profundidad de bits y robustez. Señalar la figura: con AES se pierde **toda** la región. |
| 5 | Visión general | Alejandro | 1,2 | SPN de 2 rondas; trabaja a nivel de píxel; BX es para hardware y MA para software. |
| 6 | Clave, LSS e inserción aleatoria | Alejandro | 1,5 | 256 bits → dos estados $(X_0^i, r^i)$ que generan S y Q. No explicar el caos: ya se vio en clase. El marco aleatorio es nuevo en cada cifrado y al descifrar se quita. |
| 7 | Ejemplo 4×4 | Alejandro | 2 | Explicar brevemente cómo salen S, I y J y luego seguir **un** color de principio a fin (p. ej. el rojo: desplazamiento 2). Filas y columnas se mezclan a la vez. |
| 8 | Difusión | Alejandro | 1,2 | Orden por columnas; cada píxel depende del anterior ya cifrado. Se opera con el píxel completo, por eso el coste no depende de los bits. |
| 9 | Asimetría | Alejandro | 1,2 | Cifrar propaga a toda la imagen; descifrar usa solo 2 píxeles. **De aquí sale la robustez.** |
| 10 | Demo | Pablo | 2,5 | Ver el guion de la demo más abajo. |
| 11 | Seguridad | Pablo | 1 | Nuestros resultados coinciden con los del paper (la entropía y los histogramas ya se han visto en la demo). Recalcar que la imagen de prueba es distinta. |
| 12 | Robustez | Pablo | 1 | MIE gana en PSNR en casi todos los casos, igual que en las Tablas 7 y 8 del paper. En las imágenes, el daño está **repartido** y un filtro de mediana lo limpia. |
| 13 | Crítica 1 | Alejandro | 1,5 | Nuestro hallazgo principal: con el marco fijado, BX tiene UACI ≈ 0 porque XOR es lineal. |
| 14 | Crítica 2 | Alejandro | 0,8 | Velocidad frente a AES-NI; robustez frente a avalancha; sin integridad. El punto «Otros» se nombra y ya. |
| 15 | Conclusiones | Pablo | 0,7 | «Os hemos contado…»: volver a la motivación del principio. |
| 16–17 | Bibliografía y preguntas | Los dos | — | |

Total ≈ 17,8 min (Pablo ≈ 8,4, Alejandro ≈ 9,4), sin contar las preguntas: deja unos 2 minutos de margen sobre los 20. Si en el ensayo sale largo, lo primero que se recorta es el punto «Otros» de la Crítica 2 y la explicación de I y J del ejemplo 4×4.

## Guion de la demo (Pablo, 2,5 min)

1. `cd demo && streamlit run app.py`. **Arrancarla antes de empezar la exposición** para no esperar a que cargue.
2. Pestaña 1, con la TAC DICOM de 16 bits y MIE-MA: imagen cifrada, histograma plano, entropía y «Descifrado exacto».
3. Pestaña 2: mover el *slider* del bit de la clave y ver que el descifrado es ruido con NBCR ≈ 50 %. Las pruebas de ataque no se ejecutan: salen en la diapositiva de resultados.
4. Pestaña 3: ruido sal y pimienta al 2 % y después pérdida de datos. La imagen sigue siendo legible y se ve el PSNR.
5. Plan B: un vídeo grabado de la demo (grabarlo el 15/12), con copia en USB.

## Preguntas probables y respuestas

- **¿Por qué no usar AES-CTR o AES-GCM, que tampoco propagan errores?**
  AES-CTR tampoco propaga errores: 1 bit dañado = 1 bit erróneo, y además es mucho más rápido con AES-NI. Es una comparación que el paper no hace. GCM rechaza el texto cifrado si está dañado, lo que va en contra de la robustez buscada. El valor del paper está en el contexto de los esquemas caóticos de imagen, no frente a AES bien usado.
- **¿Qué pasa si se quita el marco aleatorio?**
  El esquema se vuelve determinista y la difusión no basta: con BX, la diferencia de 1 bit solo se propaga como ese mismo bit (diapositiva «Crítica 1»). Se vuelve vulnerable a ataques de texto claro elegido y diferenciales.
- **¿No es el marco aleatorio como un IV?**
  Sí, cumple un papel parecido, pero va mezclado dentro de la imagen en lugar de enviarse aparte. Por eso añade 2(H+W)+4 píxeles.
- **¿Es reproducible LSS en coma flotante?**
  Depende de que se use IEEE 754 doble precisión y de cómo se implemente `sin`. Plataformas distintas podrían divergir tras muchas iteraciones; por eso lo planteamos como problema abierto.
- **¿Por qué MA es más rápido en software y BX en hardware?**
  En hardware, la XOR es una puerta por bit sin acarreo. En software, ambas cuestan casi lo mismo; el paper atribuye la diferencia a MATLAB. En nuestra implementación en Python apenas difieren (~60 ms).
- **¿Cómo descifráis si no conocéis los valores aleatorios?**
  No hace falta: el descifrado invierte la difusión y el scrambling y al final se descarta el marco.
- **¿La robustez no va en contra de la seguridad?**
  Es un compromiso: que un error al descifrar no se propague es justo lo que da la robustez. A cambio, el texto cifrado se puede manipular de forma local y sin que se detecte; de ahí que propongamos añadir un MAC.

## Pendiente antes de exponer

- [ ] Ensayo 1 (14/12 por la tarde, con todo terminado) con la hoja de evaluación de la *checklist* y una persona que cronometre.
- [ ] Ensayo 2 (15/12) y grabación del vídeo de respaldo.
- [ ] Copias del PDF: USB y correo.
