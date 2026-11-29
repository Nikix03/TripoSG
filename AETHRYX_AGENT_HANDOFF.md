# Continuidad de AETHRYX Studio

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
