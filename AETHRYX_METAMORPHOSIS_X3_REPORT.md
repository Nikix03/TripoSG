# Genesis Metamorphosis X3

9 de diciembre de 2026 · Rama `kiria/genesis-metamorphosis-x3` desde `9f36fc46184731098593e86f5201cd56c4d99246`.

## Extracción facial

Se reutilizaron los campos guardados de Hunyuan con el mismo latente FP16 y decodificador FP32 de X2. `scripts/review_hunyuan_field.py --fill-enclosed` propaga el aire desde las seis caras de la rejilla con 26 vecinos. También conserva los pasos diagonales. Refleja sobre el nivel de extracción únicamente las muestras de aire encerrado. Marching Cubes Lewiner usa el mismo nivel y escala para cada par de control. Las métricas de cada extracción coinciden antes de exportar y al reabrir el GLB.

| Geometría | Caras | Componentes | Género dominante | Bordes abiertos dominantes | Cavidades eliminadas |
| --- | ---: | ---: | ---: | ---: | ---: |
| Crudo 128³, control y relleno | 242.608 | 161 | 1.466 | 0 | 0 |
| Crudo 256³, control y relleno | 1.019.584 | 29 | 1.374 | 0 | 0 |
| Envolvente X2 256³ | 988.522 | 9 | N/D | 106 | 0 |
| Envolvente X3 256³ | 987.482 | 6 | N/D | 106 | 3 |

La envolvente reutiliza cierre de dos celdas, sigma 0,55 y nivel −0,35. El relleno eliminó 286 muestras de aire de la envolvente, con 147 en la cavidad mayor. La geometría toca el límite del campo. La clasificación explica qué aire podría eliminar este método. Los canales accesibles desde el exterior, las láminas conectadas y los bordes abiertos quedan fuera del relleno.

La comparación de las envolventes a cámara fija dio IoU 1,000 en frente, perfil y espalda. El error RGB absoluto medio en escala 0–255 fue 0,000, 0,00044 y 0,00113, respectivamente. El control 128³ muestra estrías pronunciadas. El relieve de nariz, labios y mentón es más legible a 256³. Las envolventes muestran irregularidades en párpados y mejillas y un borde superior recortado. La vista lateral y la posterior se infieren desde la referencia frontal. El campo se trató como señal de ocupación. Su magnitud carece de calibración como distancia física. La extracción adaptativa, la reparación localizada y el filtrado de láminas comunicadas requerirían controles espaciales sobre párpados y labios. Se detuvo el barrido de resolución en 256³.

### Recursos físicos

Las etapas de extracción se ejecutaron en serie con el perfil Máximo rendimiento y las reservas iniciales de 3.072 MiB de RAM y 1.024 MiB de VRAM. La RTX 5070 reportó 12.227 MiB de VRAM. La clasificación y la extracción reutilizaron datos en disco y se ejecutaron en CPU. La temperatura y VRAM corresponden al dispositivo completo.

| Ensayo | Tiempo (s) | RSS máx. (MiB) | RAM libre mín. (MiB) | VRAM libre mín. (MiB) | GPU máx. (°C) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Relleno crudo 128³ | 1,81 última muestra | 409 | 14.026 | 10.441 | 46,58 |
| Relleno crudo 256³ | 6,97 | 1.648 | 12.664 | 10.417 | 47,41 |
| Relleno de la envolvente 256³ | 6,94 | 1.276 | 12.973 | 10.442 | 46,58 |

Los 128³ y 256³ designan la resolución de extracción. Los arreglos muestrean 129 y 257 posiciones por eje, respectivamente. Los CSV contienen los intervalos muestreados de CPU, RAM, VRAM y temperatura. Las reservas se mantuvieron. X3 reutilizó inferencias CUDA de X2. El backend NPU de Foundation conserva su evidencia previa con ISNet.

## Anatomía híbrida y regeneración regional

`python -m scripts.review_hybrid_surface PORTADORA.glb DESTINO.glb ANCLAS.json INFORME.json CANDIDATO.glb` ajusta una superficie estática con UV. Ambos GLB deben coincidir con las huellas del JSON de anclas. Se comprueba que cada ancla cae sobre su superficie, que hay al menos cuatro puntos de ajuste con rango tridimensional y que los dos o más controles independientes son distintos. El registro es una similitud propia seguida de una interpolación no rígida thin-plate spline sobre los residuos. El ensayo propone una copia solo si mejora el error máximo independiente, queda dentro del 2,5 % de la diagonal de las anclas de ajuste y respeta los límites de desplazamiento residual de 8 %, relación de aristas de 0,60–1,60 y orientación de las caras. Las herramientas de deformación siguen requiriendo pruebas de autointersección y poses.

