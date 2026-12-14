# Niki Original · revisión del 14 de diciembre de 2026

**Estado de producción pendiente de aprobación del fundador.** El SDK calificó el rendimiento PC de la copia consolidada como Good. La identidad, la anatomía y las deformaciones impiden liberar esta versión para BOOTH o VRChat.

## Recuperación y evidencia privada

Los cinco archivos del worktree coincidieron por SHA-256 con el checkpoint del fundador. No se restauró el respaldo. Se continuó desde `539ddcf` en `codex/nikix-original-awakening`. El proyecto de KIRIA y su aprendizaje quedaron fuera de esta intervención.

El original y las copias de entrada de los cuatro trabajos completados coinciden por SHA-256. La ficha de Focus apunta al trabajo que termina en `e037`. Su orientación nativa está ligada al hash del GLB. Los GLB articulados de Focus y del proyecto aislado coinciden byte por byte. Las huellas completas, imágenes, GLB, registros y el comparador `user_images/revision.html` se conservan solo en el equipo.

| Ensayo local | Resultado |
|---|---|
| CharacterGen 2D del trabajo seleccionado | 1 entrada, ISNet CPU, FP16, semilla 42, 50 pasos, guía 5, 512 × 768, 389,34 s, pico CUDA 2,74 GiB, RSS 9,26 GiB |
| CharacterGen 3D | 4 vistas sintetizadas, sin retroproyección, 117,12 s, pico CUDA 3,72 GiB, RSS 3,49 GiB, atlas 1024² |
| TripoSG local recuperado tras el reinicio | Misma entrada segmentada, sin RMBG, CUDA, semilla 42, 50 pasos, guía 7, resolución 256, 441,17 s, pico CUDA 5017,5 MiB, reserva 5898 MiB. El RSS registrado corresponde al lanzador y no mide el worker |
| InstantMesh y Hunyuan | El diagnóstico no encontró los recursos externos en las rutas resueltas. TripoSR tenía un checkpoint, sin prueba válida de ejecución en este trabajo |

TripoSG produjo 166.712 vértices, 328.070 triángulos, 1.747 componentes, superficie abierta y sin color. Se descartó para la entrega. Los cuatro resultados CharacterGen de la referencia tienen 145.824 triángulos y atlas de hashes distintos. El número de caras no permite seleccionar identidad. Las vistas propuestas para revisión local alteran el cabello, la corona y la joyería. Las cuatro vistas observadas y coherentes en pose A son preferibles para la siguiente reconstrucción. Los detalles ocultos por la pose original siguen sin evidencia.

## Color y geometría

La conversión de OBJ sin Kd introducía un factor RGB 0,4 y omitía la metalicidad. Se verificó con una nueva conversión local que los índices, las posiciones y las UV coinciden exactamente con la revisión anterior. Se restauraron en copia el blanco, metalicidad cero y rugosidad uno. La comparación de píxeles decodificados del atlas neuronal con el articulado dio igualdad exacta. El bloque BIN de la copia de material quedó idéntico. No se inventó detalle reescalando el atlas. Unity invierte V al importar. En la máscara del avatar, el ensayo Standard con tinte 0,4 dio media RGB 42,54 y el corregido 107,46 sobre 255.

El OBJ expandido contiene 437.472 vértices y 364.604 repeticiones de posición. Hay diez triángulos de área doble inferior a 1e-13, ninguno de área exactamente nula. Se reprodujeron 30 normales inválidas en la malla modular. El cálculo local de vectores de área en doble precisión recuperó las 30 con longitud unitaria sin soldar UV. El accesor 51 corresponde a NORMAL del cuerpo en la copia articulada válida. El archivo fallido original no se recuperó para atribuir cada NaN. La auditoría comprueba JSON finito, límites, streams binarios contiguos, índices, atributos, normales, pesos y articulaciones de Genesis. No es un validador glTF universal.

## Unity y SDK

