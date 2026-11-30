# AETHRYX Adaptive Engine

## Alcance actual

AETHRYX Adaptive Engine es un requisito transversal que selecciona perfiles según
hardware local y aplica políticas verificables al cargar o ejecutar motores.

## Hardware detectado

En la sesión RTX 5070 probada:

- GPU: NVIDIA GeForce RTX 5070
- VRAM: 12.227 GiB totales
- RAM: detectada automáticamente desde `psutil`
- CPU: núcleos detectados automáticamente
- Almacenamiento: espacio libre del directorio de trabajo

La prueba TripoSG observó 11.480 GiB de pico VRAM, por lo que el sistema selecciona
el perfil objetivo de 12 GiB.

## Perfiles

| Objetivo VRAM | Precisión | CPU offload | Carga secuencial | Estado |
|---:|---|---|---|---|
| 4 GiB | FP32/FP16 solo si el motor lo acepta | Sí | Sí | No probado |
| 6 GiB | FP32/FP16 solo si el motor lo acepta | Sí | Sí | No probado |
| 8 GiB | FP32/FP16 solo si el motor lo acepta | Sí | Sí | No probado |
| 12 GiB | FP16 | Sí | No | TripoSG probado |
| 16 GiB | FP16 | Sí | No | No probado |
| 24 GiB | FP16 | No | No | No probado |

Los perfiles no declaran compatibilidad de equipos que no hayan ejecutado el motor.

## Políticas implementadas

- Detección RAM/VRAM/CPU/GPU/almacenamiento libre.
- Selección de perfil objetivo.
- Carga/modelo CPU offload disponible en Diffusers.
- Carga secuencial para perfiles <=8 GiB.
- Memoria compartida y limpieza CUDA con `empty_cache`/`ipc_collect`.
- Descarga y liberación de objetos al finalizar.
- Reintento único ante CUDA OOM mediante caché limpia y offload secuencial.
- TripoSG conserva FP16 en GPU y FP32 en CPU.
- INT8/INT4 permanecen marcados como `none` o `engine-dependent`, nunca como
  compatibles con TripoSG sin una implementación probada.
- RAM <8 GiB activa modo edición básica y deshabilita generación.
- Prioridad de calidad: no reduce pasos ni recorta resolución por defecto.

## Benchmark comparativo

Prueba real registrada:

- Motor: TripoSG
- Entrada: personaje anime autorizado con máscara alfa.
- Pasos: 20
- Caras: 5.000
- Tiempo: 65.47 s
- VRAM pico: 11.480 GiB
- Resultado: 2.476 vértices / 5.000 caras
- Estado: válido como geometría de prueba, no watertight y no riggeada

Cada perfil futuro debe registrar las mismas métricas con el mismo asset:
tiempo, calidad visual, VRAM pico, VRAM final, caras, vértices, fallos y OOM.

## Limitaciones

- No existe soporte confirmado de INT8/INT4 en TripoSG.
- 4, 6, 8, 16 y 24 GiB no están certificados.
- CPU offloading puede aumentar significativamente el tiempo.
- El modo de edición básica no prueba todavía el visor PyVista con <=8 GiB RAM.
- Los presupuestos 4, 6, 8 y 12 GiB están habilitados y tienen ensayos de allocator en RTX 5070. Los perfiles de 16 y 24 GiB siguen pendientes de pruebas físicas.
- El hardware de referencia activo es exclusivamente RTX 5070 de 12 GiB
  hasta completar el avatar humanoide VRChat.
- TripoSG no expone `model_cpu_offload_seq`; el CPU offload y la carga secuencial
  no se aplican al pipeline personalizado hasta que el motor declare soporte.

## AETHRYX Foundation

