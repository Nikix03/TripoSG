# Continuidad de AETHRYX Studio

## Genesis Unification II

- Base KIRIA `aa4ab04` e integración de Antigravity `86b4ecd` en la rama independiente. Revisar el diff con KIRIA antes de integrar hacia Genesis Rebirth.
- Developer separa recuperación de contexto, propuesta, escritura, Git, ejecución y restauración. Verificar la procedencia de referencias y GLB antes del rig. [Informe Unification II](AETHRYX_UNIFICATION_II_REPORT.md)

## Genesis True Avatar

- Base `e4de78f69e10a69c23aa2ae9ab06ce6c80babd76`. Reutilizar las cuatro vistas históricas de Alpha con su procedencia sintética y conservar la frontal original.
- KIRIA Developer expone consultas estáticas en Studio y pruebas explícitas desde el menú. Los comandos equivalentes están en `aethryx_kiria_developer.py`. [Informe y admisión física](AETHRYX_TRUE_AVATAR_REPORT.md)

## Genesis Awakening II · Adaptive Performance

- Base publicada `e2943f0238e2a4af24ca6cd2eaec1b3c56ebd010`. Conservar el diálogo de hojas y la configuración de editor preexistentes fuera del índice.
- Probar CharacterGen desde la cola con los mínimos de memoria vigentes. Distinguir tiempo de espera, tiempo de fase y consumo. Los informes del worker y de perfil quedan locales.
- La caché de OpenVINO y las comparaciones físicas publicables están descritas en el informe. La inferencia integral, el rig neuronal y la distribución conservan su aceptación independiente. [Informe Awakening II](AETHRYX_AWAKENING_II_REPORT.md)

## Genesis Ascension · 8 de diciembre de 2026

- Continuación en `fork/kiria/genesis-rebirth` desde `ab38ae582564c8b3d6b7b129f3e117cc82bfd139`. La modificación manual preexistente del diálogo de hojas y la carpeta local de editor se preservan fuera de este checkpoint.
- Revisar `resources.json` junto a `worker.log` y `metrics.json` en cada etapa. Reintentar desde la cola con recursos disponibles. No promocionar una malla por cierre o tamaño sin evidencia anatómica.
- El botón Importar en Unity trabaja sobre una copia en un proyecto nuevo. El comando de prueba valida el prefab, Humanoid y deformación; el resultado de la plantilla conserva su propia procedencia.
- Las capturas y fuentes de referencia permanecen privadas en el área local de evaluación. [Informe Ascension](AETHRYX_ASCENSION_REPORT.md)

## Checkpoint y tarea actual

- Rama de integración `codex/development`. Base `212e55f`. Checkpoints de Studio `1f7f2bd` y de mirada `8a59904`. El encabezado remoto validado se obtiene con `git log -1 fork/codex/development`.
- El checkpoint de rescate `927ecbb` se conserva en `antigravity/continuation`.
- Omega continúa con reconstrucción multivista en Studio, pruebas reales de la interfaz, ajuste ocular y evaluación de piezas generativas. La Pre-Alpha sigue siendo interna.

## Archivos y recorridos

| Área | Archivos principales |
|---|---|
| Interfaz y revisión | `app.py`, `anatomy_dialog.py`, `jobs_dialog.py`, `kiria_dialog.py` |
| Referencias y reconstrucción | `aethryx_reference.py`, `aethryx_anatomy.py`, `aethryx_engines.py` |
| Estilo, colisiones y rig | `aethryx_anime.py`, `aethryx_modular.py`, `aethryx_rig.py` |
| Entrega y recuperación | `aethryx_delivery.py`, `aethryx_jobs.py`, `studio_project.py`, `unity/com.nikix.aethryx` |
| Trabajadores locales | `scripts/inference_triposg.py`, `scripts/inference_triposr.py`, `scripts/blender_export.py` |

## Pruebas y reproducción

~~~powershell
git status --short --branch
git log -1 fork/codex/development
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\iniciar-aethryx-studio.bat --diagnostico
.\iniciar-aethryx-studio.bat
~~~

- GUI real. En Flujo de trabajo abre Automático. Elige una imagen propia frontal o tres vistas nombradas frontal, lateral y posterior. Confirma la propuesta, guarda, abre la cola y previsualiza. Oculta una prenda y deshaz. Acepta el resultado y abre el editable de la carpeta.
- Recuperación. Un intento cancelado o interrumpido aparece en la cola persistente. Reintenta desde allí con las mismas entradas. Si cambiaron los hashes, registra un trabajo nuevo.
- Auditoría nativa. Ejecuta `python -m aethryx_bridge avatar-cadenas-capilares.glb` y verifica los tres objetivos geométricos, rig y visemas. El SDK permanece como verificación independiente.
- Mantén los originales. Ejecuta ensayos y conversiones en copias. Guarda resultados y capturas localmente.

### Inferencia regional local

