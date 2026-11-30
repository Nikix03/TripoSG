# AETHRYX Foundation

Omega sigue siendo la base artística y de avatares. Pre-Alpha 0.1 mantiene sus resultados históricos y su aceptación abierta. El alcance de distribución tiene criterios propios y carece de un porcentaje comprobado.

| Bloque | Estado comprobable | Criterio de aceptación |
|---|---|---|
| Inventario Adaptive Engine | Parcial. CPU, RAM, almacenamiento, adaptadores Windows e inventario NVIDIA comprobados | Distinguir memoria dedicada y compartida, validar AMD e Intel en equipos reales y registrar sensores cuando existan |
| NPU y backends | ISNet ejecutado en Intel AI Boost con OpenVINO 2026.1.0. CUDA y ONNX CPU comprobados | Ejecutar un modelo real en NPU con atribución del dispositivo. Verificar fallback y comparar calidad, latencia y recursos |
| Recursos | Perfiles persistentes, límite de allocator y cancelación de workers verificada | Perfiles ecológico, equilibrado, rendimiento y personalizado. Límites por backend, telemetría por proceso, pausa, cancelación y recuperación |
| Compatibilidad | Simulación de presupuestos 4/6/8/12 GiB en RTX 5070 | Matriz física de motores y precisiones, incluida CPU sin GPU dedicada y 16/24 GiB. Mantener edición y exportación sin generación |
| Diagnóstico y feedback | SQLite local y Sentinel optativo con registro del último cierre anormal | SQLite privado, huellas de errores, consentimiento, sanitización, retención y borrado, exportación revisada |
| Instalación Windows x64 | Pendiente | Comparar empaquetado y licencias, probar instalador sin desarrollo previo y preservar proyectos al reparar o desinstalar |
| Actualizaciones | Pendiente | GitHub Releases autenticados, hash, compatibilidad, transacción, rollback y CI. Sin publicar versiones públicas sin autorización |
| Hub | Pendiente | Aplicación independiente con proyectos, versiones, instalaciones, hardware, modelos, actualizaciones, soporte, configuración y notas |
| API y Developer Center | Pendiente | API con consentimiento, autenticación, TLS, límites, panel privado de problemas agrupados y benchmarks voluntarios |
| KIRIA Self-Diagnostics | Herramientas estructuradas de Omega | Separar evidencia determinista de inferencias, preservar recuperación y proponer parches solo para revisión humana |

## Reproducción del primer bloque

~~~powershell
.\.venv\Scripts\python.exe -m aethryx_preflight --probe-inference
.\.venv\Scripts\python.exe -m scripts.benchmark_cuda_budget 4
~~~

Repite con 6, 8 y 12. La sonda verifica un cálculo CUDA, ISNet con ONNX Runtime sobre CPU y, si OpenVINO está instalado, un ReLU con ejecución atribuida a la NPU. Este último es una prueba de dispositivo. La compatibilidad de ISNet, TripoSG y TripoSR en NPU requiere ensayos propios.

Para un proceso de generación, configura `AETHRYX_CUDA_BUDGET_GIB` y opcionalmente `AETHRYX_CUDA_RESERVE_GIB` antes del lanzamiento. El límite afecta al allocator de PyTorch del worker. La reserva se calcula al inicio y los demás procesos pueden cambiar de consumo durante la inferencia.