- El inventario verificó un Intel Core Ultra 7 265KF, 20 hilos lógicos, 31,63 GiB de RAM, NVIDIA RTX 5070 con 12.227 MiB dedicados y controlador 621.40. PnP enumeró Intel AI Boost con controlador INF local y no reportó una GPU integrada presente. La enumeración no prueba ejecución NPU.
- Se ejecutó un cálculo real PyTorch CUDA y una inferencia ISNet CPU en ONNX Runtime. OpenVINO falta en el entorno actual. No se instalaron paquetes ni controladores. La sonda es opcional y el diagnóstico normal no ejecuta inferencia.
- Los workers TripoSG y TripoSR aceptan un límite optativo del allocator CUDA. Los ensayos de 4, 6, 8 y 12 GiB en la RTX 5070 rechazaron una petición sobredimensionada y ejecutaron un cálculo posterior. Los límites efectivos fueron 4.096, 6.144, 8.192 y 10.011 MiB por la reserva de 1 GiB y el espacio libre observado. Son simulaciones de presupuesto en una GPU física, sin certificar tarjetas inferiores ni las de 16/24 GiB.
- PnP reportó Intel AI Boost iniciado con controlador 32.0.100.4239. TripoSR completó una inferencia real bajo tope de 4.096 MiB en la RTX 5070. Resolución 96, semilla 42, 18.000 caras, pico asignado de 1.867,54 MiB y 2.006 MiB reservados. Carga, predicción y extracción tardaron 32,61 s en total. El recorte y el GLB permanecen locales. El modelo ejecutó en CUDA con extracción en CPU.
- Bloque de inventario y allocator validado con 138 aprobadas, cero fallidas y cero omitidas.
- El menú Archivo guarda un perfil de recursos para el siguiente worker. Eco fija 4 GiB, reserva de 1,5 GiB y 2 hilos. Equilibrado usa 8 GiB, reserva de 1 GiB y 4 hilos. Rendimiento usa 12 GiB, reserva de 1 GiB y 8 hilos. Personalizado admite otros presupuestos y un mínimo de RAM libre. Predeterminado conserva el comportamiento anterior. Los hilos se configuran dentro del worker y el mínimo de RAM libre es un control de admisión, sin límite duro de RAM. Se verificaron guardado y configuración desde Tk y el rechazo recuperable de admisión con un umbral fuera de la capacidad del equipo.
- Bloque de perfiles validado con 139 aprobadas, cero fallidas y cero omitidas. El checkpoint previo de inventario es `4bf0632`.

## Operation Nexus

