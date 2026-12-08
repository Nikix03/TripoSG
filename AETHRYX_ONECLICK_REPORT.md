# Operación Genesis OneClick · 8 de diciembre de 2026

## Flujo de Studio

Automático es el modo inicial. Seleccionar o arrastrar imágenes carga la referencia. El botón principal arranca la preparación y la entrega local de un borrador editable, con el ajuste frontal Genesis como fuente de la geometría y profundidad inferida de la plantilla. Estudio avanzado conserva los asistentes y la revisión CharacterGen. TripoSG conserva su entrada de generación independiente.

El flujo automático acepta un archivo, un conjunto con papeles identificables por nombre y hojas con paneles separados distinguibles por la silueta y la pose frontal. Cuando la frontal resulta ambigua, el trabajo indica cómo elegirla en Analizar hoja. Los paneles y el alfa se escriben en copias. Las referencias secundarias se conservan como observaciones y la exportación expone cuáles usó el ajuste. La ruta automática actual ajusta una sola frontal. La evidencia facial se acota al área superior de la silueta y se comprueba con la posición relativa de ojos, nariz y boca.

El progreso global cuenta etapas y la barra de la etapa indica actividad indeterminada. Studio muestra tiempo, estado y lecturas de recursos disponibles. La cola persiste trabajos, recupera un ajuste de referencias con huellas verificadas y conserva archivos parciales y diagnósticos locales por intento. La cancelación es cooperativa y puede tardar hasta el siguiente punto de control del código nativo. KIRIA puede consultar la etapa mediante el resumen de la cola. La consola conserva mensajes filtrables por nivel y puede expandirse.

Los resultados incluyen la carpeta verificada, un comando para copiar la entrega y un lanzador de Unity para la versión declarada por un proyecto seleccionado si está instalada en la ruta estándar de Hub. El ZIP contiene el puente existente y sus instrucciones de importación. La procedencia distingue la auditoría local de GLB y ZIP de la importación, Humanoid y VRChat. El borrador sigue etiquetado como tal incluso con rig y expresiones exportados.

## Diagnóstico y regresión JSON

Se reprodujo el error exacto de Python con un valor infinito inyectado en una proyección frontal. El traceback terminó en `json.encoder.JSONEncoder.iterencode`, con el mensaje `ValueError: Out of range float values are not JSON compliant`. El campo inyectado fue `anatomy_setup.views.front.projection[0][0]`. El traceback original del incidente sigue pendiente. La ejecución observada con la imagen real llegó a exportación.

La validación informa la ruta del dato no finito antes de escribir proyectos, metadatos o auditorías. Los buffers flotantes de rig se validan antes de escribir y la preparación de malla verifica vértices y transformaciones. La regresión inyecta NaN y ambos infinitos y confirma que un guardado fallido conserva el archivo anterior. La traza completa de los fallos OneClick se conserva en el directorio privado del trabajo.

## Ensayo físico con nikifinal.png

- Entrada RGB de 1086 × 1448, SHA-256 registrado localmente. Windows, RTX 5070 y perfil Studio Quality. El proyecto registró pasos 50, caras −1, semilla 42 y guidance 7 por compatibilidad. El ajustador de plantilla usa sus propios parámetros y no ejecuta difusión con esos cuatro valores.
- Primera ejecución gráfica desde el botón, con ISNet, See-through V2 y ajuste Genesis. La entrega estuvo lista a los 348,88 s desde que comenzó el arnés, incluidos unos 31 s de carga inicial. El constructor de la entrega registró 131,32 s. Tk procesó 1552 invocaciones del temporizador de prueba. Se observó una muestra global de 11.058 MiB de VRAM sobre 12.227 MiB durante el proceso. La muestra representa el consumo del dispositivo en ese instante.
- El GLB articulado pasó auditoría local con 71.998 triángulos, 53 juntas, 15 canales de visemas, 41 nodos con piel y 3 materiales Base Color. Se generaron `Avatar.aeth`, las variantes GLB y `Unity-AETHRYX.zip`. La evidencia frontal registró 13 anclas de pose, 3 anclas inferidas desde la silueta y 12 puntos faciales. Los artefactos y las imágenes quedan en almacenamiento local ignorado por Git.
- Se comprobó el rechazo de una referencia ausente desde el botón. Una inyección de 1 GiB libre con un mínimo configurado de 4 GiB activó el rechazo por RAM. La prueba de memoria fue controlada.
- Un segundo recorrido registró See-through V2 local en RTX 5070, con 12,81 s de carga, 23,19 s de inferencia, 2.360,55 MiB de pico asignado y 2.660 MiB de pico reservado por PyTorch. Se conservó la salida completa del worker.
- En el segundo recorrido, el botón Cancelar detuvo el trabajo al siguiente control de la fase geométrica. La cola registró el intento como cancelado y el reintento reutilizó `Genesis.aeth` y las referencias preparadas. La geometría volvió a ejecutarse. El arnés acumuló 2772 pulsos de Tk, verificó el ZIP y los archivos de entrega y comprobó el SHA-256 intacto de la imagen original.
- Una prueba Tk entregó `nikifinal.png` mediante el mensaje nativo de arrastre de Windows y verificó la carga de la referencia, la consola visible, su expansión y el filtro de errores.
- Un proceso de prueba terminó deliberadamente con código 17. La ruta de segmentación propagó el error y guardó la salida de diagnóstico completa.
- La suite `.\.venv\Scripts\python.exe -m unittest discover -s tests` pasó 210 pruebas en 191,378 s. Las comprobaciones posteriores de anatomía y OneClick pasaron sus 13 pruebas.
- Unity 2022.3.22f1 se inició en batch con el puente y el candidato, sobre un proyecto aislado. El canal IPC del cliente de licencias rechazó la conexión y el editor abortó con código 199 antes de importar.
- El estimador propuso dos colores cálidos para los iris, `#af7279` y `#b76174`. Estos valores dejan sin acreditar la heterocromía de la referencia. Vestuario y accesorios siguen pendientes de revisión por pieza.
- MediaPipe emitió avisos de proyección y registró intentos fallidos de enviar métricas a Clearcut. El ajuste y la exportación se ejecutaron en el equipo. El modo totalmente desconectado debe verificarse en un entorno con bloqueo de red controlado.

