# AETHRYX Master Roadmap · Genesis Final Horizon

**Corte de auditoría: 5 de diciembre de 2026, Chile.** Dirección técnica Kiria. Base de código auditada `kiria/genesis-rebirth` en `6f3d598`, incluidos los cambios visibles del fundador en el diálogo de hojas. Alcance artístico Omega y de distribución/mantenimiento Foundation. [Estado histórico](AETHRYX_STATUS.md) · [Foundation](AETHRYX_FOUNDATION.md) · [Traspaso](AETHRYX_AGENT_HANDOFF.md)

## Cuánto falta

AETHRYX tiene un editor operativo, tres reconstrucciones físicas experimentales de Niki, una ruta procedural de entregas reproducible y un puente Unity ensayado. Falta demostrar **un recorrido continuo y reproducible desde una referencia real hasta un avatar reconocible, riggeado y aceptado en Unity**, conservando el proyecto editable. Para 1.0 faltan además calidad consistente en varias referencias, componentes anatómicos editables, validación oficial de VRChat y una distribución mantenible. La evidencia disponible permite ordenar estas dependencias. La duración depende de las iteraciones artísticas, las pruebas de plataforma y las aprobaciones de distribución.

**Cómo leer el inventario.** *Implementado* significa que existe código utilizable por un punto de entrada indicado. *Prueba de software* cubre suite, fixture controlado o simulación. *Prueba física* identifica hardware, artefacto, editor o SDK que se ejecutó. *Pendiente* registra la aceptación que falta. Una prueba física histórica se atribuye a su escena y versión. Los candidatos aislados aparecen con su propio punto de entrada.

## First Life · activos locales comprobados

Base de las rutas: `external/charactergen-experiment/outputs/`. El directorio es privado y está ignorado por Git. Se comprobó la presencia de los archivos y las cinco huellas del manifiesto de geometría.

| Entrega | Ruta |
|---|---|
| Cuatro PNG individuales, 512 × 768 | [Derecha](external/charactergen-experiment/outputs/first-life-02/view-00.png) · [Espalda](external/charactergen-experiment/outputs/first-life-02/view-01.png) · [Izquierda](external/charactergen-experiment/outputs/first-life-02/view-02.png) · [Frente](external/charactergen-experiment/outputs/first-life-02/view-03.png) |
| Segmentación y lámina 2D | [Entrada segmentada](external/charactergen-experiment/outputs/first-life-02/source-segmented.png) · [Revisión de vistas](external/charactergen-experiment/outputs/first-life-02/four-view-review.png) |
| Modelos 3D | [OBJ nativo](external/charactergen-experiment/outputs/first-life-3d-01/model-00.obj) · [MTL](external/charactergen-experiment/outputs/first-life-3d-01/model-00.mtl) · [OBJ con color por vértice](external/charactergen-experiment/outputs/first-life-3d-01/output.obj) · [GLB texturizado](external/charactergen-experiment/outputs/first-life-3d-01/output.glb) |
| Textura y UV | [Albedo](external/charactergen-experiment/outputs/first-life-3d-01/texture_kd.jpg) · [UV NPZ](external/charactergen-experiment/outputs/first-life-3d-01/tex_info.npz) |
| Capturas | [Texturizadas y rostro](external/charactergen-experiment/outputs/first-life-3d-01/textured-front-side-rear.png) · [Frente](external/charactergen-experiment/outputs/first-life-3d-01/comparison/charactergen-front.png) · [Lateral](external/charactergen-experiment/outputs/first-life-3d-01/comparison/charactergen-side.png) · [Espalda](external/charactergen-experiment/outputs/first-life-3d-01/comparison/charactergen-rear.png) · [Comparativa de motores](external/charactergen-experiment/outputs/first-life-3d-01/comparison/engine-review.png) |
| Trazabilidad | [Métricas 2D](external/charactergen-experiment/outputs/first-life-02/metrics.json) · [Registro 2D](external/charactergen-experiment/outputs/first-life-02/run.log) · [Métricas 3D](external/charactergen-experiment/outputs/first-life-3d-01/metrics.json) · [Registro 3D](external/charactergen-experiment/outputs/first-life-3d-01/run.log) · [Validación y huellas](external/charactergen-experiment/outputs/first-life-3d-01/geometry-validation.json) |

