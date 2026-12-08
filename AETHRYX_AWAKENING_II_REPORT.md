# Genesis Awakening II · Adaptive Performance

La presión observada en Ascension coincidió con juegos, navegador y herramientas de desarrollo activos. La admisión evalúa la disponibilidad del momento. No implica que la RTX 5070 ni la RAM instalada sean insuficientes.

| Perfil | Presupuesto y reserva CUDA | Protección antes de iniciar CharacterGen |
|---|---|---|
| Gaming | 6 GiB de presupuesto y 1,5 GiB de reserva | 10 GiB libres de RAM, CPU y GPU por debajo de 65 %, prioridad de proceso inferior a Normal en Windows |
| Equilibrado | Hasta 12 GiB de presupuesto y 1 GiB de reserva | 8 GiB libres de RAM, CPU y GPU por debajo de 90 % |
| Máximo rendimiento | Techo configurable de 256 GiB y 0,5 GiB de reserva | 8 GiB libres de RAM. El allocator queda limitado por el dispositivo y la VRAM libre después de la reserva |

Equilibrado es el valor inicial para nuevas preferencias. Archivo → Perfil de recursos permite ajustar presupuesto, reserva, hilos solicitados, RAM libre mínima y espera máxima. CharacterGen conserva sus mínimos de 8 GiB de RAM y 5 GiB de VRAM libre. El mínimo efectivo puede subir por reserva, perfil o picos de la misma etapa. El launcher aplica el límite al allocator de PyTorch en el proceso privado y vuelve a comprobar el mínimo después de inicializar CUDA. Los modelos de cada fase salen de memoria cuando finaliza el proceso 2D o 3D. El límite se aplica al allocator y las asignaciones externas siguen dependiendo del runtime. Las fases privadas conservan su código y su propia configuración explícita de hilos.

Studio muestra el perfil, la etapa, el tiempo, los recursos globales disponibles y la espera. Cada espera es cancelable. Por defecto se observa presión durante hasta 120 s y, si cambia, se exige que dos lecturas consecutivas permitan iniciar. Al agotar el plazo, el trabajo queda reintentable desde la cola. Los errores permanentes de configuración y los OOM del worker no se reinician automáticamente. TripoSG conserva su recorrido y recibe el perfil del proceso. La espera automática se aplica a la admisión de CharacterGen.

## Medición física con nikifinal.png

ISNet 1024 × 1024 procesó la referencia RGB de 1086 × 1448 en CPU y en Intel AI Boost. La caché de binarios compilados reside en los datos locales de Studio y conserva la clave basada en modelo, versión de OpenVINO, controlador y arquitectura. El respaldo CPU permanece disponible.

| Corrida | Total | Compilación | Caché | IoU con CPU a umbral 128 |
|---|---:|---:|---|---:|
| CPU | 1,533 s | — | — | 1 |
| Gaming, caché fría | 12,796 s | 11,174 s | Fría | 0,999947 |
| Equilibrado | 1,729 s | 0,109 s | Reutilizada | 0,999947 |
| Máximo rendimiento | 1,683 s | 0,082 s | Reutilizada | 0,999947 |
| Gaming, repetición | 1,710 s | 0,064 s | Reutilizada | 0,999947 |

La prioridad de un proceso de prueba propio fue Below Normal en Gaming y Normal en los otros perfiles. El orden de corridas comparte caché y los tiempos son observaciones individuales de segmentación. La comparación de velocidad y fidelidad del avatar completo requiere tres inferencias de CharacterGen con las mismas entradas y condiciones comparables.

La prueba Tk de Gaming usó un límite de espera de 8 s. Studio mostró la espera y la cerró a los 8,28 s con 6,61 GiB de RAM libre, 5.408 MiB de VRAM libre, 35,7 % de CPU y 24 % de GPU. En este perfil se requerían 10 GiB y 6.144 MiB. El proceso neuronal quedó sin iniciar y el trabajo se preservó. La reanudación tras dos lecturas favorables y la cancelación durante la espera se probaron con lecturas controladas.

Para repetir la comparación de segmentación, ejecuta desde el repositorio `.\.venv\Scripts\python.exe -m scripts.benchmark_adaptive_profiles <imagen> <informe.json>`. Usar un directorio de datos de Studio nuevo permite observar la compilación inicial. Mantener ese directorio permite medir la reutilización.

## Cierre del checkpoint

Checkpoint funcional `676b54d19e94f46b7df0ac6351fe3856099b4ffd`. El script publicado reprodujo el mismo IoU en los tres perfiles, con 1,88–2,13 s y caché reutilizada. La prueba Tk confirmó que Studio guarda los tres perfiles y que los ajustes personalizados conservan la estrategia del perfil activo.

Pasaron 219 pruebas en 102,169 s. La primera ejecución de la suite heredó el directorio del ensayo gráfico y produjo dos errores de aislamiento. La repetición quitó esa variable del entorno de la suite. Se comprobó el SHA-256 intacto de la imagen de referencia. Las capturas y los registros locales permanecieron fuera del checkpoint.