Consulta la [configuración oficial de OpenVINO en Intel NPU](https://docs.openvino.ai/2026/get-started/install-openvino/configurations/configurations-intel-npu.html). Las instalaciones de runtime y controladores requieren autorización.

En Studio, abre **Archivo → Perfil de recursos**. Se aplican el presupuesto, la reserva e hilos del próximo worker y se comprueba la RAM libre al admitir el trabajo. Quedan pendientes los controles de FPS, NPU, concurrencia ajustable y pausas de cola.

En **Ayuda** se pueden registrar y revisar informes locales. La descripción voluntaria queda en SQLite y la exportación contiene solo campos predefinidos. Los informes se pueden borrar por identificador y se purgan al consultar después de 30 días sin actividad. No se envía información. Quedan pendientes las transiciones de estado, la API y el panel.

## Operation Nexus

- La ruta ISNet puede usar un Python OpenVINO aislado. `AETHRYX_NPU_MODE` acepta `off`, `auto` y `prefer-npu`. `AETHRYX_OPENVINO_PYTHON` identifica el intérprete externo. El worker selecciona NPU explícitamente y la ruta valida `EXECUTION_DEVICES`, forma y valores finitos. Si falta el runtime, expira o falla, se usa ONNX Runtime CPU. Un ensayo real sin runtime procesó una imagen sintética con ISNet CPU. La inyección de timeout fue una prueba simulada.
- OpenVINO 2026.1.0 dispone de wheel CPython 3.10 para Windows x64. El equipo usa Python 3.10.11 x64, build Windows 26300 y controlador Intel AI Boost 32.0.100.4239. La documentación requiere Windows 11 x64 desde 22H2 para NPU y controlador compatible. La edición/build del equipo y la combinación de runtime y controlador requieren verificación por ejecución. No se instaló el runtime. [Requisitos OpenVINO](https://docs.openvino.ai/2026/about-openvino/release-notes-openvino/system-requirements.html) · [Wheel oficial](https://pypi.org/project/openvino/2026.1.0/)

Tras autorizar la instalación aislada:

~~~powershell
.\.venv\Scripts\python.exe -m venv external\openvino-runtime
.\external\openvino-runtime\Scripts\python.exe -m pip install --index-url https://pypi.org/simple --only-binary=:all: openvino==2026.1.0
$env:AETHRYX_OPENVINO_PYTHON = (Resolve-Path .\external\openvino-runtime\Scripts\python.exe).Path
$env:AETHRYX_NPU_MODE = 'auto'
.\.venv\Scripts\python.exe -m aethryx_preflight --probe-inference
~~~

GiB y MiB son unidades binarias. 1 GiB equivale a 1.024 MiB. La prueba del allocator y el hardware físico se registran por separado.


### Preparación de Forge

El inventario separa Python/Tk y sus dependencias nativas de la aplicación. Mantén CUDA/PyTorch, OpenVINO, ONNX y modelos como capas con requisitos y licencias propios. El código y los activos autorizados pueden empaquetarse. Proyectos, caché, preferencias y registros deben quedar fuera del directorio sustituible de instalación. Excluye entornos de desarrollo y pesos al preparar el inventario de redistribución.

El ensayo futuro debe partir de un runtime empaquetado y un manifiesto con versión, hash y licencias. Prueba instalación de usuario, reparación y desinstalación con un proyecto existente en una máquina limpia. PyInstaller e Inno Setup no estaban disponibles localmente. Este checkout conserva el lanzador de desarrollo.

## Nexus X2 — Intel AI Boost

- OpenVINO 2026.1.0 se instaló desde PyPI en `external/openvino-runtime` con NumPy 2.2.6 y openvino-telemetry 2026.5.0. `pip check` no detectó dependencias rotas. El pip 23.0.1 del entorno aislado devolvió `CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate`. El pip 26.3 existente pudo instalar en ese entorno con `--python` y la confianza TLS de Windows. El worker desactiva telemetría.
- `python -m aethryx_preflight --probe-inference` detecta el entorno aislado. OpenVINO enumeró CPU, GPU y NPU. La sonda ReLU produjo el resultado esperado y `EXECUTION_DEVICES=NPU`. El runtime devuelve ese valor como cadena en este equipo.
- Archivo → NPU para segmentación guarda la preferencia. Automática y Preferir NPU prueban el runtime disponible y vuelven a CPU si falla. Desactivada es la opción inicial. El proceso aislado compila por invocación.
- Prueba física ISNet con referencia local 335 × 910 y tensor 1 × 3 × 1024 × 1024. CPU ONNX tardó 1,372 s en inferencia. NPU compiló en 9,845 s, la primera inferencia tardó 0,178 s y el recorrido aislado total 10,707 s. IoU 0,999963 a umbral 0,5; MAE 0,00003938. La comparación de máscaras se guardó localmente. Una entrada sintética sin detección útil permitió medir 0,159 s en la segunda ejecución de un modelo ya compilado.
- Las instantáneas de VRAM NVIDIA global fueron 1.698 y 1.707 MiB antes y después. RAM disponible global 14.426 y 14.515 MiB. No son picos ni atribución al worker. Actividad NPU y memoria atribuible pendientes.

### Forge interno — primer bloque

El inventario reproducible se genera con `python -m scripts.forge_inventory --version 0.1.0-prealpha.1 --output <ruta-nueva.json>`. En el entorno de desarrollo identificó 140 paquetes, dos sin campos de licencia utilizables. Los metadatos requieren revisión de redistribución y el inventario de desarrollo sirve para analizar dependencias. Ejecuta el mismo script con el runtime de compilación autorizado para inventariar ese entorno.

`packaging/forge/internal.iss` define una instalación x64 por usuario para un payload onedir revisado. Invocación prevista: `ISCC.exe /DProductVersion=0.1.0-prealpha.1 /DPayload=<ruta-absoluta-onedir> packaging/forge/internal.iss`. Reinstalar la misma versión en la misma ubicación es el procedimiento de reparación previsto. Los proyectos, modelos y datos de usuario quedan fuera de la raíz de instalación. La auditoría local del 29 de noviembre encontró un editor onedir y un instalador compilados desde el commit `019dcb56ae1fe59fae21d84e8054d2cf522d315b`, con instalación, reparación y desinstalación registradas como exitosas. Estos artefactos son anteriores a los cambios locales posteriores de Forge; no verifican su compilación actual. La revisión de redistribución del payload y la validación en una máquina limpia siguen pendientes.

Herramientas candidatas, pendientes de autorización: PyInstaller 6.22.3 en un entorno de compilación aislado e Inno Setup 6.7.4. JRSoftware indica requisito de licencia para uso comercial. [PyInstaller](https://pypi.org/project/pyinstaller/6.22.3/) · [Inno Setup](https://jrsoftware.org/inno-setup/downloads)

### Forge Ascension — rendimiento NPU

La caché opcional de OpenVINO se guarda en `AETHRYXStudio/Cache/OpenVINO` bajo los datos locales del usuario. La clave incorpora el contenido ONNX, la forma, el runtime, el controlador y la arquitectura. En Intel AI Boost, con tensor fijo de ceros, el primer proceso tardó 13,045 s y el segundo 1,992 s. OpenVINO reportó `LOADED_FROM_CACHE` falso y verdadero, con compilación de 11,605 y 0,070 s y diferencia máxima de salida cero. La segunda inferencia en el mismo proceso tardó 0,173 s. No se mantuvo un proceso residente entre trabajos. Automática prioriza CPU en solicitudes aisladas por la latencia total registrada; Preferir NPU permite usar la caché y conserva retorno a CPU.

### Forge Ascension — distribución interna

- Compilación reproducible con `external/forge-runtime/Scripts/python.exe packaging/forge/compile_editor.py`. PyInstaller 6.22.3 se instaló únicamente en el entorno de compilación. Las dependencias de aplicación se analizan desde el entorno existente, sin copiarlo completo. La salida queda en `external/forge-build/editor/dist/AETHRYXStudio`.
- La prueba onedir abrió y cerró Tk desde un directorio ajeno con CUDA oculto, PATH limitado a Windows y datos locales aislados. El editor empaquetado no pasa su EXE como intérprete de TripoSG, TripoSR ni See-through. La integración de trabajadores externos en esta variante sigue pendiente; el flujo de desarrollo se conserva.
- La instalación interna usa Inno Setup 6.7.4 portable. Su descarga oficial pasó Authenticode con Pyrsys B.V. El archivo de licencia de esa versión permite el ensayo; el fabricante solicita licencia a usuarios comerciales y contempla la etapa previa a producción. [Licencia 6.7.4](https://raw.githubusercontent.com/jrsoftware/issrc/is-6_7_4/license.txt) · [Condiciones del fabricante](https://jrsoftware.org/inno-setup/purchase)
- Los dos paquetes que figuraban sin licencia en el inventario anterior declaran BSD-2-Clause y avisos LLVM para llvmlite 0.50.0, excluido del editor, y MIT para xatlas 0.0.9, presente. Se verificaron también sus avisos en los wheels instalados. La revisión completa de redistribución del payload sigue pendiente, incluidos binarios multimedia y dependencias nativas. [llvmlite](https://github.com/numba/llvmlite/blob/v0.50.0/LICENSE) · [xatlas](https://pypi.org/project/xatlas/0.0.9/)
- Para inventariar la compilación real, usa `python -m scripts.forge_inventory --version 0.1.0-prealpha.1 --commit <sha-completo> --payload <carpeta-onedir> --output <ruta-nueva.json>`. El comando genera SHA-256 por archivo y rechaza pesos, proyectos y rutas privadas conocidas.

### Operation Forge Rescue Final — 29 de noviembre de 2026

- La resolución de modelos valida rutas configuradas y no descarga pesos sin confirmación. Studio solicita permiso y el worker de consola requiere `--allow-model-download`; la ausencia de conexión produce un mensaje recuperable.
- Seis pruebas de regresión y 168 pruebas totales aprobaron. El test de CLI con pesos ausentes y modo offline no creó archivos. Hay pesos TripoSG locales disponibles; RMBG no se requiere en la ruta Studio que omite eliminación de fondo.
- Revisión del delta recuperado: sin credenciales, imágenes privadas, pesos, rutas personales ni binarios agregados. Los recursos locales ignorados permanecen fuera del checkpoint.
- Revisión Forge incrementada a `0.1.0-prealpha.2`. No se encontró `ISCC.exe` y no se instalaron dependencias; la recompilación del instalador y su ciclo de instalación/reparación/desinstalación quedan bloqueados. La validez en una máquina limpia y la revisión de redistribución siguen pendientes.

### Forge Pre-Alpha.2 — Operation Phoenix Awakening

El compilador recuperado es `external/forge-inno/ISCC.exe` de Inno Setup 6.7.4. Windows validó su firma Authenticode de Pyrsys B.V. La licencia local corresponde al ensayo interno. La autorización de distribución de Foundation sigue pendiente. [Licencia de Inno Setup 6.7.4](https://raw.githubusercontent.com/jrsoftware/issrc/is-6_7_4/license.txt)

Forge añade CPython 3.13.17 x64 para workers a partir del paquete oficial NuGet. Su SHA-256 está fijado en el compilador, se comprobó la firma Authenticode del intérprete y se conservaron los avisos de CPython y pip. El editor mantiene su intérprete congelado. El backend opcional crea un entorno bajo la raíz de recursos del usuario y guarda su ruta después de instalar y ejecutar `pip check`. Estos entornos referencian el Python base incluido. Tras desinstalar se conservan sus archivos. Para volver a usarlos, reinstala en la misma ruta o crea un entorno desde la nueva ubicación. [Paquete CPython](https://api.nuget.org/v3-flatcontainer/python/3.13.17/python.3.13.17.nupkg) · [Documentación de CPython para Windows](https://docs.python.org/3.13/using/windows.html#the-nuget-org-packages)

~~~powershell
curl.exe -fL https://api.nuget.org/v3-flatcontainer/python/3.13.17/python.3.13.17.nupkg -o external/forge-build/python-3.13.17.nupkg
& .\external\forge-runtime\Scripts\python.exe packaging/forge/compile_editor.py --build-dir external/forge-build/<carpeta-nueva> --python-package external/forge-build/python-3.13.17.nupkg
& .\packaging\forge\build.ps1 -ProductVersion 0.1.0-prealpha.2 -Payload <onedir> -OutputDirectory <carpeta-de-salida> -Compiler external/forge-inno/ISCC.exe
~~~

| Worker | Fuente y dependencias revisadas |
|---|---|
| TripoSG | Se empaquetan los módulos fuente de TripoSG, `aethryx_adaptive`, `aethryx_model_weights` y `aethryx_runtime` bajo `_internal/worker-code`. El entorno CUDA incluye PyTorch 2.11.0 y TorchVision 0.26.0 cu128, Diffusers 0.32.2, Transformers 4.57.6, Hugging Face Hub, Accelerate, PEFT, OpenCV, Jaxtyping, Typeguard, SciPy, scikit-image, Trimesh 4.7.4 y PyMeshLab. El instalador comprueba una exportación GLB con NumPy 2.2.6. El extractor normal usa scikit-image. El extractor flash requiere diso. [Wheels oficiales CUDA](https://download.pytorch.org/whl/cu128/torch/) · [Trimesh 4.7.4](https://pypi.org/project/trimesh/4.7.4/) |
| TripoSR | El checkout, los pesos y las configuraciones se seleccionan localmente. El entorno añade OmegaConf 2.4.0, rembg con ONNX Runtime CPU, ImageIO, ModernGL y xatlas. El adaptador de Studio proporciona marching cubes con scikit-image. [Código y licencia de TripoSR](https://github.com/VAST-AI-Research/TripoSR) |
| See-through | Checkout Apache-2.0 y checkpoint V2 locales. El entorno añade timm, pycocotools, psd-tools, PyYAML y Matplotlib además de la pila compartida. La variante de atención del checkout ensayado usa PyTorch. La ruta GGUF queda fuera del worker V2 estándar. [Proyecto See-through](https://arxiv.org/abs/2602.03749) |
| OpenVINO ISNet | Entorno separado con OpenVINO 2026.1.0, NumPy 2.2.6 y openvino-telemetry 2026.5.0. El worker desactiva telemetría, atribuye la ejecución a la NPU y Studio conserva el fallback a ONNX CPU. El controlador Intel es un requisito del equipo. [OpenVINO en PyPI](https://pypi.org/project/openvino/2026.1.0/) · [Requisitos de OpenVINO](https://docs.openvino.ai/2026/about-openvino/release-notes-openvino/system-requirements.html) |
| Blender | El script se ejecuta con el Blender externo elegido, que proporciona `bpy`, `bmesh` y el importador/exportador glTF. El editor y el GLB original siguen disponibles sin Blender. |

La instalación opcional usa wheels, índices explícitos en fases separadas y TLS. Los checkpoints deben proceder de fuentes autorizadas. PyMeshLab se obtiene de PyPI bajo GPLv3, y el candidato interno no incluye ese wheel, CUDA ni los pesos. Quedan pendientes el bloqueo con hashes de todas las dependencias transitivas, la auditoría de avisos y binarios del payload, y la aprobación de redistribución de código, modelos y activos. [Licencia de PyMeshLab](https://github.com/cnr-isti-vclab/PyMeshLab/blob/main/LICENSE) · [Seguridad de checkpoints de PyTorch](https://github.com/pytorch/pytorch/blob/main/SECURITY.md)


## Operation Phoenix Guardian — continuidad

Guardian parte de `d147ece`. El ciclo por usuario de Pre-Alpha.2 pasó en ruta corta y se revirtió de forma controlada en una ruta anidada. Los entornos de desarrollo y los artefactos internos quedan como referencia. La aprobación de redistribución requiere cerrar la auditoría de dependencias, verificar la compatibilidad y repetir las pruebas en Windows limpio.

### Guardian · dependencias y reubicación

`AETHRYX_GUARDIAN_SECURITY.md` registra los identificadores y versiones del inventario CUDA, las superficies de exposición observadas y el riesgo de compatibilidad de cada actualización. Se necesita autorización para preparar con wheels nuevos el entorno candidato. El runtime actual sigue siendo la referencia de comparación.

Genera un lock con `python -m scripts.forge_runtime_lock <reportes-pip> --runtime <id-versionado> --python 3.13.17 --audit <inventario> --output <directorio-nuevo>`. Resuelve la clausura en un entorno Windows x64 del Python objetivo. En CUDA, combina el informe de los wheels de PyTorch y TorchVision del índice oficial con el informe del resto de dependencias. Revisa el JSON y el SBOM, y conserva los wheels aprobados en un wheelhouse local. El inventario versionado de OpenVINO incluye los hashes publicados por PyPI, las dependencias y los datos de licencia disponibles. La resolución CUDA corregida sigue pendiente.

`install_optional_backend` acepta `requirements_lock` y `wheelhouse` para crear un entorno nuevo con `--no-index --no-deps --require-hashes`. `pip check` valida que el entorno contenga la clausura antes de registrarlo. La configuración del entorno anterior se conserva hasta que la instalación nueva tenga éxito. Forge detecta un `pyvenv.cfg` cuyo Python base ya falta. Tras mover Studio, recrea ese entorno desde el lock y registra el intérprete nuevo. La reparación automática y la verificación completa de archivos instalados siguen pendientes.

### Phoenix y Hub

`python -m aethryx_phoenix list` consulta GitHub Releases y muestra las notas. `python -m aethryx_phoenix stage --manifest <json> --signature <firma-binaria> --trusted-key <clave-publica-local> --directory <carpeta-existente> --channel prealpha` valida la firma antes de descargar. El manifiesto de esquema 1 declara `version`, `channel`, `expires`, `platform`, `min_windows_build`, `url`, `size` y `sha256`. La clave pública RSA se provisiona por separado como JSON con `modulus` y `exponent` en Base64. El formato de firma usa RSA PKCS#1 v1.5 con SHA-256. La prueba local generó una clave efímera en memoria.

`apply` recibe los mismos argumentos de manifiesto más `--archive`. Acepta un ZIP onedir firmado con `unpacked_size`, verifica la firma y el contenido, instala en paralelo y ejecuta el smoke test fuera de Studio. Solo pasa a activo tras comprobar el arranque. `rollback --directory <almacen>` verifica el inventario y los hashes de la versión previa antes de seleccionarla. `versions.json` registra versiones, directorios, hashes y operaciones. El rollback no reduce el máximo de versión aceptado para futuras descargas. Se verificó la transacción con paquetes sintéticos. La integración con el lanzador y la comprobación programada quedan pendientes, así como la selección de una clave de producción y el ciclo firmado con un release real.

`python -m aethryx_hub` inicia el Hub independiente. Proyectos crea y registra archivos `.aeth`, conserva el original al quitarlo del registro y lo abre en un Studio registrado que admita `--project`. Hardware usa las sondas locales de Adaptive Engine y muestra aceleradores enumerados por Windows. Las pestañas pendientes están desactivadas. El EXE del Hub se preparará tras validar sus recorridos con la próxima versión interna de Studio.

### Guardian X2

Phoenix usa un bloqueo del sistema operativo sobre un archivo estable. La salida del proceso libera el bloqueo. La entrada siguiente recupera el registro pendiente y descarta el directorio de staging si el puntero atómico nunca lo activó. El ZIP firmado declara `files` como mapa de rutas a SHA-256. Rollback vuelve a verificar esa evidencia con una clave pública provisionada por separado antes de revisar y ejecutar la versión previa. Los paquetes administrados anteriores que carezcan de inventario firmado requieren una transición explícita. Las descargas abandonadas por terminación abrupta aún requieren revisión.

El Hub consulta releases y aplica o revierte paquetes firmados tras consentimiento. Las tareas se ejecutan fuera del hilo de Tk. Se construye de forma independiente con `external/forge-runtime/Scripts/python.exe packaging/forge/compile_hub.py --build-dir <ruta-nueva>`. El instalador acepta el onedir del Hub mediante `-HubPayload`. Los nuevos venv creados con el Python incluido usan una copia versionada bajo datos de usuario para poder sobrevivir a la reubicación del editor. Los venv existentes se conservan y pueden recrearse cuando su base anterior desaparezca.
## 29 de noviembre de 2026 · Guardian X3 Resurrection

La validación manual recuperada (187/187 en 75,131 s) pertenece a `.venv`. El candidato CUDA tiene evidencia física recuperada y verificación local del inventario instalado. Quedan pendientes el recorrido integrado de Hub y Phoenix, la auditoría de los binarios congelados y la instalación limpia. La aprobación de distribución continúa pendiente.

El arranque de prueba de Hub y Studio onedir devolvió código 0 desde el directorio temporal con PATH limitado a Windows. Studio figura como `NotSigned` en Authenticode. Este ensayo se realizó en el PC de desarrollo.

El 30 de noviembre se verificó el registro de compilación del Hub onedir y se repitió su arranque fuera de desarrollo con código 0 y estado `NotSigned`. Se encontraron instaladores Pre-Alpha.1 y .2. En el área de Forge revisada no se encontró evidencia de Pre-Alpha.3. La aprobación de distribución y los ensayos de instalación limpia, migración y dos versiones firmadas con Phoenix siguen pendientes.
## 30 de noviembre de 2026 · Genesis Renaissance

La rama `antigravity/overdrive` quedó confirmada en `106760b` para Guardian X3. Existe respaldo previo verificable. La configuración TLS usa OpenSSL con verificación activa. La sesión de Codex aún recibe un error de cadena de certificados. La aprobación de distribución sigue pendiente.

Connect añadió clasificación de resolución y prioridad desde Ayuda y un historial SQLite transaccional que elimina sus entradas al borrar o expirar un informe. Los comentarios de clasificación se filtran antes de guardarlos. Las pruebas utilizaron informes sintéticos. La API loopback autenticada y el panel administrativo dedicado siguen pendientes.
