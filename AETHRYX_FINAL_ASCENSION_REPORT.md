# AETHRYX Final Ascension X · Niki

**Candidata PC para revisión local en Unity y VRChat.** El SDK mide **Good en PC**. La aprobación artística, la prueba dentro del cliente VRChat y la autorización de distribución siguen abiertas.

## Entrega del 20 de diciembre de 2026

En el worktree de Niki, las carpetas privadas `user_images/texture-forge-x/Final-Ascension-PC/` y `Final-Ascension-Showcase/` contienen cada una el modelo `Niki_Final.glb`, el FBX `Niki_Final.fbx`, el editable `Niki_Master.blend`, los mapas en `Textures/`, el manifiesto `build.json` y los diagnósticos de Blender. La referencia, los modelos y las capturas se conservan localmente. Los GLB, FBX y Blender contienen los materiales. Normales y AO horneados se entregan también por separado.

En el proyecto existente `G:/unity/AETHRYXUnityValidation`, abrir `Assets/AETHRYX/Production/NikiRebirth/PC-d06aa39f214c/Review.unity`. En esa carpeta están `Review.prefab`, el controlador, clips de expresiones, materiales, y las capturas Front (cuerpo completo), Side, Back, Face, Hands, Arm, Blink, Smile, Sad y vrc.v_aa. Para trasladar el prefab hacen falta las dependencias Unity de esa carpeta y el SDK. La carpeta privada PC contiene la comparativa de tres vistas `Comparativa.png` y `Referencia-rostro-pose.png`.

## Resultados

| Estado | Comprobación | Evidencia |
|---|---|---|
| PASS | Fuentes y generación | Las huellas de los dos GLB y del PNG original coinciden después del proceso con las aceptadas por Texture Forge. La adaptación específica de Niki parte del cuerpo CharacterGen y de la cabeza ajustada de Rebirth. |
| PASS | Texturas | Atlas de 2048². El margen UV de cuatro píxeles cubre ahora también rugosidad y metalicidad. Una prueba con una isla de pelo comprueba texeles interiores al margen y fuera de él. En el render se distinguen ambos iris y las puntas rosa y azul. |
| PASS | Blender 5.3.1 | Importación GLB, guardado editable, exportación FBX y reapertura del FBX PC. Dos mallas, 61 huesos y 15 visemas en el FBX PC. Cero totales de peso inválidos en las dos mallas. Se rechazan pesos negativos incluso si se cancelan al fusionar influencias duplicadas. |
| PASS | Unity 2022.3.22f1, PC | Dos renderers, tres materiales con textura, Poiyomi, 63 760 triángulos, 53 articulaciones de base y ocho de cabello. Descriptor con 15 visemas, mirada y párpados configurados, dos PhysBones. Silencio neutro con cero vértices movidos. El render de /aa/ y los de expresiones acompañan al prefab. |
| PASS | Importación FBX y movimiento | Unity reconoció ambos FBX como Humanoid válidos. El validador exige desplazamiento medible. Once articulaciones por perfil movieron vértices, incluidos pulgar, índice, pie y cabello. En PC, giro de 15° del pie derecho 0,03721 y del índice izquierdo 0,01016 en coordenadas locales de BakeMesh. El prefab GLB también movió columna, cabeza y ojos. Registro completo en `Unity-FBX-strict.log`. |
| WARN | Anatomía y fidelidad | Las tres vistas muestran puntas angulosas, diferencias de sombreado cuello/torso, botas con detalle fundido y adornos simplificados. Manos y mechones ajustados son geometría aproximada. El GLB PC elimina la influencia de brazo de las muestras conservadas de la cortina de pelo según su máscara. Eso cubre una región y una familia de pesos. |
| WARN | Topología | El diagnóstico de Blender cuenta 10 312 aristas abiertas en el cuerpo PC y 4 094 en la otra malla. Incluye cortes e islas. No se soldaron automáticamente. Los componentes topológicos requieren identificación antes de separarlos como partes anatómicas. |
| FAIL | Objetivo móvil | El SDK califica PC como Good y móvil como VeryPoor por polígonos. Showcase tiene 130 840 triángulos, tres renderers y 20 formas en el FBX. |
| NO VALIDADO | Aceptación final | Colisiones durante secuencias largas, sincronización hablada dentro de VRChat, fidelidad posterior contra una foto real, transparencia de mechones finos, instalador en un Windows limpio y licencias de redistribución. |

