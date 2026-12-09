# Genesis Night Shift

## Checkpoint y alcance

Se retomó `d6cd88c6ee8f5a7904c00b5b6096c6866f3a5509` en `kiria/genesis-nightfall`. La admisión inicial registró 16,61 GiB de RAM disponible, 11.256 MiB de VRAM libre y 35,77 °C en la RTX 5070. Los workers neuronales se programaron en serie. Se conservaron los candidatos históricos, los perfiles y los cambios privados del fundador.

## Comparación localizada

Se reutilizaron los mismos recortes enmascarados de Nightfall para comparar arquitecturas. TripoSR usó FP32 y semilla 2333. TripoSG usó FP16, 50 pasos y las resoluciones de decodificación indicadas. TripoSG admite ahora 128, 256 y 512 como opciones explícitas y mantiene 512 como valor predeterminado. La carga directa en la precisión elegida es optativa.

| Ensayo | Caras | Duración del proceso | Pico CUDA asignado |
| --- | ---: | ---: | ---: |
| TripoSR rostro 128 | 34.670 | 144,62 s | 1.867,5 MiB |
| TripoSR rostro 256 | 145.410 | 25,76 s | 2.507,5 MiB |
| TripoSR mano elevada 256 | 64.936 | 25,41 s | 2.507,5 MiB |
| TripoSG rostro 256, semilla 2333 | 968.084 | 247,70 s | 5.017,5 MiB |
| TripoSG rostro 512, semilla 42 | 4.238.052 | 98,10 s | 6.957,2 MiB |
| TripoSG mano elevada 256, semilla 42 | 138.554 | 52,80 s | 5.017,5 MiB |

Los tiempos incluyen arranque, carga y exportación. La latencia varió entre primeras cargas y ejecuciones posteriores, así que no se atribuye la diferencia a la resolución. La prueba TripoSR de rostro 256 pasó de dos componentes sin volumen cerrado a un volumen cerrado de componente único respecto de 128. Su frontal recupera color, luna y rasgos, pero la espalda reproduce el rostro y el perfil tiene forma de relieve. TripoSR exportó color por vértice sin UV. La mano de TripoSR distingue varios dedos de frente, mientras el lateral muestra una profundidad abultada y dedos insuficientemente definidos.

TripoSG 256 con semilla 2333 mantiene el aro de Nightfall, con bandas visibles en mejilla y cuello. TripoSG 512 con semilla 42 añade fragmentos junto al pelo y cambia el aro. Se conserva la cabeza Nightfall 512 con semilla 2333 como geometría facial preferida de las evaluadas en varios ángulos. La mano elevada semilla 42 a 256 mostró un volumen más simple en el perfil que la mano anterior, con dedos parciales y una superficie demasiado aplanada para integración. Ninguno de los candidatos localizados se aprobó como donante. El registro espacial nuevo exige cuatro anclas 3D de ajuste, dos de verificación independientes, escala uniforme y UV del donante para superar sus comprobaciones preliminares.

