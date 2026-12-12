# AETHRYX · Genesis Ascension X

12 de diciembre de 2026 · `codex/genesis-ascension-x`

## Base y recuperación

El historial del fork se actualizó con Git y Schannel con verificación TLS. Se eligió Metamorphosis X3 (`76e7e8c`) como base por su validación física reproducible. Desciende de `codex/development` (`019dcb5`) y conserva el trabajo de KIRIA Awakening (`2e4f050`), Genesis Rebirth (`aa4ab04` en el fork), Unification II (`61fdb48`) y la recuperación de Sentinel. Se inspeccionaron también Singularity (`86b4ecd` remoto, `1307d54` local), Reincarnation (`5700d6e`) y Copilot Autonomous (`ed0f4da`). Se recuperó de Reincarnation la proyección de marcas sobre la superficie y el detalle por ancla independiente. La simulación de fusión de Copilot detectó seis conflictos en parches, runtime, diálogo, diagnósticos y pruebas de KIRIA. Se integró su aislamiento del entorno del worker sobre la implementación de permisos y selección CPU/NPU de X3. El worktree de Copilot, VS Code y demás worktrees se conservaron.

## Reconstrucción e identidad de Niki

Se reutilizaron la portadora experimental con UV, las vistas frontal, lateral y posterior conservadas, sus marcas revisadas y la envolvente facial Hunyuan a 256³ de X3. Las huellas de los GLB y las capturas se verificaron antes de proyectar siete marcas. Cuatro guiaron el ajuste y tres se reservaron para medirlo. Los rayos encontraron cuatro capas de profundidad en las siete marcas de la superficie neuronal y eligieron la primera superficie visible. La profundidad procede de cada GLB. Los perfiles de estudio son vistas renderizadas. Se compuso una comparación con la frontal privada original recuperada (`nikifinal.png`), con SHA-256 `0026b234217a54c25e5a37a875e5e9e3e41a8774af401ea47337ae7fefb61988`.

| Ensayo | Error máximo en controles | Desplazamiento residual máximo | Resultado |
| --- | ---: | ---: | --- |
| Similitud | 20,84 % | — | Referencia de comparación |
| Thin-plate spline global | 30,54 % | 356,81 % | Rechazado |
| Thin-plate spline con atenuación localizada | 29,64 % | 61,99 % | Rechazado |

Los porcentajes se normalizan por la diagonal de las anclas de destino. El ajuste localizado redujo un 82,6 % el desplazamiento máximo respecto del global. La relación entre longitudes de arista quedó en 0,51–1,93, frente al intervalo admitido de 0,60–1,60. Los controles independientes tampoco cumplieron el umbral de 2,5 %. Ambos ensayos conservaron las mallas originales y emitieron informes y capturas sin crear una variante GLB. La proyección más el ajuste global tardaron 16,47 s en CPU. Con las mismas anclas guardadas, dos procesos secuenciales tardaron 3,14 s (global) y 3,12 s (localizado), con picos residentes muestreados de 501 MiB y 504 MiB para el árbol de procesos. No se midió un pico de VRAM para este ajuste en CPU.

Se conservan los resultados físicos previos de CharacterGen, InstantMesh, TripoSG y TripoSR. CharacterGen recuperó colores generales, pero mostró oclusión ocular y fusión de dedos. InstantMesh aportó el atlas editable y el antecedente del cierre inferior. TripoSG y TripoSR aportaron controles de silueta y reconstrucción regional. El historial registra pérdidas de identidad y fusión de regiones que siguen abiertas. No hubo nueva inferencia geométrica esta sesión. Ojos, heterocromía, manos, pies, ropa, cabello, accesorios, retopología de identidad y transferencia de materiales siguen pendientes de aprobación anatómica.

## Unity y rig

Se inspeccionaron los manifiestos del proyecto original de validación en modo lectura. Declaran Unity 2022.3.22f1, SDK VRChat Base y Avatars 3.10.6, Poiyomi, AAO y VRCFury. Se preparó un proyecto aislado mínimo con el paquete AETHRYX y una copia del mismo GLB neuronal. Unity generó `GenesisStaticReview.prefab` con 987.482 triángulos y una malla estática. Otro proceso reabrió el prefab persistido y confirmó su geometría en 7,07 s. El primer verificador obtuvo la geometría y falló al consultar la ruta de una instancia de escena. Se corrigió comprobando el activo persistido. El nuevo método reproducible `TestStaticReview` completó la importación en 13,15 s con salida 0. La copia mínima usó el importador AETHRYX. Los ensayos del SDK sobre fixtures siguen documentados en X3.

