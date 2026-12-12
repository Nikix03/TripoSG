# AETHRYX · Genesis Singularity X

12 de diciembre de 2026 · `codex/genesis-singularity-x`

Base remota de Ascension X verificada en `5bdbf7bfb548f75b6d7c4029b94c9a23fcab051a`. La misión se ejecutó en un worktree nuevo. Los demás worktrees, el proyecto original de Unity, las referencias, los pesos y las mallas de origen se conservaron.

## Registro anatómico de Niki

Se implementó ICP regional con muestras por área, emparejamiento bidireccional, filtro por normales, recorte de pares distantes, pesos robustos y corrección rígida acotada sobre la similitud. Las anclas de ajuste estabilizan la corrección. Los tres controles manuales de Ascension X se reservaron para medirla. Las rayas de proyección registran normal visible, amplitud de profundidad y número de capas. El informe separa el error frontal del error axial.

| Ajuste inicial y método | Error máximo independiente sobre la diagonal de Ascension X |
| --- | ---: |
| Cuatro marcas manuales · similitud | 20,84 % |
| Cuatro marcas manuales · spline localizado de Ascension X | 29,64 % |
| Cuatro marcas manuales · ICP regional | 20,91 % |
| Ocho propuestas faciales de MediaPipe · similitud | 36,47 % |
| Ocho propuestas faciales de MediaPipe · ICP regional | 36,53 % |

Separar la normalización fue decisivo. Ocho marcas de ajuste amplían la diagonal de 0,682 a 1,683 unidades. El 14,80 % informado por ICP en esa diagonal equivale al 36,53 % en la referencia común. Se mantuvo el límite del 2,5 %. La prueba dirigida verifica que cambiar un control independiente modifica la puntuación y conserva la transformación. El ICP con anclas manuales tardó 3,77 s en CPU con las anclas guardadas.

Las siete marcas de la envolvente Hunyuan cruzan cuatro capas cada una, con amplitud de 1,15–1,72 unidades de escena. En el surco mentolabial, el peor control manual, el error residual alcanzó 19,53 % en el plano frontal y 7,48 % en profundidad. La ambigüedad de capas existe, pero por sí sola no explica el desajuste observado. Las ocho propuestas de MediaPipe conservan las tres marcas manuales de control y también fallan. Se documentó su procedencia como propuesta, con una precisión de 0,01 píxeles. MediaPipe 0.10.35 emitió diagnósticos de conexión fallida a su canal de telemetría dentro del sandbox de red restringida. El nuevo flujo de Studio consume marcas revisadas y carece de una nueva llamada a MediaPipe. Quedan pendientes puntos multivista independientes, landmarks densos y corporales revisados, manos y ARAP.

## Inferencia física e identidad

Se generó un GLB nuevo con TripoSR a 192³, FP32, semilla 2333, ocupación de primer plano 0,85 y bloques de 8192. La entrada fue el recorte facial alfa ya revisado de 185 × 168, con SHA-256 `0110588c366750da0f4542b93bbad49d460c61be8d02c08e248450b6dba9ab4b`. El GLB `5a68f8d18964572189a7c7aacf81509cf0899a675d674356e4d3df53b2bd1a23` contiene 46.638 caras y dos componentes topológicos. El worker midió 15,80 s de carga, 15,44 s de predicción, 0,75 s de extracción y escritura, 1.993 MiB CUDA asignados y 2.430 MiB reservados. El límite del asignador fue 6.144 MiB. La RTX 5070 reportó 12.227 MiB físicos y 11.035 MiB libres al inicio del worker.

En la comparación ortográfica, TripoSR conserva el rosa y el celeste en la frontal, pero aplana el rostro de perfil y reproduce rasgos faciales en la espalda. Hunyuan mantiene mayor relieve lateral, con pliegues, capas y borde superior abierto. Se conservaron la frontal privada original y las referencias recortadas por separado de las vistas renderizadas. Se retuvieron ambos como candidatos de revisión. CharacterGen, InstantMesh y TripoSG conservan sus evaluaciones anteriores. La reconstrucción regional del resto del personaje y la selección híbrida para una entrega editable siguen abiertas.