- La ruta ISNet puede usar un Python OpenVINO aislado. `AETHRYX_NPU_MODE` acepta `off`, `auto` y `prefer-npu`. `AETHRYX_OPENVINO_PYTHON` identifica el intérprete externo. El worker selecciona NPU explícitamente y la ruta valida `EXECUTION_DEVICES`, forma y valores finitos. Si falta el runtime, expira o falla, se usa ONNX Runtime CPU. Un ensayo real sin runtime procesó una imagen sintética con ISNet CPU. La inyección de timeout fue una prueba simulada.
- OpenVINO 2026.1.0 dispone de wheel CPython 3.10 para Windows x64. El equipo usa Python 3.10.11 x64, build Windows 26300 y controlador Intel AI Boost 32.0.100.4239. La documentación requiere Windows 11 x64 desde 22H2 para NPU y controlador compatible. La edición/build del equipo y la combinación de runtime y controlador requieren verificación por ejecución. No se instaló el runtime. [Requisitos OpenVINO](https://docs.openvino.ai/2026/about-openvino/release-notes-openvino/system-requirements.html) · [Wheel oficial](https://pypi.org/project/openvino/2026.1.0/)
- TripoSR generó bajo límites efectivos de 6.144 y 8.192 MiB en la RTX 5070, resolución 96 y semilla 42. Ambos resultados tienen 18.000 caras y un pico de 1.867,54 MiB asignados y 2.006 MiB reservados. Son presupuestos simulados en la misma GPU. En Tk se abrió un proyecto, se ocultó y restauró una pieza y se exportó el GLB byte a byte con CUDA oculto y sin importar `torch.cuda`.
- Se reprodujo un worker CUDA cuyo Python hijo sobrevivió al cierre del lanzador del entorno virtual. Studio, See-through y la ruta NPU ahora terminan los descendientes del worker propio. Una nueva prueba real cerró ambos procesos con 128 MiB asignados y reservados en el hijo. La VRAM global registró 1.548 MiB antes, 1.859 MiB durante y 1.550 MiB después. La RAM residente del hijo fue 622,50 MiB. Son instantáneas globales y un ensayo controlado, sin afirmar aislamiento del consumo de otros procesos.

## Nexus X2 — Intel AI Boost

- OpenVINO 2026.1.0 se instaló desde PyPI en `external/openvino-runtime` con NumPy 2.2.6 y openvino-telemetry 2026.5.0. `pip check` no detectó dependencias rotas. El pip 23.0.1 del entorno aislado devolvió `CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate`. El pip 26.3 existente pudo instalar en ese entorno con `--python` y la confianza TLS de Windows. El worker desactiva telemetría.
- `python -m aethryx_preflight --probe-inference` detecta el entorno aislado. OpenVINO enumeró CPU, GPU y NPU. La sonda ReLU produjo el resultado esperado y `EXECUTION_DEVICES=NPU`. El runtime devuelve ese valor como cadena en este equipo.
- Archivo → NPU para segmentación guarda la preferencia. Automática y Preferir NPU prueban el runtime disponible y vuelven a CPU si falla. Desactivada es la opción inicial. El proceso aislado compila por invocación.
- Prueba física ISNet con referencia local 335 × 910 y tensor 1 × 3 × 1024 × 1024. CPU ONNX tardó 1,372 s en inferencia. NPU compiló en 9,845 s, la primera inferencia tardó 0,178 s y el recorrido aislado total 10,707 s. IoU 0,999963 a umbral 0,5; MAE 0,00003938. La comparación de máscaras se guardó localmente. Una entrada sintética sin detección útil permitió medir 0,159 s en la segunda ejecución de un modelo ya compilado.
- Las instantáneas de VRAM NVIDIA global fueron 1.698 y 1.707 MiB antes y después. RAM disponible global 14.426 y 14.515 MiB. No son picos ni atribución al worker. Actividad NPU y memoria atribuible pendientes.

### Forge Ascension — rendimiento NPU

La caché opcional de OpenVINO se guarda en `AETHRYXStudio/Cache/OpenVINO` bajo los datos locales del usuario. La clave incorpora el contenido ONNX, la forma, el runtime, el controlador y la arquitectura. En Intel AI Boost, con tensor fijo de ceros, el primer proceso tardó 13,045 s y el segundo 1,992 s. OpenVINO reportó `LOADED_FROM_CACHE` falso y verdadero, con compilación de 11,605 y 0,070 s y diferencia máxima de salida cero. La segunda inferencia en el mismo proceso tardó 0,173 s. No se mantuvo un proceso residente entre trabajos. Automática prioriza CPU en solicitudes aisladas por la latencia total registrada; Preferir NPU permite usar la caché y conserva retorno a CPU.


## Operation Phoenix Guardian — continuidad

Awakening registró un pico de 5.714,6 MiB asignados por PyTorch para una ejecución real de TripoSG empaquetado en RTX 5070 con 5 pasos y 4 hilos. Esta medición por proceso se añade a los ensayos de allocator existentes. La matriz TripoSG bajo los seis presupuestos y la coexistencia con otra carga gráfica quedan pendientes.

Guardian volvió a medir 5.714,6 MiB asignados de pico para TripoSG y 2.360,5 MiB para See-through, en el mismo hardware con una imagen sintética. El Hub reutiliza la detección local sin cargar PyTorch. Windows enumeró Intel AI Boost y OpenVINO confirmó ejecución NPU en el ensayo independiente de ISNet. El inventario de Hardware del Hub es una lectura puntual. Siguen pendientes la monitorización durante generación, FPS, concurrencia y pausa segura.
## 29 de noviembre de 2026 · Guardian X3 Resurrection

Se recuperó evidencia física de TripoSR a 4, 6 y 8 GiB en una RTX 5070 de 12 GiB. Las tres ejecuciones alcanzaron 1.858,4 MiB asignados y 2.028 MiB reservados según el asignador. Falta validar el muestreo de recursos en ejecución, los presupuestos restantes y la coexistencia con una carga gráfica controlada.

X3 repitió las tres pruebas en el candidato CUDA y confirmó por SHA-256 los tres GLB. Se midieron 11.035 MiB libres al comenzar y se mantuvo una reserva de 1.024 MiB en el cálculo de los techos del asignador. Los tiempos por etapa están en el registro Guardian.
## 30 de noviembre de 2026 · Genesis Renaissance

La comparación X2/X3 de rendimiento sigue abierta. El bloque de importación de referencias se verificó con imágenes sintéticas en Tk sin inferencia pesada. Para atribuir la variación de tiempos quedan pendientes las mediciones comparables por etapa en frío y caliente.

See-through se midió en la RTX 5070 con el candidato CPython 3.13.17 y PyTorch 2.15.0+cu132, el mismo worker, checkpoint y RGBA 256 × 256 de X3. Los dos procesos se lanzaron en serie. Ambos comenzaron con 1.470 MiB globales en uso según NVIDIA. En el primero, sin precalentamiento, carga 10,195 s, inferencia 12,177 s y total de proceso 103,400 s. En el segundo, carga 0,778 s, un precalentamiento y tres inferencias de 0,19966 / 0,19963 / 0,20055 s, con total de proceso 16,750 s. Ambos repiten los picos de 2.351,4 MiB asignados y 2.670 MiB reservados y el SHA-256 X3. El segundo proceso se benefició de la ejecución anterior y la actividad de fondo del host no se aisló. Los totales incluyen etapas fuera de los contadores del worker. La diferencia observada no atribuye causalidad a CUDA y falta instrumentación para desglosar importación y transferencias. TripoSG queda pendiente.
