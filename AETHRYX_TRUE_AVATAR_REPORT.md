# Genesis True Avatar · 8 de diciembre de 2026

## Admisión y continuidad

Base `e4de78f69e10a69c23aa2ae9ab06ce6c80babd76`. El worktree conserva el cambio preexistente de `character_sheet_dialog.py` y la configuración local de editor.

La prueba de admisión física con Máximo rendimiento registró 3,37 GiB de RAM disponible, 2.669 MiB de VRAM libre, 25,4 % de CPU y 14 % de GPU. La fase exige 8 GiB de RAM y 5.120 MiB de VRAM. La reconstrucción quedó aplazada antes de lanzar el worker. Esta medición describe la presión del momento.

Se verificaron los cuatro PNG de la síntesis guardada de `nikifinal.png`. Su procedencia sigue siendo sintética. El ensayo previo usó 40 pasos, semilla 2333 y 512 × 768 por vista. Los artefactos privados permanecen en su ubicación local. Cuando haya recursos, la prueba siguiente puede reutilizar el conjunto en orden derecha, espalda, izquierda y frente, manteniendo la frontal original como evidencia independiente.

La aceptación de identidad, regiones, rig y Unity sigue abierta para una nueva reconstrucción neuronal. Las capturas históricas de First Life, TripoSG y el borrador se conservan como comparación. [Ascension](AETHRYX_ASCENSION_REPORT.md)

## KIRIA Developer

En **Consultar en Studio** se pueden usar `código _admit`, `docs unity`, `leer docs AETHRYX_STATUS.md 1` y `diagnóstico memoria`. El índice usa archivos rastreados de Python y Markdown en el checkout y devuelve símbolos, encabezados y líneas. Las consultas documentales se muestran directamente en la interfaz. Los resultados de código y documentos de esta ruta permanecen fuera de la conversación del modelo local.

El menú **Developer** ejecuta suites fijas al elegir `developer`, `charactergen` u `oneclick`. El runner usa un proceso Python separado, un directorio de datos temporal y una lista permitida de variables de entorno. Esta separación protege los datos de Studio durante las pruebas. El proceso sigue sujeto a los permisos normales del usuario. Las acciones de prueba requieren selección explícita. Los diagnósticos devuelven propuestas revisables para memoria, Unity y JSON. KIRIA conserva tareas y decisiones en una tabla local separada de las conversaciones.

Los permisos de modificación de código y operaciones Git quedan fuera de KIRIA Developer. Las notas se guardan solo al solicitarlas en el menú. El índice omite archivos sin seguimiento y recursos privados bajo las carpetas conocidas.

La suite específica de KIRIA Developer pasó 4 pruebas; el runner aislado se verificó también desde el checkout. La suite completa pasó 223 pruebas. Pylance no encontró diagnósticos en `aethryx_kiria_developer.py` ni `aethryx_kiria_memory.py`. La inferencia CharacterGen permanece aplazada por la admisión física documentada arriba.

La comprobación de continuidad encontró 3,61 GiB de RAM y 4.368 MiB de VRAM NVIDIA libres, por debajo de los mínimos de admisión de CharacterGen (8 GiB y 5.120 MiB); no se lanzó el worker. El runtime local existente contiene OpenVINO GenAI 2026.1 y enumera CPU, GPU y NPU. La ruta de conversación KIRIA sigue seleccionando CPU explícitamente; la compatibilidad e inferencia real del modelo en NPU aún no se han verificado, por lo que no se cambió la selección ni se instaló nada.

## Continuidad tras Genesis Sentinel

Se verificaron de nuevo las cuatro vistas sintéticas guardadas. La admisión con Máximo rendimiento registró 5,53 GiB de RAM disponible y 6.025 MiB de VRAM libre. La GPU pasó el mínimo de 5.120 MiB y la RAM quedó por debajo de 8 GiB. Se conservaron imagen, vistas y reconstrucciones previas. Las pruebas de fidelidad, rig e importación de una malla neuronal nueva siguen pendientes.