El control sintético de 642 vértices y 1.280 caras aplicó un desplazamiento conocido y empleó 37 anclas de ajuste y 13 independientes. El error máximo independiente bajó de 2,783 % a 0,219 %, con aristas entre 0,900 y 1,107 de su longitud tras el registro inicial, sin caras invertidas ni degeneradas detectadas. Reabrir el GLB confirmó índices, UV y transformación de instancia. El ajuste y exportación tardaron 0,048 s en CPU. El control pertenece a la prueba del método. Para Niki aún faltan la portadora anatómica revisada y puntos 3D independientes de boca, ojos, mandíbula y cuello. La transferencia de relieve debe proteger aberturas y comprobar desviación y contactos. La reproyección de texturas y materiales y la integración con el esqueleto requieren controles propios sobre esa portadora.

Neural Orchestra permite registrar un trabajo Hunyuan para cada una de las once regiones solicitadas a partir de un recorte alfa revisado. Conserva referencia y GLB mediante SHA-256, parámetros, runtime, transformaciones de nodo, conteos y estado pendiente. Solo rostro y cabeza aislados reciben el diagnóstico facial. Se verificó el recorrido de la cola con un trabajador de prueba, y la envolvente física X3 registró uno de estos diagnósticos con sus 106 bordes abiertos. La región hoy designa el recorte sometido al motor. La selección entre distintos motores regionales, el ensamblaje y la aceptación artística siguen pendientes.

## Identidad de Niki

La frontal original aporta el criterio de silueta y el diseño de ojos, labios y mandíbula. La geometría facial conserva relieve reconocible a 256³. Los GLB de este ensayo carecen de UV y materiales de identidad, y muestran deformación y fusión local. La heterocromía se registra desde el punto de vista del personaje, con ojo derecho rosa e izquierdo celeste. Cabello rubio con degradados rosa y celeste y trenzas, corona, atrapasueños, Hamsa, Árbol de la Vida, vestuario negro, rosa y dorado, botas, cristales, cadenas y adornos siguen como criterios de la referencia original para candidatos de sus regiones.

Los primeros planos de manos son el control histórico reutilizado de X2. El experimento X3 no generó dedos ni reconstruyó profundidad de mano. El avatar permanece pendiente de revisión anatómica y el AutoRig definitivo sigue sin iniciar.

## Motores y licencias

