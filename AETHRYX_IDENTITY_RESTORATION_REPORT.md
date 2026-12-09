# Genesis Identity Restoration

## Ensayo físico del 9 de diciembre de 2026

La pérdida de identidad empieza en la síntesis multivista y se agrava en 3D. Se compararon el original, las cuatro vistas de entrada, las cuatro copias preparadas por CharacterGen, el GLB de True Avatar, First Life y la reconstrucción monovista de TripoSG. Las 12 huellas coinciden con los registros previos. Se mantuvieron los candidatos y el albedo nativo. Las imágenes, máscaras, modelos derivados y huellas privadas se conservaron fuera de Git.

| Región | Multivista frente al original | Reconstrucción y decisión |
| --- | --- | --- |
| Rostro y ojos | La frontal conserva parte de la silueta y la marca de la mejilla, pero reemplaza los iris rosa y celeste por tonos cálidos. Cambian el flequillo y la expresión. | CharacterGen pierde plano palpebral y contorno facial. Se guardaron muestras independientes de ambos iris originales para material. La vista lateral carece de apoyo ocular consistente y la geometría actual no admite colocación ocular validada. |
| Manos y dedos | Los perfiles muestran dedos con más detalle que la frontal, que los agrupa. La pose del original tiene la mano elevada y la de las vistas fue sintetizada. | CharacterGen une dedos entre sí o con las mangas. TripoSG permite distinguir pulgar y parte de la silueta de algunos dedos, pero conserva uniones y usa otra apertura de brazos. Falta registro tridimensional por muñeca, nudillos y puntas, y el donante evaluado carece de UV. Se descartó el injerto. |
| Cabello y trenzas | Los perfiles retienen la paleta rosa, rubia y celeste, con mechones y trenzas más simples. La espalda sintetiza grandes grupos de cabello. | Hay parches superficiales texturizados. El ensayo de volumen por siluetas dio una envolvente fragmentada que carece de trenzas utilizables y de UV. Se conservó como comparación. |
| Accesorios | La frontal y los perfiles simplifican pendientes, herrajes y colgantes. | La segmentación y la coincidencia multivista carecen de evidencia suficiente para extraerlos. |
| Vestuario | Las prendas y la paleta general son reconocibles. Los patrones finos y los bordes cambian de una vista a otra. | Sobreviven parches dispersos de prendas. Las mangas, la falda y el cuerpo siguen sin una separación anatómica apta para edición o animación. |

## Extracción y reconstrucción localizada

See-through V2 generó propuestas semánticas en CUDA sobre el original y cada vista preparada, con procesos secuenciales y los pesos locales. Su taxonomía incluye cuello y prendas, pero carece de una clase de manos. Puede confundir piel y prendas. Las máscaras son evidencia de superficie visible.

El raster de CharacterGen usa las cámaras de reproyección del runtime para identificar caras visibles en profundidad. Se verificaron el orden y las posiciones de los triángulos del OBJ frente al GLB usando la rotación documentada. La IoU de primer plano con las máscaras semánticas se midió antes y después de un ajuste acotado de escala y desplazamiento bidimensional. Este ajuste propone correspondencias para revisión. A falta de puntos anatómicos verificados, la IoU resulta insuficiente para aprobar un injerto o un rig.

| Vista | IoU antes | IoU ajustada |
| --- | ---: | ---: |
| Derecha | 0,426 | 0,583 |
| Espalda | 0,531 | 0,699 |
| Izquierda | 0,378 | 0,597 |
| Frontal | 0,559 | 0,731 |

Se exigieron dos votos de vistas distintas sin un voto contradictorio. De 202.348 triángulos, se extrajeron 694 de cabello y 2.809 de vestuario. Quedaron 198.845 sin clasificar. Cada parche es una superficie abierta de revisión. Se verificaron caras, posiciones, UV, imagen del albedo y transformación al releer ambos GLB. El experimento de cabello produjo una hipótesis de 59.982 triángulos a partir de siluetas concordantes en tres vistas, con cobertura irregular y sin UV. La comparación visual descartó incorporarla al candidato.

Para revisar las manos sin ocultar defectos, el siguiente criterio geométrico exige correspondencias por dedo y una separación visible en más de una vista, además de continuidad en muñeca, palma y transiciones. Los recortes del original y los perfiles conservan evidencia para esa evaluación. Los dos colores de iris tienen referencias separadas, pero siguen pendientes las superficies oculares independientes, sus materiales instalados sobre el avatar y la validación frontal y lateral.

## Recursos y artefactos

| Medición | Resultado |
| --- | ---: |
| Inferencia See-through por imagen, cinco imágenes | 15,73–15,80 s |
| Pico del asignador CUDA por worker, ocupado / reservado | 2.360,55 / 2.660 MiB |
| Mínimo de RAM libre entre las muestras globales | 12.261 MiB |
| Máximo de VRAM en uso entre las muestras globales | 3.512 MiB |
| Extracción de parches, comprobación de ida y vuelta y volumen de cabello | 2,25 s |

Las 105 muestras globales incluyen actividad del sistema y de las verificaciones locales. El raster inicial quedó fuera de parte de la ventana de muestreo. No se atribuye el máximo global a un proceso específico. La carga del modelo de segmentación fue de 10,56 s en el primer proceso y de aproximadamente 0,8–0,9 s en los siguientes.

Se guardaron localmente las comparativas de las cuatro vistas, rostro y ojos, manos, cabello, accesorios y vestuario, los recortes de iris, las máscaras contrastadas con las superficies, y los renders de los parches y de la hipótesis de cabello. Los ojos, las manos y la separación anatómica mantienen el criterio de aceptación abierto. AutoRig, Genesis Final Convergence y KIRIA Developer permanecen en pausa.

## Reproducción local

Ejecutar `scripts/segment_see_through.py` sobre cada vista preparada para obtener los cuatro NPY. En el runtime local de CharacterGen, ejecutar `scripts/raster_identity_faces.py` con el OBJ nativo original y un destino NPZ nuevo. En el entorno de Studio, ejecutar `scripts/extract_identity_patches.py` con el GLB nativo correspondiente, el raster, una carpeta de salida nueva y las cuatro máscaras en orden derecha, espalda, izquierda y frente. La opción `--hair-volume` añade la hipótesis sin textura. La salida incluye comparativas de máscaras y un inventario de caras; la revisión visual sigue siendo necesaria.

Las tres pruebas nuevas sobre consenso, registros de cara y ajuste de silueta pasaron. La suite completa pasó 244 pruebas.
