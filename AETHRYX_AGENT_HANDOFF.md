# Continuidad de AETHRYX Studio

## Checkpoint y tarea actual

- Rama de integración `codex/development`. Base `212e55f`. Checkpoint de recuperación de Studio `1f7f2bd`. El encabezado remoto validado se obtiene con `git log -1 fork/codex/development`.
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

## Errores conocidos, bloqueos y prioridades

- Se verificó el contacto párpado-globo en reposo y en poses combinadas de 8° de inclinación, 12° de giro, parpadeo y visema AA. Sigue pendiente la cavidad del cuerpo y un rango más amplio.
- La calibración automática puede pedir marcas manuales con siluetas recortadas o poses discordantes. Tres cuartos y detalles se usan como referencias auxiliares.
- La fusión generativa exige cierre, proporción, cero penetraciones defectuosas y comparación de silueta. Las dos inferencias nuevas de TripoSR quedaron rechazadas. Conserva la alternativa procedural.
- Blender 4.x o 5.x sigue sin detectarse. Unity 2022.3.22f1 está instalado y su licencia no se volvió a comprobar. Ollama no respondió en su endpoint local. Los accesos estructurados de KIRIA siguen disponibles.
- Siguiente prioridad. Ampliar la verificación ocular y extender anatomía de manos y pies, integración regional y la validación en un editor autorizado. Conserva entornos, recursos, hashes e historial.
- Bloque de continuidad de Studio y multivista validado con 134 pruebas aprobadas, cero fallidas y cero omitidas.
- Bloque de mirada y parpadeo validado con 135 pruebas aprobadas, cero fallidas y cero omitidas.