**Para revisión de KIRIA.** Antigravity publicó el checkpoint independiente `86b4ecd75673d6d94064df90388710da000672b6` en `antigravity/genesis-singularity`. Pasaron 230 pruebas en la copia aislada. La selección excluye la automatización de parches y el prototipo de cola hasta que se revisen sus límites. El informe recuperado distingue las correcciones verificadas, la evidencia física histórica y las funciones pendientes. [Informe Genesis Sentinel](https://github.com/Nikix03/TripoSG/blob/86b4ecd75673d6d94064df90388710da000672b6/AETHRYX_RESURRECTION_REPORT.md)

En el worktree independiente de Copilot se corrigió la bitácora de permisos. Una prueba Tk comprobó el registro al denegar una operación y pasaron 24 pruebas dirigidas. Ese avance permanece local, pendiente de revisar las demás modificaciones del mismo worktree. Todavía no se han integrado cambios entre ramas.

## Prueba física de CharacterGen del 8 de diciembre de 2026

Se ejecutó la etapa 3D con Máximo rendimiento en la RTX 5070. La admisión registró 14,52 GiB de RAM y 10.831 MiB de VRAM libres. Se reutilizaron las cuatro vistas sintéticas verificadas en orden derecha, espalda, izquierda y frente. La integridad de la referencia original y de las vistas se comprobó por separado antes y después de la ejecución. Se guardaron de forma local el GLB neuronal, el OBJ, el albedo, las UV y los registros.

| Medición | Resultado |
| --- | ---: |
| Total del flujo, incluida la inicialización y escritura | 321,32 s |
| Cronómetro interno del worker | 168,71 s |
| Desplegado UV (Open3D) | 41,93 s |
| Consulta de color y relleno UV en CPU | 0,13 s y 0,18 s |
| Pico del worker (RAM residente) | 3,68 GiB |
| Picos CUDA del asignador PyTorch (ocupado / reservado) | 3,73 / 4,34 GiB |
| VRAM libre mínima observada en 61 muestras globales | 6.699 MiB |

El cronómetro interno incluye el desplegado y la exportación. La telemetría en Windows devolvió VRAM global y los picos de PyTorch se midieron dentro del worker. La admisión fijó una reserva de 512 MiB y un techo efectivo de 10.523 MiB. El runtime continuó sin la optimización opcional de Triton. La ejecución nativa produjo albedo con reproyección desactivada.

| Candidato | Triángulos | Componentes topológicos | UV y albedo | Evaluación visual |
| --- | ---: | ---: | --- | --- |
| CharacterGen comparado | 202.348 | 20 | Sí | Conserva los tonos generales de pelo y ropa. Pelo, trenzas y accesorios pierden separación. El flequillo invade la región ocular y la heterocromía no se distingue. Las manos muestran dedos fusionados. |
| CharacterGen First Life | 201.644 | 34 | Sí | Silueta y apariencia muy similares. La nueva iteración carece de una mejora de identidad demostrable. |
| TripoSG monovista | 660.322 | 160 | Sin UV ni albedo en este artefacto | Rostro y manos más legibles en algunas vistas, con dedos todavía agrupados y detalles fragmentados en el cabello y los accesorios. |

La orientación frontal −Z del nuevo candidato se verificó por la procedencia de la corrida y la comparación de ambos lados del render. El volumen principal tiene eje vertical Y, 198.956 caras, 26 caras de área degenerada y cero aristas abiertas o no manifold tras soldar las costuras para el análisis. La copia por componentes conservó las 202.348 caras, UV y albedo. Sus 20 componentes representan conectividad, con cuerpo, vestuario y partes del pelo aún unidos.

La ruta de simplificación a 70.000 triángulos carece de remapeo de UV y materiales. El primer análisis llegó a unos 19.434 MiB de memoria residente al dividir las costuras antes de detectar esa condición. Se detuvo ese proceso de auditoría propio y se adelantó la comprobación. La repetición conservó el GLB original y rechazó la operación antes de dividir las costuras.

La geometría ocular, las manos y la unión de cabello y vestuario mantienen cerrado el criterio anatómico. Se conservaron capturas privadas de frente, ambos perfiles, espalda, rostro y regiones de manos de los tres candidatos. El esqueleto, el prefab, las deformaciones y las capturas de Unity quedan pendientes de un candidato neuronal que supere esa evaluación.

### Ensayo de mejora del albedo

Se reproyectaron las cuatro vistas sintéticas calibradas sobre una copia del atlas en 17,44 s, con 391 MiB CUDA ocupados, 452 MiB reservados y un pico residente de 1,46 GiB. La variante GLB conservó caras, posiciones, UV y transformación de escena. La comparación visual mostró ruido y desalineación adicionales en ojos, flequillo, cuello y vestuario. Se archivó como ensayo y se retuvo el albedo nativo como referencia de evaluación. La proyección directa del original en tres cuartos requiere correspondencias faciales que esta geometría no sostiene. Los colores de ojos, las trenzas y los dedos siguen sin una mejora validada.