Se probaron además alternativas compatibles con el presupuesto local. TripoSR se ejecutó con el checkpoint MIT ya presente. InstantMesh tiene código y pesos Apache 2.0, pero el candidato requiere validar su etapa de síntesis de vistas y su memoria en este hardware. Hunyuan3D-2 publica cifras de memoria distintas para forma y textura, con licencia comunitaria propia. Sus cifras publicadas no son mediciones de AETHRYX. Estas dos opciones quedaron en investigación documental. [TripoSR](https://huggingface.co/stabilityai/TripoSR) · [InstantMesh](https://huggingface.co/TencentARC/InstantMesh) · [Memoria Hunyuan3D-2](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/docs/source/modelzoo.md) · [Licencia Hunyuan3D-2](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/LICENSE)

## Atlas, ojos y separación

Se ensayó decimación con coordenadas UV por esquina sobre el mismo CharacterGen de 202.348 caras. El primer filtro rechazó la asociación de textura proporcionada solo por el constructor. La entrada OBJ/MTL temporal resolvió esa condición. La verificación detectó luego una recompresión de la imagen de albedo en la exportación GLB, que se corrigió con copia sin pérdida. Los presupuestos **170.000** y **130.000** conservaron 20 componentes, cero aristas abiertas y cero aristas no manifold, además de la imagen original. En frontal, lateral y espalda ambas variantes superaron 0,9993 de IoU de silueta. Para 130.000 caras, el error RGB medio en píxeles comunes fue de 3,04–3,44 sobre 255. La variante de 130.000 es la más ligera revisada y conserva un 64,2 % de las caras. Sus sombras se suavizan algo y conserva los defectos anatómicos nativos.

La selección ocular basada en UV asignó 9 caras a `iris_pink` y 14 a `iris_cyan`, en nodos y materiales editables. La partición conservó todas las caras, coordenadas y texturas al releer el GLB. Son parches superficiales anclados en la reconstrucción existente. La anatomía de globo ocular, profundidad y articulación continúa pendiente.

La extensión semántica opcional empezó con 3.498 caras de consenso. Creció solo hacia caras adyacentes con respaldo de clase y un ángulo de hasta 25 grados, durante tres pasos. Extrajo **1.846 caras de cabello y 7.601 de vestuario** con las UV y el albedo originales. Quedaron 192.901 caras sin clasificar. El método sigue dejando abiertos los componentes y carece de apoyos suficientes para manos, ojos y accesorios. Las máscaras y las comparativas permanecen privadas.

## Reproducción y recuperabilidad

El comparador genera paneles frontal, lateral y posterior por modelo, muestra color por vértice cuando existe y guarda huellas, orientación y el vínculo con la referencia local. El diario de Nightfall puede comprobar las huellas de salidas antes de reutilizar una revisión. La bitácora conserva descartes previos para que un archivo faltante o alterado requiera inspección.

El material de trabajo puede reproducirse con los CLI `compare_identity_candidates.py`, `retopology_atlas.py`, `partition_iris_surfaces.py`, `extract_identity_patches.py --grow-patches` e `inference_triposg.py --resolution`. Las salidas experimentales quedan en carpetas nuevas. La partición ocular por CLI vincula las selecciones con el SHA-256 de su GLB fuente.

Se aisló como copia experimental el volumen frontal de la mano Nightfall. Las dos componentes mayores eran volúmenes cerrados y ocupaban intervalos disjuntos en profundidad. Se conservó cada una con su geometría original. La comparación de tres vistas confirma que aislar el volumen frontal elimina la duplicación visible, pero el recorte deja dedos ocultos o truncados, y falta UV y registro de muñeca. La reparación queda como candidato diagnóstico de mano elevada.

## Control de transmisión del color en CharacterGen

Se corrigieron 254 píxeles de iris en la vista frontal de la síntesis. Se reutilizaron las otras tres vistas byte a byte, con los parámetros del control original y el perfil Máximo rendimiento. El flujo tardó **322,35 s**, con **170,72 s** en el cronómetro interno y **40,56 s** de desplegado UV Open3D. El worker alcanzó **3,73 GiB ocupados y 4,34 GiB reservados por PyTorch**, y **3,68 GiB de RAM residente**. Se guardaron el OBJ, las UV, el nuevo albedo y el GLB.

La salida muestra un cambio cromático fuerte, pero el celeste y el rosa siguen sin ocupar de forma clara los lados esperados. La IoU de silueta frente al control va de 0,9990 a 0,9993. El error RGB medio en píxeles comunes llegó a 3,05 en frontal. En la variante posterior que edita solo el atlas, la silueta coincide y el error medio frontal es 0,026. Las vistas y los acercamientos sostienen que la modificación previa a 3D cambia el resultado sin resolver por sí sola la heterocromía. La variante local de albedo con parches de iris sigue siendo el artefacto preferido para revisión de color.

## Edición manual en Studio

**Colores / materiales → Corregir color en máscara de atlas…** permite elegir un GLB, una máscara PNG de su atlas y el color objetivo. Aplica la corrección en segundo plano, comunica el resultado y guarda una variante nueva tras comprobar la geometría y las UV. La escritura final es atómica y rechaza un destino existente. Se verificó el arranque de Studio, la ejecución del worker real con una máscara ocular y la creación del GLB local.

La suite final de código pasó **259 pruebas**. El ensayo físico de Studio abrió el editor y escribió una variante sobre una copia con el worker real y diálogos de selección controlados. La primera ejecución de decimación y su primer intento de exportación fueron rechazados por las comprobaciones. Tras corregir la entrada de UV por esquina y guardar las texturas sin pérdida, ambas reducciones pasaron la validación.

## Segundo ciclo de geometría

**Presupuesto de atlas.** Se verificaron también 70.000 y 45.000 caras con la imagen exacta del atlas, 20 componentes y cero aristas abiertas o no manifold. La IoU de silueta de 70.000 fue 0,9953–0,9975 y su error RGB común fue 4,21–4,56. A 45.000, el perfil descendió a 0,9780 de IoU y 7,68 de error RGB. Se conserva 130.000 como variante de menor riesgo para edición, 70.000 para revisión ligera y 45.000 como límite experimental. El albedo nativo completo permanece como control.

**Otra mano del original.** TripoSR 256 generó 100.000 caras en 43,54 s, con pico CUDA de 2.507,5 MiB. Conservó el color, la pulsera y los dedos visibles de frente. El perfil quedó grueso y sin una separación fiel de todos los dedos. TripoSG 512 con semilla 2333 generó 438.404 caras en 211,75 s, con pico CUDA de 5.306,5 MiB. Repitió la duplicación en profundidad, con dos volúmenes cerrados principales de 209.352 y 205.402 caras. Se conservaron ambos y se aisló el frontal para revisar cada dedo. Persiste una geometría lateral ambigua, falta la UV y no se aprobó el injerto de muñeca.

**Rostro sin cabello visible en la condición.** Se utilizó una máscara semántica del original revisada visualmente. TripoSG 512 produjo 699.548 caras en 56,47 s y alcanzó 5.321,7 MiB de CUDA. Mostró una nariz, labios y bordes palpebrales más diferenciados. Los rayos de auditoría sobre ambos ojos y la piel alcanzaron el mismo componente de 697.918 caras. El resultado es una superficie facial parcial con perforaciones, sin UV, y los ojos siguen conectados al rostro. TripoSR 256 produjo 82.980 caras en 25,19 s, pico de 2.507,5 MiB, y recuperó mejor el contraste de ambos iris de frente. El perfil quedó en relieve y la espalda volvió a repetir rasgos faciales. Se conservan ambos como candidatos locales de estudio. El mejor candidato completo sigue siendo la referencia CharacterGen, con geometría anatómica pendiente.

**Recursos y recuperabilidad.** Se obtuvieron 11 nuevas reconstrucciones neuronales contando el control de CharacterGen. En 257 muestras externas se observaron 8.086 MiB de RAM libre como mínimo, 8.361 MiB como máximo de VRAM en uso, hasta 68,34 °C y al menos 171,90 GiB de almacenamiento libre. Las muestras cubren ventanas parciales y registran actividad global del equipo. CharacterGen mantiene además su propia telemetría por separado. Se guardaron configuración, logs, comparativas y artefactos bajo almacenamiento local ignorado. Se comprobaron nuevamente las 12 huellas de las referencias anteriores.

## Continuidad

1. Registrar el contorno facial observado en una segunda vista compatible con la misma pose. Usar anclas en párpados, nariz y mandíbula y puntos de reserva antes de ensayar una unión al cuerpo texturizado.
2. Obtener una segunda observación de cada mano en la misma posición. Verificar muñeca, palma y cinco dedos en profundidad antes de preparar articulaciones o transferir UV.
3. Reconstruir dos superficies oculares con volumen y pivotes verificados. Reutilizar los colores separados de la variante de atlas después de confirmar su posición y deformación.
4. Seguir refinando la separación de cabello y prendas en sus límites de oclusión. Usar el CharacterGen nativo como control y las variantes de 130.000 y 70.000 para medir cambios.
5. Mantener AutoRig y Unity sujetos a la aprobación anatómica. Genesis Final Convergence y KIRIA Developer siguen en pausa.