## Reconstrucción y selección

Se compararon tres candidatos existentes frente a la misma máscara frontal de Niki en 300 × 400. IoU ordenada automáticamente en `candidates.json` dio TripoSR 0,824, TripoSG 0,754 y el cuerpo PC de CharacterGen 0,583. La postura y el encuadre afectan la comparación. Se conservó el híbrido de CharacterGen por su correspondencia con el rig, UV y ajustes de Niki. La selección integral automática entre motores sigue pendiente. InstantMesh carecía de un candidato local verificado. Para cerrar este punto, generar con la misma referencia y comparar las tres vistas con pose y orientación equivalentes, incluidos manos, pies y cara. El flujo Niki comprueba por hash sus entradas específicas. La generación genérica mono/multivista continúa por las herramientas existentes.

## Rendimiento observado

Intel Core Ultra 7 265KF, 20 procesadores lógicos, 31,63 GiB de RAM, RTX 5070 de 12 227 MiB y acelerador Intel AI Boost. La prueba de multiplicación FP16 en CUDA devolvió 4096. Una capa lineal INT8 con pesos cuantizados en CPU/oneDNN produjo el resultado esperado. Son pruebas de operación. La calidad de modelos 3D cuantizados sigue sin medir.

| Proceso | Medición |
|---|---|
| PC, construcción desde el GLB y PNG registrados | 9,53 s, 15,34 GiB de RAM libre al final. Guardar Blender 1,64 s, exportar FBX 1,39 s. Horneado CPU de normales 1,20 s y AO 3,76 s. |
| Showcase, exportación completa con muestreo | 21,48 s incluidos monitorización y espera, 31 muestras, suma máxima observada de RSS del árbol 1 275 MiB, mínimo de RAM libre 13,41 GiB. Mínimo de VRAM global libre 10 649 MiB. El controlador no atribuyó VRAM al proceso. Datos en `performance.json`. |
| ISNet sobre la imagen original en 1024² | OpenVINO devolvió EXECUTION_DEVICES=NPU. Compilación sin caché 9,76 s, primera inferencia 0,159 s. ONNX Runtime CPU 0,437 s de inferencia. Diferencia absoluta media de salida 0,0000765, acuerdo al umbral 0,5 del 99,9979 %. Evidencia privada en `isnet.json`. El resultado se limita a segmentación. |

## Incidencias y reproducción

El primer horneado PC falló al resolver Blender una salida relativa en otra unidad. Se corrigió la resolución y se repitió con éxito en `Textures/Bake2048-retry/`. Showcase pasó el flujo completo con la corrección. El primer lote de unittest registró tres errores por contención del bloqueo real de inferencia mientras se ejecutaban exportaciones, entre 324 pruebas con cinco omitidas. Las siete pruebas específicas de Texture Forge pasaron tras añadir el caso de margen PBR.

**Suite final PASS con cinco omisiones.** Ejecución completa con el Python de la .venv compartida y descubrimiento en tests del worktree Niki. **325 pruebas en 102,410 s, 320 aprobadas, cinco omitidas y cero errores o fallos.** Las cinco omisiones requieren copias privadas de Motion, Calf o Stability. El registro individual completo está en `user_images/final-ascension-suite-complete.log`.

Desde Studio, seleccionar **Texture Forge · Niki PC** o **Showcase**, elegir la referencia registrada y una carpeta de salida. Revisar el GLB desde la acción Unity de Texture Forge con el editor cerrado. Para inspección manual, revisar cuello y muñecas en luz rasante, llevar hombros a 90°, cerrar cada dedo y flexionar tobillos en el editable. Corregir los vértices afectados en copia, reexportar, comparar las tres vistas y usar Build & Test local en el SDK para revisar labios, ojos y PhysBones antes de decidir la distribución.

El respaldo previo consta de `../final-ascension-pre.bundle` verificado por Git y el parche binario `../final-ascension-index.patch` del índice preparado. Base de Niki `a13ebd0`, desarrollo previo `019dcb5`. La revisión automática rechazó el avance forzado de la rama compartida por el riesgo de mover su referencia. El checkpoint de implementación quedó en `codex/genesis-niki-rebirth`, commit `b6633e0`. El informe y los controles estrictos de FBX se registran en el checkpoint posterior.
