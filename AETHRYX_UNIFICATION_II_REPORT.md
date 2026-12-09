# Genesis Unification II · 8 de diciembre de 2026

## Integración y continuidad

Rama independiente `kiria/genesis-unification-ii`, creada desde `aa4ab0404579283c2d4a60dce6a436bfacd9eacb`. El ancestro común con Antigravity es `1307d545501c78dbea773d027510ca317a8e5345`. Las correcciones verificadas de `86b4ecd75673d6d94064df90388710da000672b6` se incorporaron por cherry-pick. Se recuperó el botón del fundador de la hoja de personaje conservando el diseño compacto. El worktree original y `.vscode/` quedaron intactos. Las salidas físicas y los recursos privados se guardaron fuera del índice.

## Hallazgos corregidos

- La orientación automática exige el manifiesto local del proceso 3D validado, la conversión nativa de First Life y la huella del GLB resultante. Un GLB externo, antiguo o alterado necesita revisión de la orientación. La presencia de una frontal verificada carece de efecto sobre el eje.
- Las vistas reutilizadas de CharacterGen guardan huellas de los cuatro PNG, huellas de entradas y procedencia de síntesis o suministro. Studio coteja la copia frontal con la huella de la entrada antes de ofrecer su reutilización. Una vista antigua sin huellas queda disponible para revisión manual.
- La limpieza CUDA se ejecuta después de que el propietario suelte las referencias. La función recoge objetos inalcanzables y limpia caché ociosa. Mantiene los objetos vivos con propietarios activos.
- Las consultas normales de Studio tienen precedencia. Los comandos de Developer siguen disponibles y `contexto código:` autoriza el uso explícito de hasta dos fragmentos acotados para la conversación CPU. Studio etiqueta por separado la recuperación estática y la interpretación del modelo.

## Programación asistida y seguridad

Se revisaron las copias de Sentinel y Singularity. Los puntos de riesgo eran los destinos de servidor configurables, los argumentos amplios de unittest, la validación de permisos de prueba después de aplicar y la restauración basada en rutas del manifiesto. Los prototipos originales permanecen locales. La integración incorpora un flujo acotado en KIRIA Developer en el que se puede pedir una propuesta CPU o pegar un diff editable. El operador autoriza la suite fija, los archivos a modificar y Git por separado antes de aplicar. El resultado del modelo permanece como texto hasta la revisión.

La aplicación requiere coincidencia entre destinos del diff y los interpretados por Git, archivos ya rastreados y estado limpio para cada destino. La restauración requiere autorización independiente, valida que respaldo y destino permanecen en sus áreas y compara las huellas antes de escribir. El manifiesto se publica con reemplazo atómico desde un temporal único. La bitácora recuperada de Copilot usa un JSONL local sin incluir el objetivo ni el contenido del parche. El flujo nuevo usa el modelo local en un proceso sin servidor HTTP. El cliente Ollama existente conserva su dirección loopback fija. La ejecución se limita a suites conocidas con datos temporales y permisos normales del usuario.

Studio arrancó en Tk y la ruta de denegación de un permiso dejó registro local. En otro checkout temporal se aprobó un diff real, se ejecutó la suite fija y se restauraron los bytes originales con aprobación separada. Las pruebas de seguridad incluyen la discrepancia de destinos, cambios previos y posteriores del usuario, rutas fuera del proyecto y permisos ausentes.

## Hardware

Qwen3 0.6B INT4 generó 21 tokens y la misma respuesta en las tres corridas. La primera NPU usó un directorio de caché nuevo y la segunda reutilizó ese directorio. CPU sigue siendo el dispositivo de conversación. La disponibilidad de un dispositivo distinto no activa por sí sola la selección.

| Dispositivo | Carga | Primer token | Generación | Total |
|---|---:|---:|---:|---:|
| CPU, cuatro hilos | 5,06 s | 5,45 s | 67,25 tokens/s | 10,83 s |
| NPU, caché nueva | 19,61 s | 1,78 s | 2,29 tokens/s | 30,47 s |
| NPU, repetir con la misma caché | 2,88 s | 1,77 s | 2,29 tokens/s | 13,38 s |

La opción NPU de segmentación sigue disponible para ISNet con caché y respaldo CPU. Las mediciones de mascarilla de Awakening II siguen siendo la evidencia física de ese recorrido. La GPU queda disponible para los motores de reconstrucción durante la conversación normal.

En una prueba física de propiedad de referencias se reservaron 64 MiB de un array residente y 64 MiB en el allocator CUDA. Con referencias vivas, la limpieza mantuvo 691,82 MiB RSS y 64 MiB CUDA asignados y reservados. Tras liberar ambos propietarios, el RSS bajó a 627,85 MiB y el allocator a 0 MiB. La medición corresponde a una carga sintética. La diferencia restante de RSS respecto al arranque incluye el contexto y las bibliotecas del proceso.

## True Avatar

Máximo rendimiento registró 5,32 GiB de RAM y 3.682 MiB de VRAM libre frente a mínimos de 8 GiB y 5.120 MiB. Las cuatro vistas sintéticas guardadas pasaron la validación de archivo. No se inició una reconstrucción nueva. Permanecen pendientes las capturas comparativas nuevas, la evaluación de identidad y anatomía, el rig y la importación del mismo candidato neuronal en Unity.

## Verificación y publicación

La suite completa pasó 240 pruebas en 133,642 s. Se verificaron el arranque real, la ruta Tk de denegación, la conservación exacta del diálogo del fundador y el ciclo de aplicación, prueba y restauración en un checkout descartable. `00f1079` registra la incorporación de Antigravity. Los cambios de esta entrega se publican en la rama independiente y quedan disponibles para la revisión de KIRIA.
