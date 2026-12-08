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