Unity 2022.3.22f1, VRChat Base y Avatars 3.10.6, Poiyomi 10.0.32, ThryEditor 2.74.4, VRCFury 1.1539.0, Modular Avatar 1.19.4, NDMF 1.15.1, Avatar Optimizer 1.9.25, Gesture Manager 3.9.9, AV3 Emulator 3.5.2, AudioLink 2.1.2. Proyecto oficial con configuración respaldada. Los archivos de configuración cotejados no cambiaron. Las importaciones crean carpetas nuevas. La primera prueba invirtió frente y espalda y se excluyó.

| Carpeta bajo `Assets/AETHRYX/Production/NikiOriginal` | Triángulos | Renderizadores | SDK PC |
|---|---:|---:|---|
| `v-7a25e9b0a557` maestro corregido | 145.824 | 13 | VeryPoor |
| `v-56294351cf46` PC modular | 67.648 | 13 | Poor |
| `v-018e3f43e839` PC consolidado | 67.648 | 1 | Good |

La variante se reproduce con `pc_review(content, 67648, consolidate=True)` sobre el GLB corregido. Requiere cuerpo cerrado, sin morphs, influencias coherentes y, al consolidar, nodos hermanos estáticos con el mismo material. El cuerpo pasó de 143.176 a 65.000 caras, característica de Euler −68 y volumen 0,0350275 a 0,0349999. La copia conserva buffers previos sin uso, por lo que no se afirma reducción del tamaño en disco. Coincidencia de silueta por intersección sobre unión frente al maestro del 99,82 % frontal y 99,84 % lateral. Estas cifras no miden parecido con la ilustración.

La escena `Review.unity` de la última carpeta se abrió en el editor oficial. Incluye `Review.prefab`, controlador de reposo y clip de prueba. Capturas locales de 900 × 1200 en `Front.png`, `Back.png`, `Side.png`, `Face.png`, `Arm.png`, `Standard.png` y `TintComparison.png`. Solo la última variante captura correctamente el brazo mediante BakeMesh. El giro de 20 grados desplazó vértices hasta 0,1261 unidades. El pelo y la ropa se arrastran con el brazo. Poiyomi renderizó el atlas sin errores de shader detectados. El SDK midió móvil VeryPoor. El registro final de lote cubre unos 25 s y señala dos asignaciones Persistent y dos TransformAccessArray al salir. No se reprodujo el mensaje específico de Player Settings. No se alteraron esos ajustes.

## Límites para la siguiente revisión

- El Humanoid válido de 53 articulaciones tiene pesos deficientes en dedos y ojos. El rostro es borroso, el pelo invade la cara, la heterocromía y los símbolos se pierden. Faltan separación anatómica real, manos, cabeza editable y materiales independientes. La primera corrección debe concentrarse en geometría facial y cabello sobre referencias aprobadas.
- El descriptor de revisión tiene eye tracking apagado. No hay morphs faciales, 15 visemas, expresiones, parpadeo, PhysBones ni colisionadores validados. Quedan pendientes FBT, prueba en cliente, SDK Builder y autorización del fundador. No se subió el avatar.
- Focus ahora aporta descubrimiento de runtime, revisión por procedencia, recuperación de color y normales, candidato geométrico inequívoco y reutilización de referencias verificadas. Studio conserva revisión anatómica, usa color muestreado en las 8.000 caras de previsualización y mantiene el control aislado previo a la importación oficial. `AETHRYX_UNITY_PROJECT` permite cambiar el destino. El visor sigue siendo CPU. La optimización PC se ejecutó aparte de OneClick. Pendientes el flujo completo desde la interfaz, el rediseño y la revisión GPU.
- [CharacterGen](https://github.com/zjp-shadow/CharacterGen) declara Apache 2.0 para el repositorio y la [ficha de TripoSG](https://huggingface.co/VAST-AI/TripoSG) indica MIT. Sigue pendiente comprobar la procedencia y los términos de todos los pesos derivados, segmentación, activos y shaders. Distribución comercial sin autorizar.

## Verificación automatizada

La ejecución final de python -B -m unittest discover -s tests con el entorno compartido registró 317 pruebas en 103,678 s, 5 omitidas, sin errores ni fallos. Los ensayos de render y SDK se ejecutaron por separado.