- Usa un recorte RGBA autorizado con margen visible y guarda el resultado en una carpeta local.
- Consulta `python -m scripts.inference_triposg --help` y `python -m scripts.inference_triposr --help`. El ensayo de TripoSG usó 20 pasos, semilla 42, guidance 7, 16.000 caras, CUDA y `--skip-background-removal`. TripoSR usó resolución 96 y semilla 42, con su código, pesos y configuraciones locales.
- La comparación frontal requiere la misma proyección para malla procedural y candidato. Registra cierre, interiores, contactos y coincidencia de silueta antes de transferir componentes.

## Errores conocidos, bloqueos y prioridades

- Se verificó el contacto párpado-globo en reposo y en poses combinadas de 8° de inclinación, 12° de giro, parpadeo y visema AA. Sigue pendiente la cavidad del cuerpo y un rango más amplio.
- La calibración automática puede pedir marcas manuales con siluetas recortadas o poses discordantes. Tres cuartos y detalles se usan como referencias auxiliares.
- La fusión generativa exige cierre, proporción, cero penetraciones defectuosas y comparación de silueta. Las dos inferencias nuevas de TripoSR y la de TripoSG quedaron rechazadas. Conserva la alternativa procedural.
- Blender 4.x o 5.x sigue sin detectarse. Unity 2022.3.22f1 está instalado y su licencia no se volvió a comprobar. Ollama no respondió en su endpoint local. KIRIA conserva accesos estructurados a propuesta, entrega y cola y ofrece un diagnóstico agregado de referencias.
- Siguiente prioridad. Ampliar la verificación ocular y extender anatomía de manos y pies, integración regional y la validación en un editor autorizado. Conserva entornos, recursos, hashes e historial.
- Bloque de continuidad de Studio y multivista validado con 134 pruebas aprobadas, cero fallidas y cero omitidas.
- Bloque de mirada y parpadeo validado con 135 pruebas aprobadas, cero fallidas y cero omitidas.
- Bloque de KIRIA y cierre de evidencias validado con 136 pruebas aprobadas, cero fallidas y cero omitidas.

## AETHRYX Foundation

- El inventario verificó un Intel Core Ultra 7 265KF, 20 hilos lógicos, 31,63 GiB de RAM, NVIDIA RTX 5070 con 12.227 MiB dedicados y controlador 621.40. PnP enumeró Intel AI Boost con controlador INF local y no reportó una GPU integrada presente. La enumeración no prueba ejecución NPU.
- Se ejecutó un cálculo real PyTorch CUDA y una inferencia ISNet CPU en ONNX Runtime. OpenVINO falta en el entorno actual. No se instalaron paquetes ni controladores. La sonda es opcional y el diagnóstico normal no ejecuta inferencia.
- Los workers TripoSG y TripoSR aceptan un límite optativo del allocator CUDA. Los ensayos de 4, 6, 8 y 12 GiB en la RTX 5070 rechazaron una petición sobredimensionada y ejecutaron un cálculo posterior. Los límites efectivos fueron 4.096, 6.144, 8.192 y 10.011 MiB por la reserva de 1 GiB y el espacio libre observado. Son simulaciones de presupuesto en una GPU física, sin certificar tarjetas inferiores ni las de 16/24 GiB.
- PnP reportó Intel AI Boost iniciado con controlador 32.0.100.4239. TripoSR completó una inferencia real bajo tope de 4.096 MiB en la RTX 5070. Resolución 96, semilla 42, 18.000 caras, pico asignado de 1.867,54 MiB y 2.006 MiB reservados. Carga, predicción y extracción tardaron 32,61 s en total. El recorte y el GLB permanecen locales. El modelo ejecutó en CUDA con extracción en CPU.
- Bloque de inventario y allocator validado con 138 aprobadas, cero fallidas y cero omitidas.
- El menú Archivo guarda un perfil de recursos para el siguiente worker. Eco fija 4 GiB, reserva de 1,5 GiB y 2 hilos. Equilibrado usa 8 GiB, reserva de 1 GiB y 4 hilos. Rendimiento usa 12 GiB, reserva de 1 GiB y 8 hilos. Personalizado admite otros presupuestos y un mínimo de RAM libre. Predeterminado conserva el comportamiento anterior. Los hilos se configuran dentro del worker y el mínimo de RAM libre es un control de admisión, sin límite duro de RAM. Se verificaron guardado y configuración desde Tk y el rechazo recuperable de admisión con un umbral fuera de la capacidad del equipo.
- Bloque de perfiles validado con 139 aprobadas, cero fallidas y cero omitidas. El checkpoint previo de inventario es `4bf0632`.
- El centro local de informes registra errores, incompatibilidad, rendimiento y sugerencias con confirmación. SQLite agrupa fallos por código y etapa. El clasificador local distingue un error de memoria CUDA, una admisión de RAM insuficiente y una dependencia ausente a partir del mensaje del worker. Los demás quedan sin causa asignada. El texto voluntario se conserva localmente y la exportación revisada usa exclusivamente campos permitidos. Se comprobó en Tk que un valor de prueba sensible no llegara al JSON.
- Bloque de informes locales validado con 141 aprobadas, cero fallidas y cero omitidas. Los checkpoints previos de Foundation son `4bf0632` y `eff894c`.