## Aceptación pendiente

- Reconstrucción multivista real y un candidato neuronal que conserve identidad facial, manos, cabello, ropa, accesorios y heterocromía con evidencia geométrica. El borrador de plantilla conserva procedencia y permite edición, con fidelidad artística pendiente.
- Pruebas sobre hojas ambiguas, falsos positivos en prendas y cabello y conjuntos multivista reales representativos. La detección automática de componentes anatómicos en una malla neuronal requiere sus propias pruebas.
- Validación en Unity de la importación y del Avatar Humanoid y validación en el SDK de VRChat. La aprobación de distribución sigue separada según Foundation.

## Fase II · CharacterGen predeterminado

Automático abre un trabajo CharacterGen con una frontal y síntesis multivista, o con cuatro observaciones nombradas. **Borrador de plantilla** queda como modo explícito. Una reconstrucción neuronal completada conserva el GLB nativo, UV y albedo. La revisión reutiliza la frontal observada de la copia del trabajo cuando existe. La entrega conserva la puerta anatómica antes del rig. La carga y las fases de duración desconocida tienen actividad indeterminada. Durante el denoising, Studio solo muestra porcentajes extraídos de contadores de pasos compatibles con la petición.

El 8 de diciembre la prueba gráfica con `nikifinal.png` confirmó la consola visible, el modo Automático y el inicio del trabajo CharacterGen. La admisión rechazó el intento con 4,0 GiB de RAM disponible frente al mínimo de 8 GiB. Durante las comprobaciones, la VRAM libre también estuvo por debajo del mínimo de 5 GiB. Quedaron el registro y el trabajo reintentable. No se creó un paquete de plantilla durante ese intento. Los contadores de pasos se verificaron con un subprocess de prueba. Sigue pendiente medirlos durante una ejecución física de Fase II y evaluar rostro, heterocromía, cabello, vestuario y accesorios sobre su candidato.

El registro local del ensayo físico 2D de Alpha contiene la marca de inicio de inferencia y contadores con denominador 40 en el formato que Studio reconoce en Fase II.

Unity 2022.3.22f1 arrancó en un proyecto vacío con código 0 fuera del sandbox, con inicialización del motor y actividad de licenciamiento. Eso reduce el alcance del error 199 previo al contexto de arranque observado. La prueba conserva el cliente oficial y la licencia de la estación. La gestión de activaciones corresponde a Unity Hub. [Documentación oficial de licencias](https://docs.unity.com/en-us/hub/manage-license)

En un segundo proyecto aislado, Unity importó el GLB articulado del borrador de Fase I mediante el puente de AETHRYX. El ensayo terminó con código 0, 41 renderers de malla con piel y un Avatar que Unity declaró humanoide y válido. Rotar el brazo superior izquierdo 30 grados desplazó vértices de la malla base hasta 0,0770 unidades del modelo. Esta evidencia corresponde al borrador de plantilla. La importación y el rig del candidato neuronal siguen abiertos.

Para repetir la prueba, instala el puente local en un proyecto aislado, copia `scripts/AethryxBridgeSmoke.cs` en `Assets/Editor`, define `AETHRYX_UNITY_FIXTURE` con el GLB articulado y ejecuta Unity con `-batchmode -nographics -executeMethod AethryxBridgeSmoke.TestGeneratedAvatar`. El registro identifica el resultado como `AETHRYX_GENERATED_IMPORT`.
