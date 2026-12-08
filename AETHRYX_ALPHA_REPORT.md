# AETHRYX 0.1 Alpha privada · Genesis Alpha

Continuación del 5 de diciembre de 2026 en `kiria/genesis-rebirth`, desde `648a4a6`. La etiqueta Alpha identifica una compilación privada de Studio. La aceptación de un avatar neuronal en Unity y VRChat se mantiene por separado. [Convergence](AETHRYX_CONVERGENCE_REPORT.md)

## Entregado en Studio

- **OneClick.** El menú de entrada CharacterGen ofrece botones para una imagen, una hoja, cuatro vistas y un GLB existente. Si el trabajo contiene las vistas guardadas, la revisión puede reutilizar su frontal mediante confirmación. Una frontal sintética conserva su origen en el proyecto y KIRIA queda informada de que aún falta una observación; las vistas aportadas por el usuario conservan su origen manual. Un GLB externo sigue admitiendo escoger una referencia.
- **KIRIA.** La ventana Memoria local puede editar una pregunta/respuesta guardada y gestionar un alias de perfil local. Los datos viven en la misma SQLite privada que ya usa el historial. El alias aparece en la ventana y no se envía como parte del prompt del modelo. El guardado de conversación sigue siendo optativo y los turnos solo se añaden al contexto por selección explícita. Antigravity Sentinel conserva los seis archivos separados de su worktree.
- **CharacterGen.** El worker recorta usando la caja alfa completa y encaja la silueta dentro de un lienzo 2:3 sin cortar extremos. La prueba sintética compara el encuadre anterior (izquierda) con el nuevo (derecha). Los extremos rojo y verde sobreviven en el nuevo. Este cambio conserva píxeles de entrada y no fabrica detalles anatómicos. Prueba visual de encuadre (evidencia local)

## Evidencia y límites de aceptación

- El recorrido de usuario nuevo se probó en Tk con datos aislados. Se seleccionó el botón **GLB existente** y se importó el GLB real de First Life sin suavizar (evidencia local). El trabajo llegó a revisión y conservó la huella SHA-256 registrado localmente. KIRIA pudo leer su estado en la cola. Registro Tk (evidencia local)
- La lámina de Convergence (evidencia local) conserva los defectos por etapa y sigue siendo el punto de comparación. El proyecto diagnóstico (evidencia local) carece de aprobación anatómica. El cierre topológico del cuerpo candidato no verifica identidad, separación de pelo y prendas ni deformación.
- Se conservan los resultados previos del importador Unity sobre fixtures y el bloqueo histórico de licencias 199. No se avanzó automáticamente a rigging ni se certificó VRChat. No se añadieron expresiones de plantilla a Niki.
- [Informe de recursos anterior](AETHRYX_CONVERGENCE_REPORT.md) y evidencia física previa de ISNet/Intel AI Boost en [Foundation](AETHRYX_FOUNDATION.md). El cambio de encuadre no altera el perfil CUDA ni el uso separado de CPU y GPU. Ninguna dependencia o checkpoint se descargó o instaló.

## Cómo probarlo

1. Desde fuentes, inicia `.\.venv\Scripts\python.exe app.py`. Pulsa **GENERAR AVATAR PARA UNITY → Sí → GLB existente** y elige `external/genesis-unification/native-first-life/first-life-native.glb`. En **Cola de componentes → Ver malla** puedes inspeccionar el resultado. Para esta malla, deja pendiente la revisión anatómica.
2. Si dispones de un set de vistas propias que cubra el personaje con encuadre compatible, elige **Cuatro vistas**, en orden derecha, espalda, izquierda y frente. El trabajo usa la ruta privada ya preparada y conserva las salidas para reintentar desde la cola. Cuando un candidato aceptado llegue a revisión anatómica, Studio ofrece reutilizar la frontal guardada.
3. En **KIRIA → Memoria local…**, usa **Perfil…** para crear, cambiar o borrar el alias. Selecciona un turno y pulsa **Editar**. Un historial vacío se puede alimentar activando explícitamente el guardado de conversación CPU o importando el JSON de memoria autorizado.
4. Los runtimes privados permanecen externos. Para apuntar a otra ubicación, configura `AETHRYX_CHARACTERGEN_ROOT` o `AETHRYX_KIRIA_RUNTIME` en la terminal desde la que se abre Studio. Para el anterior respaldo ejecutable, consulta [Convergence](AETHRYX_CONVERGENCE_REPORT.md).

## Checkpoints

- `d60f097` · Selección visual de entrada, reutilización de frontal y procedencia sintética.
- `dae3bed` · Edición de memoria, perfil local e identificación de Alpha.
- `53f963b` · Encuadre del worker CharacterGen en el repositorio privado aislado.

## Pruebas de software

- Suite completa **208 aprobadas en 123,525 s**. Pasaron las dos pruebas dirigidas de memoria y el arranque de Studio desde fuentes. El ensayo Tk de OneClick usó diálogo y cola reales, con selección de archivo automatizada.
- La caja de alfa de Niki mide 798 × 1.448 px. El lienzo anterior no necesitaba recorte horizontal adicional para esta silueta y omitía la última fila y columna de su caja. El nuevo encuadre conserva los extremos y usa 966 × 1.449 px de lienzo. La mejora más clara se observa en siluetas anchas. Medición de entrada (evidencia local)

## Ensayo físico 2D de Niki

- Se completó offline un ensayo controlado con la máscara de First Life, conservada mediante alfa, y los mismos parámetros de síntesis. Semilla 2333, 40 pasos, guidance 5, cuatro vistas de 512 × 768, FP16 y transferencia secuencial CPU/CUDA. La corrección de encuadre fue el cambio de preprocesamiento evaluado. Se generaron cuatro PNG nuevos. Izquierda (evidencia local) · Derecha (evidencia local) · Espalda (evidencia local) · Frente (evidencia local)
- La diferencia promedio absoluta por canal entre los pares va de 1,55 a 3,16 sobre 255, incluyendo el fondo. Corresponde a cambios pequeños de imagen. La comparación visual muestra que los iris continúan predominantemente dorados, los dedos siguen simplificados y la vista frontal aún llega al borde del encuadre de salida. El corte de una silueta ancha en el **lienzo de entrada** quedó corregido. El encuadre sintetizado y la identidad facial requieren evidencia adicional. Se conservó el 3D de First Life y se descartó una nueva inferencia 3D en esta pasada. Comparación de las ocho vistas (evidencia local) · Diferencias (evidencia local)
- Carga instrumentada 349,17 s, denoising 66 s y total instrumentado 457,25 s. Pico PyTorch de 2.809 MiB asignados y 3.294 MiB reservados. Pico residente del proceso 9,27 GiB. Mínimos muestreados globales de 2,84 GiB de RAM libre y 6.649 MiB de VRAM libre. La compilación se ejecutó simultáneamente durante parte del ensayo, por lo que estas cifras no atribuyen la presión global a CharacterGen. La ausencia de Triton emitió el aviso conocido y SDPA completó el ensayo. Métricas (evidencia local) · Registro (evidencia local) · Muestreo (evidencia local)