## Operation Nexus

- La ruta ISNet puede usar un Python OpenVINO aislado. `AETHRYX_NPU_MODE` acepta `off`, `auto` y `prefer-npu`. `AETHRYX_OPENVINO_PYTHON` identifica el intérprete externo. El worker selecciona NPU explícitamente y la ruta valida `EXECUTION_DEVICES`, forma y valores finitos. Si falta el runtime, expira o falla, se usa ONNX Runtime CPU. Un ensayo real sin runtime procesó una imagen sintética con ISNet CPU. La inyección de timeout fue una prueba simulada.
- OpenVINO 2026.1.0 dispone de wheel CPython 3.10 para Windows x64. El equipo usa Python 3.10.11 x64, build Windows 26300 y controlador Intel AI Boost 32.0.100.4239. La documentación requiere Windows 11 x64 desde 22H2 para NPU y controlador compatible. La edición/build del equipo y la combinación de runtime y controlador requieren verificación por ejecución. No se instaló el runtime. [Requisitos OpenVINO](https://docs.openvino.ai/2026/about-openvino/release-notes-openvino/system-requirements.html) · [Wheel oficial](https://pypi.org/project/openvino/2026.1.0/)
- TripoSR generó bajo límites efectivos de 6.144 y 8.192 MiB en la RTX 5070, resolución 96 y semilla 42. Ambos resultados tienen 18.000 caras y un pico de 1.867,54 MiB asignados y 2.006 MiB reservados. Son presupuestos simulados en la misma GPU. En Tk se abrió un proyecto, se ocultó y restauró una pieza y se exportó el GLB byte a byte con CUDA oculto y sin importar `torch.cuda`.
- Enrutamiento y pruebas de Nexus validados con 143 aprobadas, cero fallidas y cero omitidas.
- Se reprodujo un worker CUDA cuyo Python hijo sobrevivió al cierre del lanzador del entorno virtual. Studio, See-through y la ruta NPU ahora terminan los descendientes del worker propio. Una nueva prueba real cerró ambos procesos con 128 MiB asignados y reservados en el hijo. La VRAM global registró 1.548 MiB antes, 1.859 MiB durante y 1.550 MiB después. La RAM residente del hijo fue 622,50 MiB. Son instantáneas globales y un ensayo controlado, sin afirmar aislamiento del consumo de otros procesos.
- Cancelación validada con 145 pruebas aprobadas, cero fallidas y cero omitidas. Checkpoint NPU/fallback `62172c8`.

- Sentinel registra de forma opcional el código de un cierre anormal con un supervisor externo a Studio. El registro se limita al último cierre y guarda versión, etapa y commit si el empaquetado lo proporciona. La prueba ejecutó un hijo que salió con código 7 y comprobó el comportamiento con consentimiento desactivado y activado. La interfaz también clasifica excepciones y fallos de workers mediante indicios deterministas. El registro no incluye trazas, rutas ni referencias. La recuperación reutiliza el menú Archivo y la cola existente.
- El JSON sigue excluyendo la descripción por defecto. Si se elige incluirla, se filtran líneas con rutas, URL, correo y patrones comunes de secretos antes de la revisión. El filtro es por patrones y la revisión humana sigue siendo necesaria. Se conservaron sugerencias distintas y se probaron retención y borrado. Los informes se quedan en el equipo.
- KIRIA ofrece `get_last_worker_diagnostic` con etapa, indicio y acción reversible. El resultado separa un mensaje observado de una causa confirmada. Qwen2.5-0.5B-Instruct es un candidato local pequeño publicado con Apache-2.0. No se descargó ni se atribuyó capacidad CPU/NPU sin ensayo. [Ficha oficial del modelo](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct)

- Sentinel y diagnóstico local validados con 149 pruebas aprobadas, cero fallidas y cero omitidas. Checkpoints previos publicados: NPU/fallback `62172c8` y cancelación `69f6df5`.
- La exploración de ajuste de la camiseta F redujo de 12 a 4 los contactos al elevar los brazos, pero introdujo un vértice interior. Se conservó la versión de 12 contactos y cero interiores.

## Nexus X2 — Intel AI Boost

- OpenVINO 2026.1.0 se instaló desde PyPI en `external/openvino-runtime` con NumPy 2.2.6 y openvino-telemetry 2026.5.0. `pip check` no detectó dependencias rotas. El pip 23.0.1 del entorno aislado devolvió `CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate`. El pip 26.3 existente pudo instalar en ese entorno con `--python` y la confianza TLS de Windows. El worker desactiva telemetría.
- `python -m aethryx_preflight --probe-inference` detecta el entorno aislado. OpenVINO enumeró CPU, GPU y NPU. La sonda ReLU produjo el resultado esperado y `EXECUTION_DEVICES=NPU`. El runtime devuelve ese valor como cadena en este equipo.
- Archivo → NPU para segmentación guarda la preferencia. Automática y Preferir NPU prueban el runtime disponible y vuelven a CPU si falla. Desactivada es la opción inicial. El proceso aislado compila por invocación.
- Prueba física ISNet con referencia local 335 × 910 y tensor 1 × 3 × 1024 × 1024. CPU ONNX tardó 1,372 s en inferencia. NPU compiló en 9,845 s, la primera inferencia tardó 0,178 s y el recorrido aislado total 10,707 s. IoU 0,999963 a umbral 0,5; MAE 0,00003938. La comparación de máscaras se guardó localmente. Una entrada sintética sin detección útil permitió medir 0,159 s en la segunda ejecución de un modelo ya compilado.
- Las instantáneas de VRAM NVIDIA global fueron 1.698 y 1.707 MiB antes y después. RAM disponible global 14.426 y 14.515 MiB. No son picos ni atribución al worker. Actividad NPU y memoria atribuible pendientes.
- 150 pruebas aprobadas, cero fallidas y cero omitidas. En Tk se verificaron las tres opciones y la persistencia al reabrir Studio.

### Forge interno — primer bloque

El inventario reproducible se genera con `python -m scripts.forge_inventory --version 0.1.0-prealpha.1 --output <ruta-nueva.json>`. En el entorno de desarrollo identificó 140 paquetes, dos sin campos de licencia utilizables. Los metadatos requieren revisión de redistribución y el inventario de desarrollo sirve para analizar dependencias. Ejecuta el mismo script con el runtime de compilación autorizado para inventariar ese entorno.

`packaging/forge/internal.iss` define una instalación x64 por usuario para un payload onedir revisado. Invocación prevista: `ISCC.exe /DProductVersion=0.1.0-prealpha.1 /DPayload=<ruta-absoluta-onedir> packaging/forge/internal.iss`. Reinstalar la misma versión en la misma ubicación es el procedimiento de reparación previsto. Los proyectos, modelos y datos de usuario quedan fuera de la raíz de instalación. Estas rutas son un diseño de empaquetado y su integración con el lanzador distribuido está pendiente. Aún no se compiló, reinstaló ni desinstaló un ejecutable en una máquina limpia.

Herramientas candidatas, pendientes de autorización: PyInstaller 6.22.3 en un entorno de compilación aislado e Inno Setup 6.7.4. JRSoftware indica requisito de licencia para uso comercial. [PyInstaller](https://pypi.org/project/pyinstaller/6.22.3/) · [Inno Setup](https://jrsoftware.org/inno-setup/downloads)

- Checkpoint publicado de Intel AI Boost: `6c493a9`. Un segundo ensayo en la referencia de comparación registró compilación de 9,330 s, primera inferencia de 0,180 s e inferencia posterior de 0,170 s. RSS muestreado cada 50 ms para el árbol del worker, máximo 906,36 MiB. Sin contador NPU fiable disponible en este ensayo.
- Forge incluye `packaging/forge/build.ps1` para validar un payload onedir revisado, invocar ISCC y calcular SHA-256 del artefacto resultante. Se comprobó la validación con un layout válido y con un ejecutable ausente. La política local bloqueó la invocación directa de scripts PowerShell y se evaluó la validación en el intérprete sin cambiarla.
- Continúan pendientes Resource Manager Pro con carga concurrente, la matriz física ampliada de Adaptive Engine, Sentinel Intelligence, la evaluación de otros modelos locales, Genesis Quality y Phoenix/Hub. El instalador espera autorización de herramientas y un payload compilado y revisado.
- Suite de Forge y Studio: 152 aprobadas, cero fallidas y cero omitidas.

### Forge Ascension — rendimiento NPU

La caché opcional de OpenVINO se guarda en `AETHRYXStudio/Cache/OpenVINO` bajo los datos locales del usuario. La clave incorpora el contenido ONNX, la forma, el runtime, el controlador y la arquitectura. En Intel AI Boost, con tensor fijo de ceros, el primer proceso tardó 13,045 s y el segundo 1,992 s. OpenVINO reportó `LOADED_FROM_CACHE` falso y verdadero, con compilación de 11,605 y 0,070 s y diferencia máxima de salida cero. La segunda inferencia en el mismo proceso tardó 0,173 s. No se mantuvo un proceso residente entre trabajos. Automática prioriza CPU en solicitudes aisladas por la latencia total registrada; Preferir NPU permite usar la caché y conserva retorno a CPU.

### Forge Ascension — distribución interna

- Compilación reproducible con `external/forge-runtime/Scripts/python.exe packaging/forge/compile_editor.py`. PyInstaller 6.22.3 se instaló únicamente en el entorno de compilación. Las dependencias de aplicación se analizan desde el entorno existente, sin copiarlo completo. La salida queda en `external/forge-build/editor/dist/AETHRYXStudio`.
- La prueba onedir abrió y cerró Tk desde un directorio ajeno con CUDA oculto, PATH limitado a Windows y datos locales aislados. El editor empaquetado no pasa su EXE como intérprete de TripoSG, TripoSR ni See-through. La integración de trabajadores externos en esta variante sigue pendiente; el flujo de desarrollo se conserva.
- La instalación interna usa Inno Setup 6.7.4 portable. Su descarga oficial pasó Authenticode con Pyrsys B.V. El archivo de licencia de esa versión permite el ensayo; el fabricante solicita licencia a usuarios comerciales y contempla la etapa previa a producción. [Licencia 6.7.4](https://raw.githubusercontent.com/jrsoftware/issrc/is-6_7_4/license.txt) · [Condiciones del fabricante](https://jrsoftware.org/inno-setup/purchase)
- Los dos paquetes que figuraban sin licencia en el inventario anterior declaran BSD-2-Clause y avisos LLVM para llvmlite 0.50.0, excluido del editor, y MIT para xatlas 0.0.9, presente. Se verificaron también sus avisos en los wheels instalados. La revisión completa de redistribución del payload sigue pendiente, incluidos binarios multimedia y dependencias nativas. [llvmlite](https://github.com/numba/llvmlite/blob/v0.50.0/LICENSE) · [xatlas](https://pypi.org/project/xatlas/0.0.9/)
- Para inventariar la compilación real, usa `python -m scripts.forge_inventory --version 0.1.0-prealpha.1 --commit <sha-completo> --payload <carpeta-onedir> --output <ruta-nueva.json>`. El comando genera SHA-256 por archivo y rechaza pesos, proyectos y rutas privadas conocidas.

## AETHRYX — Operation Rescue (29 de noviembre de 2026)

### Estado recuperado de Git

- El worktree de esta auditoría está en `antigravity/overdrive`, HEAD local `c75665a516732eb7fb33a1d9a2826e5d41bb095a`. Conserva un commit local sobre el checkpoint: `c75665a` (prueba del bundle CA público del inventario Forge).
- `codex/development` y `fork/codex/development` permanecen en `019dcb56ae1fe59fae21d84e8054d2cf522d315b`, también confirmado como HEAD remoto. No hay commits remotos posteriores.
- No hay stashes. Antes de esta auditoría, el avance local tenía 13 archivos de código modificados y dos nuevos: `aethryx_blender.py`, `aethryx_delivery.py`, `aethryx_engines.py`, `aethryx_inference_backend.py`, `aethryx_preflight.py`, `aethryx_profiles.py`, `aethryx_reference.py`, `aethryx_sentinel.py`, `app.py`, `packaging/forge/compile_editor.py`, `packaging/forge/internal.iss`, `scripts/inference_triposg.py`, `studio_project.py`, `aethryx_runtime.py` y `tests/test_aethryx_runtime.py`. Esta auditoría también actualizó `AETHRYX_AGENT_HANDOFF.md` y `AETHRYX_STATUS.md`; ahora el worktree tiene 15 archivos modificados y dos nuevos.
- Estos cambios permanecen en la rama separada `antigravity/overdrive`, sin publicar. Git no registra autoría de los cambios sin commit; su atribución a Gemini/Antigravity no se puede confirmar solo con el worktree.
- Otros worktrees: el worktree de integración está limpio en `copilot/development` (`8cc80fd`, nueve commits detrás de su upstream); `copilot-prewarm-musical-guide` está limpio y detached en `fc5c409`.

### Avance inspeccionado

- Se añadió `aethryx_runtime.py` para resolver recursos, modelos, rutas de datos de usuario, intérpretes externos, diagnósticos y backends opcionales. `app.py` incorpora configuración de recursos/runtime, instalación con confirmación y diagnósticos para el editor empaquetado.
- Los cambios conectan el empaquetado con workers externos, scripts, modelos, paquete Unity y almacenamiento de Sentinel, proyectos y caché OpenVINO. Forge ahora incluye esos recursos en la compilación del editor y amplía el instalador interno.
- No hay cambios nuevos en el motor adaptativo, Phoenix/Hub ni en la interfaz KIRIA. Sentinel solo cambia la ruta de sus datos. La integración completa de workers en el editor empaquetado y la matriz física ampliada del Adaptive Engine siguen pendientes.

### Forge y artefactos locales

- Sí se compiló un instalador: `external/forge-build/installer/AETHRYX-Studio-Internal-0.1.0-prealpha.1-x64.exe` (195.899.621 bytes; SHA-256 `4563283E9D292BE39DF2D5154AAF7A78615EEF8490972A772C1563B7D83C95B0`).
- También existe el editor onedir en `external/forge-build/editor/dist/AETHRYXStudio`. El manifiesto declara la versión `0.1.0-prealpha.1`, `redistribution_review=pending` y commit de payload `019dcb56ae1fe59fae21d84e8054d2cf522d315b`.
- PyInstaller e Inno Setup registran compilación exitosa. Los logs locales registran instalación, reparación y desinstalación exitosas; la desinstalación tuvo un reintento de limpieza de directorio. La compilación no valida los cambios de trabajo actuales: sus artefactos son anteriores a las modificaciones locales de `compile_editor.py` e `internal.iss`. `external/forge-runtime` y `external/forge-build` son recursos locales ignorados y se conservaron.

### Verificación y pendientes

- `.\.venv\Scripts\python.exe -m unittest discover -s tests`: 162 pruebas aprobadas, cero fallidas.
- `git diff --check`: sin errores; Git solo avisa que normalizaría LF a CRLF en dos archivos.
- Riesgo encontrado para corregir y cubrir antes de publicar: `scripts/inference_triposg.py` pasa el resultado de `find_model(...)` directamente a `Path(...)`. Si no existe un modelo local y no se define la variable de entorno, `find_model` devuelve `None` y el worker falla antes de descargar los pesos.
- Revisar ese caso con una prueba enfocada; reconstruir el editor e instalador desde este estado; comprobar el smoke test y los workers externos en instalación limpia; completar la revisión de redistribución del payload. No publicar los cambios pendientes hasta resolver y validar estos puntos.
- Phoenix/Hub, Sentinel Intelligence y la matriz física ampliada de Adaptive Engine continúan en la lista de trabajo pendiente. NPU/OpenVINO conserva la evidencia física ya registrada arriba; los cambios rescatados no aportan una nueva medición de inferencia.

## Operation Forge Rescue Final — recuperación y corrección de pesos

- Se corrigió el caso `Path(None)` con resolución de rutas TripoSG/RMBG, validación de directorios y marcadores, rechazo seguro cuando falta autorización y errores recuperables para fallos de red. Studio pide consentimiento explícito; CLI solo permite descargar con `--allow-model-download`. Las pruebas usan un downloader simulado; no descargan pesos.
- Regresión: seis pruebas nuevas cubren pesos existentes, rutas configuradas e inválidas, ausencia/rechazo, consentimiento, fallo offline y propagación del permiso al worker. Suite total: 168 aprobadas, cero fallidas. El CLI también se probó con Hub en modo offline y una carpeta de pesos vacía; devolvió error de modelo ausente sin crear archivos.
- La auditoría de archivos cambiados no encontró credenciales, imágenes, pesos, rutas personales ni binarios de compilación. Los pesos TripoSG existentes y el instalador anterior permanecen locales e ignorados.
- Se incrementó la revisión interna a `0.1.0-prealpha.2`. El entorno local no tiene `ISCC.exe`; no se instaló Inno Setup ni otra dependencia. El instalador anterior `0.1.0-prealpha.1` no se sobrescribe. La reconstrucción del editor y el inventario del payload quedan pendientes de generar desde el commit de código.
- La validación en máquina limpia y las pruebas actuales de instalación, apertura/exportación en el empaquetado, reparación y desinstalación permanecen pendientes. No se publica ningún ejecutable. La publicación del branch de rescate depende de completar el checkpoint de código y documentos; el compilador de instaladores continúa bloqueado por la restricción de no instalar dependencias.


## Operation Phoenix Guardian — continuidad

La rama autorizada para Guardian es `antigravity/overdrive`. El punto de partida local y remoto es `d147ece6b8c83f4c8ad0f9608987d53711b9ec30` con 173 pruebas aprobadas. El candidato Pre-Alpha.2 final y los registros del ciclo están bajo `external/forge-build`. Véase el estado de Guardian en `AETHRYX_STATUS.md` y la estrategia de distribución en `AETHRYX_FOUNDATION.md`.

La auditoría por identificador está en `AETHRYX_GUARDIAN_SECURITY.md`. El lock OpenVINO está en `packaging/forge/locks/openvino-npu-2026.1.0-r1`. Para retomar el candidato CUDA espera la autorización de wheels y prepara un entorno independiente. TripoSR necesita el YAML del modelo y el JSON de DINO oficiales. El editor onedir Guardian de ensayo se conserva en `external/forge-build/guardian-editor-6c399911`. Sus registros físicos corresponden a los runtimes existentes.

## Guardian X2

La orden X2 autorizó los wheels y las dos configuraciones. Se verificó que el fork partía de `9b574ae`. El candidato está en `external/guardian-runtime/cuda-2.15-cu132` y los pines del YAML y JSON están en `external/guardian-runtime/triposr-configs.json`. Usa los checkpoints existentes y las rutas offline. Los ejecutables onedir y los logs siguen bajo `external`. El estado de aceptación de Pre-Alpha.3, el checkpoint y las mediciones están en `AETHRYX_STATUS.md`.
## 29 de noviembre de 2026 · Guardian X3 Resurrection

Se continúa en `antigravity/overdrive` por la orden X3 del propietario. El worktree arrancó limpio en `f92637a`. GitHub confirmó que la rama del fork seguía en `7673464` al inicio. La validación manual de desarrollo recuperada fue 187/187 en 75,131 s. Los registros físicos recuperados están bajo `external/guardian-runtime` y se resumen en el registro Guardian. Git por HTTPS falló al verificar la cadena de certificados. Antes de avanzar con Forge, verificar Hub/Phoenix y las dependencias congeladas.

El push normal falló con la misma cadena TLS incompleta. El conector de GitHub confirmó que el fork seguía en la base y no pudo resolver el SHA local. La repetición de desarrollo pasó 187/187 en 186,803 s. Los binarios congelados existentes de Hub y Studio pasaron sus pruebas de arranque fuera del árbol de desarrollo con PATH de Windows. Las siete pruebas dirigidas de Phoenix pasaron.

El respaldo incremental `external/guardian-runtime/guardian-x3-recovery.bundle` contiene `f92637a` y `afe02f1`, con base `7673464`. Pasó `git bundle verify`. El archivo permanece fuera del repositorio. El editor congelado auditado incorpora Pillow 10.1.0 sobre CPython 3.10. El registro Guardian documenta las comparaciones de GLB y máscaras.

Las repeticiones físicas X3 de TripoSG, TripoSR y See-through conservaron el SHA-256 de sus salidas X2. Los tiempos observados fueron mayores. OpenVINO repitió ISNet en NPU con su runtime independiente. El siguiente bloque requiere publicar los commits locales y validar Phoenix con dos versiones internas completas y una clave de ensayo.

## 30 de noviembre de 2026 · Auditoría del checkpoint Guardian X3

La auditoría empezó en `3a07575bc298dc084f791a5b760972ed3d80b7ec`. Los tres worktrees registrados estaban limpios. El principal seguía en `copilot/development` (`8cc80fd`, nueve commits detrás de su referencia local del fork), el de precalentamiento en HEAD separado (`fc5c409`) y el de Guardian en `antigravity/overdrive`. No se encontraron stashes. `fork` apunta a `Nikix03/TripoSG` para lectura y escritura. `origin` apunta al repositorio de VAST-AI-Research. GitHub confirmó directamente `7673464e1177277e0c541cbe5e77fdb131a240a3` como cabeza remota de Guardian. Git HTTPS volvió a fallar por la cadena TLS incompleta. La rama local estaba tres commits por delante y cero detrás.

| Commit | Archivos modificados |
| --- | --- |
| `f92637a` recuperado de X2 | `AETHRYX_AGENT_HANDOFF.md`, `AETHRYX_FOUNDATION.md`, `AETHRYX_GUARDIAN_SECURITY.md`, `scripts/inference_triposg.py`, `triposg/models/autoencoders/autoencoder_kl_triposg.py`, `triposg/models/transformers/triposg_transformer.py` |
| `afe02f1` documentación X3 | `AETHRYX_ADAPTIVE_ENGINE.md`, `AETHRYX_AGENT_HANDOFF.md`, `AETHRYX_EXTENDED_PROGRESS.md`, `AETHRYX_FOUNDATION.md`, `AETHRYX_GUARDIAN_SECURITY.md`, `AETHRYX_STATUS.md` |
| `3a07575` validación X3 | `AETHRYX_ADAPTIVE_ENGINE.md`, `AETHRYX_AGENT_HANDOFF.md`, `AETHRYX_GUARDIAN_SECURITY.md`, `AETHRYX_STATUS.md` |

Se verificó el bundle incremental `external/guardian-runtime/guardian-x3-engines.bundle`, con base `7673464` y cabeza `3a07575`. Los GLB, arreglos NumPy, imágenes de comparación, registros y scripts locales auxiliares permanecen en rutas ignoradas. Para el detalle de inferencia y memoria, consultar el registro Guardian. Se reabrieron las cuatro mallas X3 con coordenadas finitas y volumen cerrado, las 19 máscaras booleanas de 256 × 256 y la salida ISNet float32 finita de 1 × 1 × 1024 × 1024. Los tres motores CUDA repitieron los SHA-256 X2. La atribución física de ISNet a NPU procede de la ejecución X3 registrada. Esta auditoría validó sus artefactos sin relanzar inferencias.

| Objetivo | Estado de aceptación |
| --- | --- |
| P0 · Respaldo | Parcial. SHA recuperado y bundle verificables, publicación pendiente por TLS. |
| P1 · Motores candidatos | Completado para la prueba física de los tres workers CUDA y el OpenVINO independiente. La adopción en un instalador integrado sigue pendiente. |
| P2 · Hub y Phoenix | Parcial. Se encontró el log de compilación y se repitió el arranque del Hub congelado fuera del árbol, código 0 y Authenticode `NotSigned`. Phoenix tiene pruebas automatizadas, falta el ciclo real con dos versiones firmadas. |
| P3 · Pre-Alpha.3 | Pendiente. Se encontraron instaladores .1 y .2 en Forge, sin ejecutable .3 ni registro de compilación .3 en el área inspeccionada. Algunos subdirectorios auxiliares devolvieron acceso denegado. |
| P4 · Calidad artística | Parcial. La evidencia local de las puntas afinadas conserva 21 componentes cerrados y reduce el área proyectada en torno a 3,0 % frontal y 1,7 % lateral. Es un cambio de silueta, con aprobación artística pendiente. La camisa F conserva la evidencia anterior de 12 contactos y cero interiores al elevar brazos. |
| P5 · Adaptive, KIRIA y Connect | Pendiente como bloque X3. Conservan las capacidades previas descritas abajo. |

Adaptive conserva muestreo de CPU, RAM del proceso y GPU global, cancelación y los techos de asignador probados a 4, 6 y 8 GiB en TripoSR. Quedan pendientes la atribución de VRAM al worker en WDDM, FPS efectivos, pausa/reanudación, concurrencia controlada y el resto de la matriz de presupuestos. KIRIA conserva las herramientas deterministas de proyecto, referencias, cola y diagnóstico local. La conversación contextual con un modelo local y sus pruebas en CPU/GPU/NPU siguen pendientes. Connect conserva SQLite local, agrupación inicial, consentimiento de Sentinel, borrado, retención y exportación sanitizada. Estados de resolución, API autenticada y panel privado siguen pendientes. Hub tiene instalaciones, proyectos, hardware, detección de motores y modelos y el flujo de actualización. Soporte y Configuración aparecen deshabilitados.

La estimación es de un objetivo completado, tres parciales y dos pendientes entre P0 y P5. Los siguientes puntos de aceptación son restablecer TLS y confirmar la publicación, validar Phoenix con dos versiones internas firmadas, migrar el editor congelado desde CPython 3.10/Pillow 10.1.0 y después validar Forge en Windows limpio. Para rendimiento, medir cargas en frío y en caliente con RSS pico y VRAM global y del worker diferenciadas. Para arte, revisar las tres cámaras y poses con las referencias privadas y conservar el candidato anterior si empeoran penetración o silueta.

La suite de desarrollo repitió 187/187 en 230,974 s, con cero fallidas y cero omitidas. Resultado idéntico al manual recuperado (75,131 s) y al de Resurrection (186,803 s). Las duraciones corresponden a ejecuciones distintas y no aíslan efectos del entorno. Las pruebas con dos versiones Phoenix, Windows limpio y la matriz física superior a 8 GiB no se ejecutaron en esta auditoría.
## 30 de noviembre de 2026 · Genesis Renaissance

GitHub confirmó que el propietario publicó los cuatro commits recuperados hasta `106760b`. El Git ejecutado desde Codex aún devuelve `unable to get local issuer certificate (20)` con OpenSSL y verificación activa. El primer bloque Renaissance añade importación de vistas nombradas, previsualización y persistencia. La calibración corporal continúa en frontal, lateral y posterior. Consultar `AETHRYX_GENESIS_QUALITY.md` para la evidencia artística y los criterios pendientes.

El checkpoint de referencias `9c06ecb` pasó 190 pruebas y el push falló por TLS. KIRIA añadió una consulta local explícita con un conjunto cerrado de diagnósticos y el piloto de lenguaje quedó propuesto para CPU con pesos sujetos a autorización. La suite de este bloque pasó 193 pruebas. Forge conserva una propuesta de migración separada en el registro Guardian.

El checkpoint KIRIA `3cc6ac3` también quedó local por TLS. Después se corrigió el mapeado UV del afinado capilar y se verificó en seis cuerpos. See-through repitió las salidas X3 con el mismo pico del asignador. Las duraciones y limitaciones del ensayo están en Adaptive Engine. Para continuar, queda pendiente validar el cabello en poses y tomar nuevas mediciones instrumentadas de TripoSG. Phoenix con dos versiones completas, el nuevo entorno del editor, Pre-Alpha.3, Connect, el worker persistente NPU y la validación de Unity/VRChat siguen abiertos.

El checkpoint artístico `d64ffe4` pasó 193 pruebas. Connect añadió después clasificación, prioridad e historial SQLite desde la revisión local. Se comprobó la integración con informes sintéticos, incluidos el rechazo de estados inválidos y la consulta de historial. Quedan pendientes la API loopback autenticada, los metadatos de motor y el panel administrativo dedicado.

## 12 de diciembre de 2026 · Genesis Ascension X

La rama independiente publicó el checkpoint funcional e90a9a8. El candidato de rostro Hunyuan de Niki se verificó en Unity como prefab estático de 987.482 triángulos. Los ajustes híbridos global y localizado quedaron bloqueados por sus controles independientes y distorsión superficial. Para continuar, hacen falta correspondencias anatómicas genuinamente independientes y una superficie que conserve ojos, boca y contactos. La captura de origen, los informes y los productos de Unity quedan en los artefactos locales. Consultar [el informe de Ascension X](AETHRYX_ASCENSION_X_REPORT.md) para la recuperación de ramas, las mediciones y las pruebas.

## 12 de diciembre de 2026 · Genesis Singularity X

La rama independiente parte del SHA remoto de Ascension X. Se dispone de una variante estática de Niki de 70.000 triángulos importada en Unity y una de 100.000 para revisión. ICP y MediaPipe se evaluaron contra los controles independientes existentes y no superaron el 2,5 %. La prioridad para retomar anatomía es obtener observaciones laterales independientes y revisar las correspondencias en el plano frontal, especialmente labio y mentón. Los dos GLB nuevos de TripoSR y las comparaciones permanecen en evidencia privada. Los filtros de geometría, el flujo de Studio y las mediciones se describen en el [informe Singularity X](AETHRYX_SINGULARITY_X_REPORT.md).
