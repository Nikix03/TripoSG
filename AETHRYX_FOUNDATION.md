# AETHRYX Foundation

Omega sigue siendo la base artística y de avatares. Pre-Alpha 0.1 mantiene sus resultados históricos y su aceptación abierta. El alcance de distribución tiene criterios propios y carece de un porcentaje comprobado.

| Bloque | Estado comprobable | Criterio de aceptación |
|---|---|---|
| Inventario Adaptive Engine | Parcial. CPU, RAM, almacenamiento, adaptadores Windows e inventario NVIDIA comprobados | Distinguir memoria dedicada y compartida, validar AMD e Intel en equipos reales y registrar sensores cuando existan |
| NPU y backends | Intel AI Boost enumerado. OpenVINO ausente. CUDA y ONNX CPU comprobados | Ejecutar un modelo real en NPU con atribución del dispositivo. Verificar fallback y comparar calidad, latencia y recursos |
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

## Nexus X2 ? Intel AI Boost

- OpenVINO 2026.1.0 se instal? desde PyPI en `external/openvino-runtime` con NumPy 2.2.6 y openvino-telemetry 2026.5.0. `pip check` no detect? dependencias rotas. El pip 23.0.1 del entorno aislado devolvi? `CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate`. El pip 26.3 existente pudo instalar en ese entorno con `--python` y la confianza TLS de Windows. El worker desactiva telemetr?a.
- `python -m aethryx_preflight --probe-inference` detecta el entorno aislado. OpenVINO enumer? CPU, GPU y NPU. La sonda ReLU produjo el resultado esperado y `EXECUTION_DEVICES=NPU`. El runtime devuelve ese valor como cadena en este equipo.
- Archivo ? NPU para segmentaci?n guarda la preferencia. Autom?tica y Preferir NPU prueban el runtime disponible y vuelven a CPU si falla. Desactivada es la opci?n inicial. El proceso aislado compila por invocaci?n.
- Prueba f?sica ISNet con referencia local 335 ? 910 y tensor 1 ? 3 ? 1024 ? 1024. CPU ONNX tard? 1,372 s en inferencia. NPU compil? en 9,845 s, la primera inferencia tard? 0,178 s y el recorrido aislado total 10,707 s. IoU 0,999963 a umbral 0,5; MAE 0,00003938. La comparaci?n de m?scaras se guard? localmente. Una entrada sint?tica sin detecci?n ?til permiti? medir 0,159 s en la segunda ejecuci?n de un modelo ya compilado.
- Las instant?neas de VRAM NVIDIA global fueron 1.698 y 1.707 MiB antes y despu?s. RAM disponible global 14.426 y 14.515 MiB. No son picos ni atribuci?n al worker. Actividad NPU y memoria atribuible pendientes.

### Forge interno ? primer bloque

El inventario reproducible se genera con `python -m scripts.forge_inventory --version 0.1.0-prealpha.1 --output <ruta-nueva.json>`. En el entorno de desarrollo identific? 140 paquetes, dos sin campos de licencia utilizables. Los metadatos requieren revisi?n de redistribuci?n y el inventario de desarrollo sirve para analizar dependencias. Ejecuta el mismo script con el runtime de compilaci?n autorizado para inventariar ese entorno.

`packaging/forge/internal.iss` define una instalaci?n x64 por usuario para un payload onedir revisado. Invocaci?n prevista: `ISCC.exe /DProductVersion=0.1.0-prealpha.1 /DPayload=<ruta-absoluta-onedir> packaging/forge/internal.iss`. Reinstalar la misma versi?n en la misma ubicaci?n es el procedimiento de reparaci?n previsto. Los proyectos, modelos y datos de usuario quedan fuera de la ra?z de instalaci?n. Estas rutas son un dise?o de empaquetado y su integraci?n con el lanzador distribuido est? pendiente. A?n no se compil?, reinstal? ni desinstal? un ejecutable en una m?quina limpia.

Herramientas candidatas, pendientes de autorizaci?n: PyInstaller 6.22.3 en un entorno de compilaci?n aislado e Inno Setup 6.7.4. JRSoftware indica requisito de licencia para uso comercial. [PyInstaller](https://pypi.org/project/pyinstaller/6.22.3/) ? [Inno Setup](https://jrsoftware.org/inno-setup/downloads)