Se reconstruyó además el recorte de la segunda mano con el mismo perfil TripoSR. La entrada tiene SHA-256 `74ac15768ee755d7f69064152370b4fdcde4344fddf9ea91107ad500225ffcb8` y el GLB `abc44d492d6d8f405282d18fac622aa35f4c130375328d5e3efd80aac068e777`. Dio 56.068 caras en un componente topológico. Carga, predicción y extracción tardaron 2,40 s, 15,06 s y 0,69 s, respectivamente, con 1.993 MiB CUDA asignados y 2.430 MiB reservados. La comparación con el control histórico a 256³ muestra que a 192³ se conserva la silueta general y siguen fusionadas partes de los dedos. Se rechazó como donante para articulación.

Se revisaron StdGEN como candidato semántico anime y Hunyuan3D 2.1 como variante de investigación. StdGEN anuncia código y ficha de pesos Apache-2.0, con Torch 2.1/CUDA 11.8 y un SAM externo que requieren verificación en el entorno Windows local. Hunyuan3D 2.1 tiene condiciones propias para código y pesos. La versión local de PyMeshLab se reutilizó para ensayos y la presente misión no añadió dependencias, pesos ni un nuevo permiso de distribución. [StdGEN](https://github.com/hyz317/StdGEN) · [Ficha de pesos](https://huggingface.co/hyz317/StdGEN) · [Licencia Hunyuan3D 2.1](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE)

Pixal3D recibe cámaras calibradas en su ruta multivista y requiere TRELLIS.2, NATTEN y pesos separados. UniRig publica código MIT y requiere Python 3.11, extensiones CUDA como spconv y los checkpoints de esqueleto y skinning. Quedan por verificar los términos de los pesos y las extensiones para Windows y esta GPU antes de integrar cualquiera de los dos. La sonda de Studio en este worktree informó que faltaba resolver los recursos locales de Hunyuan e InstantMesh. Se reutilizaron sus artefactos previos para la comparación. [Pixal3D](https://github.com/TencentARC/Pixal3D) · [UniRig](https://github.com/VAST-AI-Research/UniRig)

## Superficie estática optimizada y Unity

Se redujo la envolvente de 987.482 triángulos sobre copias, con protección de borde, normales y topología de PyMeshLab. Cada variante se reabrió y se contrastó con la fuente. Las cinco conservaron 106 bordes abiertos, cinco componentes por adyacencia de caras, cero aristas no manifold y característica de Euler −42. El informe X3 empleó otro conteo de componentes y aquí se aplica el mismo criterio a cada fila. La fuente no tiene atlas ni materiales. La ruta nueva rechaza entradas con esos atributos para evitar pérdidas silenciosas.

| Triángulos | Tiempo CPU con controles (s) | IoU mínima en tres vistas | Caras con autointersección | Resultado |
| ---: | ---: | ---: | ---: | --- |
| 500.000 | 9,18 | 0,99997 | 4 | Rechazada |
| 200.000 | 12,21 | 0,99987 | 4 | Rechazada |
| 100.000 | 13,39 | 0,99972 | 0 | Revisión estática |
| 70.000 | 13,76 | 0,99953 | 0 | Revisión estática e importación Unity |
| 40.000 | 13,03 | 0,99914 | 8 | Rechazada |

El control de 40.000 con colapso a extremos dio cuatro caras auto-intersectadas y también quedó fuera. Los renders a cámara fija conservan los controles de cada presupuesto como evidencia. El error RGB medio máximo entre vistas para la variante de 70.000 fue de 2,74 sobre 255. Unity 2022.3.22f1 guardó y cargó el prefab estático de esa variante en el proyecto aislado en 13,22 s. La prueba cubrió una malla estática y el importador AETHRYX. El prefab Humanoid, Poiyomi, visemas, físicas y las pruebas con el SDK de VRChat sobre el personaje neuronal siguen pendientes.

## Rig, Studio y KIRIA

El inspector modular añade el percentil 95 del cambio relativo de longitud de aristas por pose y cuenta acortamientos extremos. En una camiseta del control modular de Ascendant, la demostración produjo 24,71 % y la pose de brazos elevados 54,72 %. Ambas registraron cero contactos, cero vértices interiores y cero aristas reducidas a menos del 10 % de su longitud. Son métricas de deformación sobre el control existente. La cabeza neuronal continúa bloqueada para autorig por el registro anatómico.

En Neural Orchestra, **Revisar marcas anatómicas** abre un JSON de marcas existente, verifica las capturas, permite mover puntos de ajuste y control y proyecta una nueva revisión en segundo plano. **Comparar registro anatómico con ICP** guarda el informe y publica un resumen de sesión para la herramienta de solo lectura de KIRIA. El resumen de Studio conserva porcentajes, estado y recomendación sin exponer rutas ni archivos. Quedan pendientes selección de regiones para una entrega, persistencia por proyecto, admisión de modelos locales adicionales y ensayos comparativos en GPU y con caché caliente. El trabajador TripoSR mantuvo el límite CUDA durante la ejecución. No se verificó una política nueva de distribución de etapas ni una matriz física de cuantización.

La prueba de Tk movió una marca, generó anclas, evaluó el registro y recuperó el rechazo por la herramienta de KIRIA. Qwen3 0.6B INT4 en OpenVINO CPU interpretó correctamente el informe real de Niki y recomendó revisar correspondencias y añadir controles independientes. Con la misma consulta y evidencia, Intel AI Boost devolvió el mismo estado y acción, aunque atribuyó el rechazo genéricamente a «normativas». Se usó una caché NPU nueva en el directorio de evidencia.

| Dispositivo | Carga (s) | Primer token (ms) | Tokens/s | Tiempo interno (s) |
| --- | ---: | ---: | ---: | ---: |
| CPU | 1,58 | 648 | 59,76 | 2,83 |
| Intel AI Boost | 13,43 | 1.648 | 2,41 | 29,17 |

El worker seleccionó explícitamente el dispositivo en OpenVINO. Los tiempos corresponden a una consulta por dispositivo y a los campos de duración de ese worker. Se conserva la selección CPU de Studio. La suite detectó tres regresiones del contrato de contactos al añadir métricas. Se conservó el retorno histórico por defecto y Studio solicita las métricas explícitamente.

La suite final pasó 289 pruebas en 88,231 s. La prueba de la API antigua y la de la opción de deformación comparten un control independiente del candidato neuronal. OpenVINO enumeró Intel Core Ultra 7 265KF, RTX 5070 e Intel AI Boost.

## Reproducción

Desde el worktree de la misión, con el entorno compartido y los recursos locales existentes:

```powershell
..\.venv\Scripts\python.exe -m scripts.review_projected_landmarks PORTADORA.glb DESTINO.glb MARCAS.json REVISION
..\.venv\Scripts\python.exe -m scripts.review_anatomical_icp PORTADORA.glb DESTINO.glb REVISION/anchors.json ICP.json
..\.venv\Scripts\python.exe -m scripts.review_neural_budgets DESTINO.glb LODS 500000 200000 100000 70000 40000
..\.venv\Scripts\python.exe scripts/inference_triposr.py --source TRIPOSR --checkpoint PESOS --config CONFIG --dino-config DINO --image RECORTE.png --output NUEVO.glb --resolution 192 --seed 2333
..\.venv\Scripts\python.exe -m unittest discover -s tests
```

El código 1 de la revisión ICP indica rechazo. Los JSON, las capturas, los controles, las variantes verificadas y `UnityLOD` están en `user_images/singularity-x-20261212` del worktree padre, fuera de Git. La verificación de Unity se reproduce mediante `AethryxBridgeSmoke.TestStaticReview`, con `AETHRYX_UNITY_STATIC` igual al GLB de 70.000 y `AETHRYX_UNITY_STATIC_TRIANGLES=70000`.

El checkpoint de implementación `3c900371af96abbc866488403c193d2f1ea1eaa9` y el checkpoint funcional corregido `23d130f773fe1de1446a56b7abb75da68ee19d1b` se publicaron por avance lineal. Se verificó el segundo SHA con `git ls-remote` antes de publicar el informe.