La revisión facial sigue cerrando el acceso al rig del candidato neuronal completo. Quedan pendientes Humanoid, pesos, poses, ojos, parpadeo, visemas, expresiones, PhysBones, FBX y evaluación SDK del mismo candidato. Las comprobaciones históricas de fixtures conservan su alcance. El proyecto original y los servicios de VRChat se conservaron.

## Studio, KIRIA y hardware

Studio conserva OneClick, el visor, Neural Orchestra, la revisión anatómica y su puente de exportación. La comparación localizada nueva se expone por CLI para revisión experimental. La secuencia de aceptación completa del avatar, incluidos reanudación, edición regional y entrega a Unity, sigue pendiente.

El worker OpenVINO de KIRIA hereda una lista cerrada de variables de sistema, recibe rutas explícitas de modelo y caché y fija operación local sin telemetría de OpenVINO. Se conservan los permisos existentes para pruebas, parches y restauración. Una consulta física en CPU con el Qwen3 local INT4 y un estado de prueba devolvió la evidencia esperada, con 7,53 s de carga, 7,66 s al primer token, 66,02 tokens/s, 14 tokens y 15,41 s de proceso. La ruta NPU mantiene la prueba simulada de selección y caché. No se revalidó su rendimiento físico.

`nvidia-smi` detectó RTX 5070 con 12.227 MiB físicos y 10.586 MiB libres al inicio. La memoria es una instantánea global, no el pico de un ensayo. Los perfiles y pruebas físicas previas conservan el alcance de Foundation. Quedan pendientes comparación CPU/GPU/NPU, cuantización INT8/INT4 por motor, descarga de modelos, modo liviano y validación física de presupuestos de VRAM en hardware representativo. Distribución, instalación limpia y actualizaciones autenticadas conservan su aprobación separada. No se añadieron pesos, paquetes externos ni dependencias globales.

## Reproducción y evidencia

Desde la raíz del worktree con el entorno compartido:

```powershell
..\.venv\Scripts\python.exe -m scripts.review_projected_landmarks PORTADORA.glb NEURONAL.glb MARCAS.json REVISION
..\.venv\Scripts\python.exe -m scripts.review_hybrid_surface PORTADORA.glb NEURONAL.glb REVISION/anchors.json GLOBAL.json GLOBAL.glb
..\.venv\Scripts\python.exe -m scripts.review_hybrid_surface PORTADORA.glb NEURONAL.glb REVISION/anchors.json LOCAL.json LOCAL.glb --localized
..\.venv\Scripts\python.exe -m unittest discover -s tests
```

`MARCAS.json` vincula las capturas ortográficas, su huella SHA-256, el eje frontal y las marcas `fit` y `holdout`. El código de salida 1 del ajuste indica rechazo. Con el paquete local y `scripts/AethryxBridgeSmoke.cs` en `Assets/Editor` de una copia de Unity, usar `AETHRYX_UNITY_STATIC` con la ruta del GLB y `AETHRYX_UNITY_STATIC_TRIANGLES=987482`, y ejecutar `Unity.exe -batchmode -nographics -projectPath COPIA -executeMethod AethryxBridgeSmoke.TestStaticReview -logFile EDITOR.log`.

Los informes, capturas, comparación multivista, prefabs y registros están bajo `user_images/ascension-x-*/` del worktree padre. La envolvente neuronal utilizada tiene SHA-256 `2bc478bf46a779bcd59c5379addaa7db961836b102182e2d5d4ce2757447c94a`. Los datos privados y sus proyectos quedan fuera de Git.

La suite completa pasó 288 pruebas en 121,898 s. Las cuatro pruebas dirigidas de alineación pasaron y cubren ambas orientaciones de cámara, capas de profundidad y conservación de caras, UV y transformación de instancia en el control.

Cambios funcionales en `aethryx_modular_alignment.py`, `scripts/review_projected_landmarks.py`, `scripts/review_hybrid_surface.py`, `scripts/AethryxBridgeSmoke.cs`, `aethryx_kiria_local.py` y `tests/test_modular_alignment.py`. SHA del checkpoint funcional publicado y verificado con `git ls-remote` en el fork de Nikix03: `e90a9a8c31af36df5922724e5c28f9d72fc7d8f5`.
