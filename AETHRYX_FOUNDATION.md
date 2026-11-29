# AETHRYX Foundation

Omega sigue siendo la base artística y de avatares. Pre-Alpha 0.1 mantiene sus resultados históricos y su aceptación abierta. El alcance de distribución tiene criterios propios y carece de un porcentaje comprobado.

| Bloque | Estado comprobable | Criterio de aceptación |
|---|---|---|
| Inventario Adaptive Engine | Parcial. CPU, RAM, almacenamiento, adaptadores Windows e inventario NVIDIA comprobados | Distinguir memoria dedicada y compartida, validar AMD e Intel en equipos reales y registrar sensores cuando existan |
| NPU y backends | Intel AI Boost enumerado. OpenVINO ausente. CUDA y ONNX CPU comprobados | Ejecutar un modelo real en NPU con atribución del dispositivo. Verificar fallback y comparar calidad, latencia y recursos |
| Recursos | Perfiles persistentes y límite optativo del allocator PyTorch | Perfiles ecológico, equilibrado, rendimiento y personalizado. Límites por backend, telemetría por proceso, pausa, cancelación y recuperación |
| Compatibilidad | Simulación de presupuestos 4/6/8/12 GiB en RTX 5070 | Matriz física de motores y precisiones, incluida CPU sin GPU dedicada y 16/24 GiB. Mantener edición y exportación sin generación |
| Diagnóstico y feedback | SQLite local con consentimiento, agrupación, consulta y exportación revisada | SQLite privado, huellas de errores, consentimiento, sanitización, retención y borrado, exportación revisada |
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

En **Ayuda** se pueden registrar y revisar informes locales. La descripción voluntaria queda en SQLite y la exportación contiene solo campos predefinidos. Los informes se pueden borrar por identificador y se purgan al consultar después de 30 días sin actividad. No se envía información. Quedan pendientes las transiciones de estado, la API, el panel y el registro de cierres anormales.