| Candidato | Admisión para AETHRYX |
| --- | --- |
| SOAP | El flujo publicado estima landmarks, máscara y vistas y usa FLAME como inicio consistente de forma y expresiones. La configuración incluye CUDA 11.8 y componentes nativos. La licencia académica FLAME cubre investigación científica no comercial para las versiones listadas. Las condiciones de SOAP, modelos precisos, ojos y activos deben quedar resueltas antes de probar o distribuir. [SOAP](https://github.com/TingtingLiao/soap) · [FLAME](https://flame.is.tue.mpg.de/modellicense.html) |
| StdGEN | Prioridad de investigación para cuerpo, ropa y cabello. El entorno publicado usa PyTorch 2.1 y CUDA 11.8, con extensiones nativas por validar en Windows Blackwell y Torch cu128. El código y la ficha de pesos señalan Apache-2.0. El repositorio de pesos ocupaba 22,1 GB en el registro X2 y el checkpoint externo de SAM requiere su propia revisión. Quedan pendientes la prueba de importaciones nativas y una medición de memoria. [Código](https://github.com/hyz317/StdGEN) · [Pesos](https://huggingface.co/hyz317/StdGEN/tree/main) |
| Pixal3D | Proyecta características de píxel en 3D. La rama principal usa TRELLIS.2 y admite cámaras calibradas y pesos multivista separados. Documenta `--low_vram` y `ATTN_BACKEND=sdpa`, con NATTEN como dependencia independiente. Una prueba en 12 GiB requiere resolver NATTEN, el resto de extensiones, los pesos y sus condiciones. [Pixal3D](https://github.com/TencentARC/Pixal3D) |
| PartField | La agrupación jerárquica de caras puede sugerir cortes de geometrías fusionadas. Cada corte requiere validación anatómica y UV. La licencia NVIDIA restringe el uso a investigación y educación no comerciales. Evaluación segregada del producto y con términos de checkpoint pendientes. [PartField](https://github.com/nv-tlabs/PartField) · [Licencia](https://github.com/nv-tlabs/PartField/blob/main/LICENSE) |
| UniRig y Make-It-Animatable | Ambos publican código MIT. UniRig genera esqueleto y pesos con checkpoints separados de los datos y extensiones como spconv y PyG. Make-It-Animatable permite comparar pesos y animación sobre una malla existente. El fixture de 53 articulaciones es el control para comparar contacto, plegado, pesos normalizados y retarget de dedos. Se debe verificar licencia y dependencias de cada peso antes de usarlo. [UniRig](https://github.com/VAST-AI-Research/UniRig) · [Make-It-Animatable](https://github.com/jasongzy/Make-It-Animatable) |
| Charakuru | Referencia de experiencia de usuario por revisión intermedia de mallas, repetición parcial y Blender automatizado. Usa servicios de Tripo y su licencia de código visible 1.2 restringe la reutilización y la redistribución. La investigación utilizó la descripción pública del producto. [Charakuru](https://github.com/nanocle/Charakuru) · [Licencia](https://github.com/nanocle/Charakuru/blob/main/LICENSE) |
| PAniC-3D y HaMeR | Se conserva el registro X2. PAniC-3D requiere verificar las condiciones de los pesos y dependencias EG3D. HaMeR usa MIT para código y MANO tiene términos propios. La referencia de manos debe mostrar puntos independientes y dedos separados antes de probar transferencia de forma. [PAniC-3D](https://github.com/ShuhongChen/panic3d-anime-reconstruction) · [HaMeR](https://github.com/geopavlakos/hamer) · [MANO](https://mano.is.tue.mpg.de/license.html) |

## Unity, expresiones y VRM

El manifiesto VPM de la copia de Ascension X2 confirma VRChat Avatars/Base 3.10.6, Poiyomi 10.0.32, ThryEditor 2.74.4, VRCFury 1.1539.0, Modular Avatar 1.19.4, NDMF 1.15.1, AAO 1.9.25, Gesture Manager 3.9.9, Av3Emulator 3.5.2, Avatars 3.0 Manager 2.1.2, AudioLink 3.1.2 y EasyQuestSwitch 1.4.0. El fixture histórico mide 69.702 triángulos, 53 huesos, 15 visemas, 23 morphs y cero PhysBones en la vista optimizada. AAO pasó de 36 a 18 skinned renderers y quedó en 21 ranuras y 133,75 MB. La clasificación física anterior fue **Very Poor**.

En una segunda copia aislada, Unity 2022.3.22f1 conectó por IPC al Licensing Client y la API del SDK midió tres variantes del fixture. Se descartó un primer intento comparativo porque el prefab seleccionado tenía 80.382 triángulos. La segunda ejecución reusó el prefab de 69.702 triángulos, confirmado mediante el SDK.

| Variante del fixture | Texturas SDK (MB) | Skinned renderers | Ranuras | PC SDK |
| --- | ---: | ---: | ---: | --- |
| AAO | 133,75 | 18 | 21 | Very Poor |
| AAO y Poiyomi | 74,56 | 18 | 21 | Very Poor |
| AAO y Poiyomi con BC7 | 34,25 | 18 | 21 | Very Poor |

BC7 se aplicó en memoria a 13 texturas referenciadas por `_MainTex` y `_EmissionMap` de materiales copiados. La reducción frente al control Poiyomi fue 54,07 %. Las tres variantes conservaron 69.702 triángulos, 53 huesos, 15 visemas y 23 morphs. En las capturas aisladas a 900 × 900, la IoU de primer plano fue 1,000 y el error RGB medio 0,073 sobre 255. Esa comparación cubre una cámara y una iluminación. La equivalencia de todos los canales al convertir a Poiyomi y el comportamiento de emisiones, toggles y transparencias en movimiento precisan pruebas adicionales. La compresión sigue como ensayo local. El SDK atribuyó **Very Poor** en PC a `SkinnedMeshCount`. El ensayo tardó 22,11 s, con 2.858 MiB de RSS máximo del editor, 11.626 MiB de RAM libre mínima, 10.256 MiB de VRAM libre mínima y 43,23 °C de temperatura máxima de GPU.

Para Medium en PC, la documentación fija hasta 8 skinned renderers, 16 ranuras, 110 MB de texturas y 70.000 triángulos. Good baja a 2 renderers, 8 ranuras y 75 MB. TexTransTool puede combinar UV y texturas en un atlas no destructivo. Está ausente del manifiesto auditado. Agrupar materiales Poiyomi exige comparar sus propiedades, emisiones, máscaras, transparencias y UV con el control y comprobar el orden de atlas y AAO en NDMF. La compresión y el atlas requieren paridad visual, mientras que la consolidación debe conservar los toggles y los deltas faciales. La licencia TexTransTool declara MIT para la mayoría de sus archivos y restricciones específicas para imágenes. [Límites PC y móviles](https://creators.vrchat.com/avatars/avatar-performance-ranking-system/) · [AtlasTexture](https://ttt.rs64.net/docs/Reference/AtlasTexture) · [Licencia de TexTransTool](https://github.com/ReinaS-64892/TexTransTool/blob/master/LICENSE.md)

`vpm` no se encontró y la sonda de `dotnet` confirmó ausencia del SDK .NET. La documentación requiere .NET 8 SDK. Unity Direct puede comprobar en el futuro un proyecto con `vpm check project`, preparar una copia o crearla con plantilla Avatar y resolver solo las dependencias autorizadas de su manifiesto. El importador y la preparación offline del descriptor, FX, menús y parámetros conservan la evidencia de Ascension X2. [Creator Companion CLI](https://vcc.docs.vrchat.com/vpm/cli/)

El SDK 3.10.6 instalado expone seguimiento nativo en `VRCAvatarDescriptor` y un validador de mapeos. La especificación integra visemas, mirada y párpados con conjuntos de blendshapes de Unified Expressions, admite OSC y computa operaciones para el rango. La extensión de AETHRYX debe vincular por región y nombre verificado del morph, guardar visemas de audio, mirada, parpadeo, cejas, sonrisa, mandíbula y emoción como acciones semánticas y añadir sus mapeos nativos tras validar deformaciones. El fixture conservó 15 visemas. El seguimiento con un dispositivo y su evaluación en Gesture Manager siguen pendientes. [SDK 3.10.6](https://creators.vrchat.com/releases/release-3-10-6/) · [Face Tracking](https://creators.vrchat.com/avatars/face-tracking/)

VRM 1.0 se registró como destino adicional para VTubing desde el mismo máster editable. UniVRM documenta Unity 2022.3 LTS desde v0.128.0 y los paquetes `com.vrmc.gltf` y `com.vrmc.vrm`. El ensayo futuro debe comprobar `VRMC_vrm` Humanoid, expresiones, LookAt, metadatos de permisos, materiales MToon y `VRMC_springBone`. Los perfiles GLB, FBX, Unity, VRChat PC y VRChat Quest requieren validaciones independientes. El fixture actual supera los límites móviles de triángulos, ranuras, texturas y renderers. UniVRM no se instaló. [VRM](https://vrm.dev/en/) · [UniVRM](https://github.com/vrm-c/UniVRM)

## Evidencia y verificación

| Evidencia local | Contenido |
| --- | --- |
| `user_images/metamorphosis-x3/face-exterior-review/comparison.png` | Referencia recortada y primeros planos frontal, lateral y posterior de 128³, 256³, envolvente X2 y relleno X3 |
| `user_images/metamorphosis-x3/face-fill-ab/provenance.json` | Comparación directa de las dos envolventes, huellas y métricas por vista |
| `user_images/metamorphosis-x3/{raw-fill-128,raw-fill-256,envelope-fill-256}.{glb,json,csv}` | GLB, topología y recursos de cada extracción |
| `user_images/metamorphosis-x3/hybrid-fixture/` | Portadora, destino, anclas, informe, candidato reabierto y lámina del control |
| `user_images/metamorphosis-x3/regional-review.json` | Diagnóstico facial ejecutado sobre el GLB físico |
| `user_images/metamorphosis-x3/fixture-69702-poiyomi-{aao,bc7}x3.png` | Capturas Unity con cámara e iluminación fijas |
| `user_images/metamorphosis-x3/Unity-X3-fixture-69702.*` | Estadísticas del SDK, licencia, compilación y muestras de recursos |
| `user_images/metamorphosis-x3/manifest-evidencia.json` | Huellas y tamaños para identificar los archivos de esta entrega |
| `../metamorphosis-x2-worktree/user_images/metamorphosis-x2/hands-baseline.png` | Primeros planos de manos del control histórico |

Pasaron 15 pruebas dirigidas de topología, ajuste y cola y la suite completa de 287 pruebas en 95,851 s con el entorno compartido `..\.venv\Scripts\python.exe -m unittest discover -s tests`. Los checkpoints funcionales fueron `44cc6d0` y `d3ed1c3`. Los artefactos privados se conservan fuera de Git. Foundation conserva el estado de distribución pendiente de aprobación independiente.