RTX 5070, ejecución offline y secuencial. 2D con semilla 2333, DDIM 40 pasos, guidance 5 y FP16/SDPA, 587,75 s y 2.809 MiB CUDA asignados de pico. 3D con condicionamiento 504 × 504, DMTet 256, Open3D y albedo de 1.024 px, 221,20 s y 3.814 MiB asignados de pico. El GLB contiene 112.038 vértices, 201.644 caras, UV y Base Color embebida. El OBJ analizado tras soldar por posición dio 34 componentes topológicos y cierre de aristas. SHA-256 del GLB `1c233a7e0c11d3d2b3c00b9ca0712489f087f9045e3e0eca7d0859ac68760511`. El primer intento 2D falló en atención y el reintento restituyó el condicionamiento de referencia. [First Life](AETHRYX_STATUS.md#4-de-diciembre-de-2026--genesis-awakening--first-life)

CharacterGen aporta pose A y textura y hace más legibles la ropa y la silueta que TripoSR. TripoSG conserva mejor la pose y varios accesorios de la ilustración, con fragmentación y sin UV en este ensayo. CharacterGen perdió la heterocromía y degradó rostro, dedos y accesorios. Las cuatro vistas son sintéticas y el GLB sigue sin retopología aprobada, partes anatómicas confirmadas, rig, importación Unity validada ni prueba VRChat. Se requiere revisión de licencias de SD 2.1, CharacterGen y nvdiffrast antes de considerar su distribución.

## OneClick · recorrido real y puertas de aceptación

1. **Entrada.** `app.py::generate_avatar_unity` deriva a imagen/hoja o malla. La ruta de imagen revisa recortes y asigna referencias, con frontal obligatorio. Genesis admite frontal/lateral/posterior calibradas y guarda referencias auxiliares. `character_sheet` también permite seleccionar qué panel alimenta la generación monovista.
2. **Geometría desde imagen.** `AnatomyDialog` usa alfa/ISNet, pose, proporciones, silueta y, opcionalmente, See-through. Ajusta una plantilla y genera piezas procedurales. Con vistas calibradas hay ajuste asistido y opción de volumen semántico. El indicador `multiview_reconstruction` de esta ruta puede activarse por cantidad de vistas guardadas y requiere una procedencia más precisa. TripoSG/TripoSR salen por el flujo de generación local; CharacterGen sale por su lanzador experimental.
3. **Geometría desde malla.** `aethryx_oneclick.create_mesh_project` conserva componentes, aplica transformaciones de instancia a copias, exige volumen del candidato y registra selección manual y clasificación topológica. Guarda `.aeth`, malla editable y datos de referencia. Proyecta color desde el frente en la entrega y conserva las vistas auxiliares.
4. **Entrega.** `aethryx_delivery.build_reviewed_delivery` conserva entradas y hashes, prepara texturas y variantes articuladas, audita GLB y genera ZIP Unity y manifiesto. `ComponentJobs` registra reintentos, cancelación e interrupción. Revisar que las operaciones largas respeten cancelación y no promuevan resultados parciales. El ZIP es un paquete para preparar/importar en Unity con el editor.
5. **Unity.** `AethryxImporter` interpreta el GLB nativo, construye activos y Humanoid, y permite revisar materiales y animación. Se reabrió el informe físico existente `G:/unity/AETHRYXUnityValidation/Assets/AETHRYXValidation/unity-import-smoke.txt`. Unity 2022.3.22f1 pasó el fixture procedural con 42 renderers, 53 huesos, 23 blendshapes, 39 materiales texturizados, un clip, Humanoid válido y deformación de brazo de 0,162894. El manifiesto del proyecto local de este smoke no lista VRChat SDK, Poiyomi ni FBX. El registro cubre el fixture. Falta ejecutar el recorrido completo sobre un avatar reconstruido y revisar su aspecto y deformación dentro del editor. [Código Studio](app.py) · [Entrega](aethryx_delivery.py) · [Paquete Unity](unity/com.nikix.aethryx/README.md)

## Inventario por módulo

| Módulo o grupo | Implementación y conexión | Validación y pendiente |
|---|---|---|
| `AETHRYXStudio.py`, `app.py`, lanzadores, `packaging/forge/editor.py` | Studio Tk, menús, escenas, consola, importación, edición, exportación y supervisor opcional. Lanzadores de estudio y TripoSG. | Tk histórico con acciones reales y EXE de ensayo. Falta ejecutar la misma matriz sobre el siguiente instalador completo. |
| `studio_project.py`, `studio_metadata.py` | Proyectos .aeth, rutas y ajustes, recuperación de escena y de generación, etiquetas y configuración del producto. | Reapertura, recuperación y preservación de proyectos en pruebas de UI/instalación. Agregar migración y recuperación a la matriz de versiones publicables. |
| `character_sheet.py`, `character_sheet_dialog.py` | Regiones manuales, recortes confirmados y vista principal. El botón local «Aplicar y generar malla» ya tiene consumidor en `app.py`. | Pruebas de datos y flujo histórico de hojas. La modificación del fundador queda sin aceptación visual específica de esta auditoría. |
| `aethryx_reference.py`, `aethryx_engines.py`, `mask_dialog.py` | Inventario, pose, segmentación, paleta, regiones semánticas visibles, calibración y máscara editable. | ISNet CPU/NPU, See-through CUDA y análisis de referencias físicos. La segmentación de píxeles visibles aún requiere convertir clases a partes 3D confirmadas. |
| `aethryx_anatomy.py`, `anatomy_dialog.py`, `aethryx_profiles.py`, `proportion_dialog.py` | Plantilla y ajuste de cuerpo, perfil, landmarks, caras locales, vistas calibradas y volumen visual opcional. | Seis corridas Omega desde imágenes con auditoría PC local. Persisten anatomía ocluida, discrepancias de pose, manos, pies y generalización de prendas. |
| `aethryx_anime.py`, `aethryx_modular.py`, `modular_dialog.py` | Cuerpos esculpidos, ojos e iris independientes, cara, cabello, capas, prendas, calzado, accesorios, regiones ocultables y edición de piezas. | Evidencia procedural y numérica en varias poses. Mangas y prendas han pasado casos concretos. Hay contactos en otros casos; cabello regional TripoSG/TripoSR, guantes con dedos y ropa intercambiable siguen pendientes de aceptación. |
| `aethryx_materials.py` | UV, gradientes, normales procedurales, atlas, controles PBR y proyección de color. | Texturas/UV vistas en Unity sobre fixture y verificadas en entregas locales. Quedan costuras, detalle ocluido, fidelidad artística y compatibilidad de shaders de terceros. |
| `aethryx_avatar.py`, `aethryx_geometry_recovery.py`, `scripts/recover_geometry.py` | Árbol, transformaciones, separación topológica, simetría, reparación, copias para retopología y recuperación conservadora por CLI. | TripoSG de Niki tiene copia recuperada de 1.433.828 caras y 640 componentes con volumen positivo, con fuente y ejes conservados. Los presupuestos de 300k/150k/70k se rechazaron. El candidato AutoRig de 10.000 caras también perdió cierre. Revisar riggeabilidad y rotular componentes confirmados por separado. |
| `aethryx_rig.py`, `pose_dialog.py` | Humanoide, pesos, previews, poses, morphs, visemas y cadenas capilares, con variantes de entrega. AutoRig de Studio usa selección manual y puertas geométricas. | 53 huesos, 23 morphs y 15 visemas en fixtures; se observó brazo, ojo unilateral y visema AA en Unity. Cadenas de 105 articulaciones en entregas Omega y deformación numérica. Falta fuente generada aprobada, lip sync real, revisión de todos los canales y pruebas dinámicas extremas. |
| `aethryx_oneclick.py`, `aethryx_delivery.py`, `aethryx_bridge.py` | Preparación de malla, exportación, auditoría de skin/morphs/texturas, variantes y ZIP Unity. | Fixture en Unity y entregas auditadas en disco. Conciliar perfiles, manifestar origen de la geometría y verificar importación de una entrega reconstruida desde el editor. |
| `aethryx_generation.py`, `aethryx_model_weights.py`, `aethryx_workers.py` | Elección y sonda TripoSG/TripoSR, comandos de workers, resolución local de pesos/offline y cierre de descendientes. Comparador regional accesible en cola. | Los dos motores ejecutaron sobre Niki. `scripts/inference_triposg_scribble.py` e `inference_vae.py` son rutas CLI de investigación. CharacterGen es CLI aislado. Integración de candidatos generativos por parte pendiente. |
| `aethryx_jobs.py`, `jobs_dialog.py` | Cola persistente de generación, entregas y exportaciones; comparación, aceptación y reintentos. Recuperación de generación adicional en `studio_project.py`. | Cancelación real de TripoSR y reintento, interrupciones y reapertura verificadas en Tk. Falta recuperación transaccional común y cobertura del apagado en las etapas nuevas de modelos. |
| `aethryx_viewer.py`, `aethryx_rendering.py`, `scripts/render_mesh_cameras.py`, `scripts/render_genesis_avatar.py` | Visores Studio/PyVista, cámaras, selección, previsualización y capturas ortográficas. | Capturas First Life; `--front-z -1` ajusta la cámara del GLB CharacterGen. Medir escenas complejas y conservar el frente por metadato cuando corresponda. |
| `aethryx_blender.py`, `scripts/blender_export.py` | Sonda y exportación mediante Blender externo en segundo plano. | El registro del worktree no confirma Blender físico. Se mantiene el camino Unity sin interfaz Blender; validar FBX con un ejecutable autorizado en un ciclo aparte. |
| `aethryx_adaptive.py`, `aethryx_preflight.py`, `aethryx_inference_backend.py`, `aethryx_runtime.py` | Inventario, perfiles, admisión RAM, presupuesto CUDA, runtimes aislados, fallback ONNX CPU y caché NPU, rutas en modo instalado. | RTX 5070 verificada al corte, 12.227 MiB dedicados y 5.900 MiB libres en la instantánea. Foundation midió históricamente 31,63 GiB RAM. Los topes 4/6/8/12 GiB se probaron en una GPU, con reserva efectiva. TripoSR real bajo tope de 4 GiB. ISNet en Intel AI Boost confirmado por OpenVINO; CPU fallback ejecutado y timeout simulado. Falta matriz física, RAM máxima por ruta, NPU por proceso y control de coexistencia. |
| `aethryx_tools.py`, `kiria_dialog.py` | Herramientas estructuradas, diagnósticos deterministas, consultas de solo lectura, propuestas y confirmación, cola y revisión de escena. | Tk histórico y sonda local real. La validación ligera de avatar es un placeholder con alcance limitado. Falta una vista única de evidencia de proyecto y diagnóstico por etapa. |
| `aethryx_kiria_local.py`, `aethryx_ollama.py` | Qwen3 0.6B INT4 en OpenVINO **CPU** con worker, contexto acotado y cancelación; proveedor Ollama loopback opcional. La conversación CPU guarda hasta dos turnos optativos de esa ventana; Ollama guarda hasta diez mensajes en memoria. | OpenVINO CPU ejecutado en esta auditoría. Ollama tuvo rechazo loopback histórico. Proyectos, cola e informes tienen persistencia propia; memoria conversacional persistente, exportación, retención y borrado por proyecto quedan pendientes. |
| `aethryx_sentinel.py`, `aethryx_feedback.py` | Supervisor de último cierre anormal, informes SQLite, agrupación, clasificación, prioridad, estados, exportación sanitizada e historial. | Cierre controlado y exclusión de texto sensible en JSON probados. Pendiente unificar observabilidad, retención, consentimientos y reporte de fallos de procesos externos. Connect remoto, API autenticada y Developer Center siguen en diseño. |
| `aethryx_hub.py`, `aethryx_phoenix.py` | Hub independiente de proyectos/hardware; selección de releases, manifiesto RSA, staging, verificación, activación, recuperación y rollback. | Hub congelado arrancó. Phoenix tiene pruebas de firma y fallos controlados; falta ciclo entre dos versiones internas, clave real y smoke en instalación limpia. |
| `packaging/forge`, `scripts/forge_inventory.py`, `scripts/forge_runtime_lock.py` | Build PyInstaller/Inno, CPython privado, aislamiento de workers, inventario, locks y SBOM. | Pre-Alpha.2 completó instalación, reparación y desinstalación en PC de desarrollo y preservó datos sintéticos. Existe el instalador final de 208.395.409 bytes en `external/forge-build/forge-prealpha2-verified-5250ffd1/installer/`. Pre-Alpha.3 y aprobación de distribución pendientes. |
| `unity/com.nikix.aethryx`, `scripts/AethryxBridgeSmoke.cs` | Importador GLB nativo y Humanoid, materiales Standard/Toon, consolidación en copia, FBX con paquete externo, descriptor, rendimiento y PhysBones mediante reflexión del SDK. | Unity y FBX en fixtures históricos; SDK 3.10.6 con evidencia en V4/V6. Falta volver a pasar el paquete actual en SDK oficial y ejecutar un avatar reconstruido. |
| `scripts/image_process.py`, `briarmbg.py`, `segment_see_through.py`, `openvino_isnet_worker.py`, `benchmark_cuda_budget.py`, `evaluate_anime_mask.py`, `evaluate_origin_mannequiny.py`, `triposg/` | Preprocesamiento, workers de segmentación, benchmark y evaluación; `triposg/` es backend upstream vendorizado usado por scripts de inferencia. | Workers principales tienen evidencia física en Guardian/Nexus. Evaluaciones y benchmarks son herramientas técnicas, con configuración y resultados independientes de OneClick. |

## VRChat, Poiyomi y PhysBones

- **SDK histórico.** En Unity 2022.3.22f1 con SDK Avatars 3.10.6 se comprobó descriptor, mirada, visemas, vuelta FBX y pivotes capilares/de accesorios en fixtures V4/V6. V6 PC Optimized registró 69.702 triángulos y 36 renderers; la prueba de consolidación bajó un fixture a 24. Persistió `VeryPoor` en PC. Las seis entregas Omega posteriores cumplieron controles **locales** PC con 8 renderers, 14–15 slots y 65.134–69.946 triángulos. Falta el ranking oficial de esas entregas.
- **PhysBones.** El editor configura cadenas existentes o pivotes para piezas aptas. Se observó deformación al girar pivotes y se comprobaron pesos y reposo. Quedan dinámica y colisiones en Play/cliente, distintas escalas y configuraciones PC/móvil.
- **Materiales y UX del SDK.** Toon Built-in propio probado. Poiyomi, ropa intercambiable, FX/playables y menús completos carecen de aceptación verificada. El plan Connect `BuildAndTest` está documentado. Quedan implementación/validación del paso oficial, plataforma activa, captura de resultados y flujo de publicación con autorización separada. [Historial Unity/SDK](AETHRYX_STATUS.md) · [Adaptador](unity/com.nikix.aethryx/Editor/AethryxVrchat.cs)

## Duplicidades y trabajo incompleto

| Hallazgo | Acción de hoja de ruta |
|---|---|
| `app.py` define `report_callback_exception` dos veces y Python usa la segunda versión. | Consolidar si se necesita la información de ambas rutas; crear regresión de errores en Tk sin guardar datos sensibles. |
| Las rutas Génesis, generación Tripo y CharacterGen producen mallas con garantías y procedencia distintas. AutoRig manual y Delivery tienen puertas diferentes. | Compartir contrato de malla candidata, ejes, componentes, hashes, colisiones y reporte. Conservar los puntos de entrada y separar ajuste de plantilla, inferencia y reconstrucción desde vistas calibradas. |
| `aethryx_tools.validate_avatar_placeholder` y los controles locales del puente tienen alcances diferentes de la comprobación Unity/VRChat. | Vincular resultados de validadores reales y mostrar qué nivel se ejecutó. |
| Modelos alternativos, recuperación por CLI, pelo generativo, volumen visual y pipelines de referencia tienen cobertura desigual. | Promover por pieza con evidencia semántica y pruebas comparativas. Mantener los candidatos rechazados y la ruta reversible. |
| Supervisor Sentinel, informes Connect y KIRIA Sentinel de Antigravity se solapan en registros, telemetría y persistencia. | Compartir datos y límites de privacidad cuando se apruebe integrar. Mantener la automatización de código fuera de la ruta de avatares. |
| KIRIA OpenVINO usa `external/kiria-runtime` y un manifiesto local para disponibilidad. | Resolver rutas desde el runtime instalado, comprobar las huellas al activar, y probar contexto, errores, cancelación y persistencia optativa. |

## Pendientes de Antigravity, Codex y Copilot

- `927ecbb` preserva el rescate de Antigravity. Su commit exacto queda fuera de la ascendencia de la base auditada. Cambios funcionales de pose, silueta, alfa, plantilla y prendas llegaron por la integración histórica descrita en el estado. El diferencial de la rama de rescate requiere revisión por función antes de portar algo adicional.
- `antigravity/overdrive` en `b79d0e0` contiene triaje e historial Connect y es ancestro de Genesis Rebirth. El worktree `antigravity/kiria-sentinel` en `58ca7e6` conserva seis archivos sin seguimiento: `aethryx_sentinel_agent.py`, `aethryx_sentinel_queue.py`, `aethryx_sentinel_runtime.py`, `aethryx_sentinel_ui.py`, `iniciar-kiria-sentinel.bat` y `tests/test_kiria_sentinel.py`. Se leyó código y su inventario de pruebas. El prototipo cubre cola SQLite, métricas, Ollama/OpenVINO, pausa/cancelación, revisión de ediciones y rollback; requiere revisión aislada de permisos, integridad y experiencia antes de cualquier incorporación. El worktree quedó intacto.
- Codex `019dcb5` y `2e4f050` están incorporados por ascendencia. La rama local Copilot `8cc80fd` está nueve commits detrás del fork `a9eaeb7`; esos nueve avances de referencia, Vision, generación anime, Adaptive, anatomía y Quality ya son ancestros de Genesis Rebirth. `318fe53` aporta la evaluación local Nikix y también figura en la historia de la base. Las ramas `kiria/studio-mvp` y `kiria/aethryx-phase2` conservan historia alternativa y requisitos (asistente, proveedores opcionales, MCP); revisar por capacidad antes de adoptar.
- En Genesis Rebirth quedaron intactos `character_sheet_dialog.py` y `.vscode/` del fundador. No hubo cambios de rama, instalaciones, fusiones ni publicaciones durante la auditoría.

## Priorización y aceptación del MVP

| Orden | Trabajo | Condición de cierre y dependencia |
|---|---|---|
| P0.1 | Elegir una referencia real autorizada y fijar caso Nikix/Niki más un caso independiente. Comparar CharacterGen, la copia ya recuperada de TripoSG y el baseline procedural en el mismo protocolo. La copia TripoSG sirve como control de forma; el simplificador rechazado queda fuera de la ruta de entrega. | Guardar capturas, entradas, fuente/derivados y criterios de rostro, ojos, silueta, ropa y accesorios. Elegir el motor según evidencia, RAM y uso permitido. |
| P0.2 | Recuperar y preparar una copia riggeable. Revisar anatomía y separar cuerpo, ojos, pelo y las piezas principales. Retopología y UV conservadoras; transferir albedo y revisar tonos/heterocromía. | Escala/ejes, topología y partes confirmadas, sin fallos críticos de cara, manos o colisión. La fuente permanece preservada. |
| P0.3 | Integrar candidato revisado al recorrido de Studio con selección explícita, contrato de procedencia, ruta offline y fallback. | Imagen → proyecto .aeth reabrible → copia riggeada → ZIP/GLB. Cancelar, reintentar y recuperar un fallo sin perder la fuente. |
| P0.4 | Abrir el avatar generado en Unity autorizado. | Prefab Humanoid, textura, pose, ojos, parpadeo y visema verificables con capturas. Revisión artística del fundador por separado. Para declarar MVP VRChat, añadir `BuildAndTest` local PC y resultado del SDK sobre ese mismo prefab. |
| P1 | Repetir el MVP en otra referencia y preparar piloto interno. | Instalación/actualización de dos builds en Windows limpio, dependencias explícitas, licencia interna y reporte reproducible. El piloto instalado tiene aceptación separada de la prueba artística. |

## Versión 1.0

1. Consolidar reconstrucción multivista calibrada y fallback monovista, edición semántica real, reparación y retopología reproducibles, transferencia de UV/rig y piel. Validar sobre referencias diversas con criterios artísticos explícitos, incluido pelo, manos, cara, accesorios y ropa con comportamiento en movimiento.
2. Completar retarget, expresiones, visemas y combinaciones de pose y mirada. Validar perfiles PC y móvil con el SDK, PhysBones dinámicos, colisiones, ropa/menús de VRChat, materiales y compatibilidad Poiyomi bajo versiones autorizadas.
3. Completar Foundation. Matriz física CPU/CUDA/NPU, AMD/Intel si se ofrecen, presupuestos reales incluidos 16/24 GiB, recuperación y degradación controlada. Comparar RAM residente, VRAM atribuida, consumo global y latencia en cada etapa. KIRIA con persistencia explícita, exportación/borrado, contexto reproducible y herramientas con permisos.
4. Firmar builds y manifiestos, endurecer dependencias y SBOM, documentar licencias y completar ciclo Forge/Phoenix con rollback en equipos limpios y rutas largas/Unicode. Separar los pesos opcionales de la distribución. Cerrar revisión de binarios nativos, avisos vigentes, términos de Inno Setup y licencias de cada candidato antes del lanzamiento.
5. Operación y mantenimiento. CI reproducible, matriz de regresiones, diagnóstico local por defecto, soporte y política de retención. Connect remoto, API, Creator/Developer Center y proveedores externos requieren autenticación, revisión de consentimiento y aceptación propia si entran en el alcance de 1.0.

**Bloqueos principales.** Calidad de cara y manos y separación semántica del candidato; contrato de entrega y prueba Unity de una generación real; estación con Unity/SDK autorizados; permisos de redistribución de pesos/runtime y de herramientas; comparación en equipos limpios. Blender y Poiyomi son dependencias opcionales de las capacidades respectivas. Ollama es opcional y el runtime local OpenVINO es distinto del backend NPU de ISNet.

## Git · cabezas auditadas

GitHub confirmó las cabezas del fork por el conector de solo lectura. El Git HTTPS local no pudo conectar por el proxy. Los hashes cortos identifican las referencias auditadas.

| Rama / checkout | Local | Fork confirmado |
|---|---|---|
| `kiria/genesis-rebirth` | `6f3d598` First Life | `86d65d4` traspaso |
| `codex/development` | `019dcb5` Forge onedir | `019dcb5` |
| `codex/kiria-awakening` | `2e4f050` OpenVINO CPU | `2e4f050` |
| `copilot/development` | `8cc80fd` analizador de hojas | `a9eaeb7` Quality fase 4 |
| `copilot/continuation` | `318fe53` referencia Nikix | `318fe53` |
| `antigravity/overdrive` | `b79d0e0` triaje Connect | `b79d0e0` |
| `antigravity/continuation` | `927ecbb` rescate | Sin rama en el listado confirmado |
| `antigravity/kiria-sentinel` | `58ca7e6` y seis archivos sin seguimiento | Sin rama en el listado confirmado |
| `nikix03-aethryx-vision` | `a9eaeb7` | Sin referencia homónima en el listado confirmado |
| `kiria/aethryx-phase2` / `kiria/studio-mvp` | Sin rama local correspondiente | `6644f12` / `0139b03` |
| `main` | `fc5c409` | `fc5c409` |
| CharacterGen aislado | `842ba45` sobre `042be19` | `origin/main` local registrado en `f329a83` |

Referencias del upstream TripoSG confirmadas mediante el conector `origin/main fc5c409` y `origin/scribble 442ee0b`. El fork tiene además las ramas de requisitos citadas arriba. [Fork](https://github.com/Nikix03/TripoSG/branches)

## Últimas verificaciones

- 4 de diciembre: 202 pruebas después de la corrección de cámaras; generación física First Life y validación de la malla y textura.
- 5 de diciembre: comprobación del worktree y ascendencia, lectura del importador y registro Unity existente, verificación de los artefactos y SHA-256 del GLB, sondas no intrusivas de GPU y consulta de las ramas del fork. La evidencia de reconstrucción, Unity, SDK e instalación conserva las fechas y configuraciones de sus ensayos.

- Suite del 5 de diciembre sobre el worktree actual: `.\.venv\Scripts\python.exe -m unittest discover -s tests`, 202 aprobadas en 157,435 s.
- Conversación KIRIA del 5 de diciembre: worker OpenVINO/Qwen3 0.6B INT4 en CPU, un prompt corto con evidencia local, 14 tokens en 14,27 s de pared y carga de 6,92 s. Respondió que faltaban datos para estimar el plazo del SDK. La prueba acredita una inferencia offline y el proceso CPU. Memoria persistente, robustez de respuestas, Ollama y pruebas con la UI empaquetada quedan pendientes de sus propios ensayos.
- Se comprobó la presencia del instalador interno Pre-Alpha.2 y el informe Unity existente. No se relanzó Unity, PhysBones, Forge ni los motores 3D durante esta auditoría. Los ensayos históricos indicados pueden reproducirse con autorización y sus dependencias locales.

## Registros de referencia

- [Omega y aceptación artística](AETHRYX_STATUS.md#genesis-omega) · [Arquitectura de calidad](AETHRYX_GENESIS_QUALITY.md) · [Fases Vision](AETHRYX_VISION_PHASE4.md)
- [Motores y comparación](AETHRYX_ENGINE_EVALUATION.md) · [TripoSG recuperado](external/renaissance-niki-recovery-20261202/triposg-recovered-high-quality.glb) · [Captura fuente/copia](external/renaissance-niki-recovery-20261202/source-vs-recovered.png)
- [Adaptación de recursos](AETHRYX_ADAPTIVE_ENGINE.md) · [Auditoría Guardian](AETHRYX_GUARDIAN_SECURITY.md) · [Criterios Foundation](AETHRYX_FOUNDATION.md)

## Actualización de Overdrive · 5 de diciembre

La tabla Git anterior conserva el corte de la auditoría integral. Se añadieron los checkpoints locales `a8ea485` y `8ae4795`, sin mover referencias remotas. En OneClick se corrigió el indicador antes derivado de la cantidad de vistas y se añadió procedencia explícita al proyecto y la entrega. El puente local audita mapas PBR y jerarquías; C# compila con los mapas de superficie y alfa, pendiente de importación física. KIRIA añade memoria CPU optativa con gestión local y el preflight admite inventarios de activos con SHA-256.

Se verificaron 204 pruebas, Studio Tk, fixture Chroma, cómputo CUDA, ISNet CPU y ReLU atribuida a Intel AI Boost. El próximo hito P0 sigue siendo un candidato neuronal apto que llegue a Unity con identidad y deformación revisadas. Unity batch abortó en licencias (199). La validación de VRChat y la aceptación de distribución siguen abiertas. [Informe y artefactos](AETHRYX_OVERNIGHT_REPORT.md)

## Actualización de Genesis Unification · 5 de diciembre

OneClick abre una ruta privada CharacterGen para imagen, hoja, cuatro vistas o reutilización de un GLB. La cola existente recupera etapas y hace visible el resultado a KIRIA. Se ejercitó con First Life en Tk y con un fallo 3D simulado. La aceptación manual de la malla y la preparación del rig están separadas. Los checkpoints `afcdb8a` y `f3d97e8` añaden la integración y la búsqueda del runtime CPU de KIRIA para Forge.

El MVP artístico y de plataforma conserva el mismo criterio de cierre. Hace falta una copia neuronal aprobada anatómicamente y un ensayo Unity/VRChat con esa copia. [Informe de Unification e instrucciones](AETHRYX_UNIFICATION_REPORT.md)

Forge produjo un build onedir privado y este arrancó con PATH mínimo y datos aislados. Las 206 pruebas de la suite final pasaron. El ciclo de distribución y reversión en una máquina limpia conserva su aceptación independiente.

### Seguimiento de mallas neuronales

La preparación reconoce costuras UV como continuidad topológica sin eliminar sus coordenadas. CharacterGen puede proporcionar un GLB de revisión sin suavizar. En First Life, el derivado retuvo 201.644 caras y textura y mostró 34 componentes, con el principal cerrado. El componente principal del GLB suavizado permanece abierto. La revisión visual aún impide promover el resultado a un cuerpo confirmado. Las exportaciones de rigs CharacterGen omiten expresiones y visemas estimados, a la espera de evidencia facial específica. [Informe y resultados](AETHRYX_UNIFICATION_REPORT.md)

### Convergence · puerta anatómica para CharacterGen

Studio coteja confirmaciones anatómicas con la huella del derivado editable antes de preparar rig. La evidencia de Niki sitúa parte del problema en las vistas sintéticas y más pérdida de rostro y dedos en 3D. Se preservaron malla y albedo en la copia OneClick, que permanece en revisión. El siguiente hito requiere vistas candidatas adecuadas o una reconstrucción que supere la revisión de rostro, manos y superficies fusionadas. [Informe y artefactos](AETHRYX_CONVERGENCE_REPORT.md)

Forge produjo el build privado Convergence y pasó el arranque aislado. El EXE anterior sigue disponible. El piloto en Windows limpio y la aprobación para distribuir permanecen separados. [Build e instrucciones](AETHRYX_CONVERGENCE_REPORT.md)

### Genesis Alpha privada

La entrada de OneClick usa botones y conserva la frontal del trabajo para revisión. Separamos imágenes sintetizadas de observaciones y ampliamos la memoria local de KIRIA con edición individual y un perfil básico. La corrección del encuadre evitó recortes de siluetas anchas, pero el ensayo controlado de Niki apenas cambió las vistas y no cerró los criterios de rostro, manos ni rig. [Informe Alpha](AETHRYX_ALPHA_REPORT.md)

### Genesis OneClick · 8 de diciembre

El recorrido Automático se ejercitó en Tk con `nikifinal.png` y produjo un borrador ajustado desde una frontal con paquete Unity verificado localmente. El siguiente hito artístico requiere un candidato neuronal multivista con evidencia de identidad, manos, prendas y deformación. La importación Unity, Humanoid, VRChat y la aceptación de distribución conservan sus criterios de cierre. [Informe OneClick](AETHRYX_ONECLICK_REPORT.md)

En Fase II, Automático inicia CharacterGen y la plantilla queda como elección explícita. La aceptación neuronal exige una nueva ejecución con recursos disponibles, revisión anatómica, rig y una importación funcional del mismo candidato en Unity. [Informe OneClick](AETHRYX_ONECLICK_REPORT.md)

### Genesis Ascension

La admisión CharacterGen registra sus límites y mediciones por etapa. La evidencia gráfica local compara los tres candidatos previos y mantiene abierta la aceptación de identidad. El siguiente cruce de hitos para la malla neuronal sigue siendo inferencia con recursos disponibles, revisión anatómica y verificación del mismo candidato mediante la importación aislada. [Informe Ascension](AETHRYX_ASCENSION_REPORT.md)

### Genesis Awakening II · Adaptive Performance

Los perfiles Gaming, Equilibrado y Máximo rendimiento introducen reserva y presupuesto por proceso, espera controlada y admisión sensible a presión. La preferencia NPU se comprobó con ISNet y caché física reutilizada. Sigue pendiente comparar reconstrucciones neuronales completas y comprobar fidelidad y rig sobre el mismo candidato. [Informe Awakening II](AETHRYX_AWAKENING_II_REPORT.md)

### Genesis True Avatar

La fase 3D se retomará con vistas sintéticas válidas cuando la admisión tenga recursos. La calidad artística, las deformaciones y la importación en Unity se evaluarán sobre la misma reconstrucción. KIRIA Developer avanza con navegación estática y pruebas explícitas mientras tanto. [Informe True Avatar](AETHRYX_TRUE_AVATAR_REPORT.md)
