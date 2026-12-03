# AETHRYX — Genesis Evolution I

- Fecha de investigación: 3 de diciembre de 2026
- Rama verificada: `kiria/genesis-rebirth`
Checkpoint verificado: `a36635157ad6b495f9d882896efdcae5feae6820`

## Decisión ejecutiva

**Candidato de prueba artística recomendado: CharacterGen, etapa 3D con cuatro vistas reales de Niki.** Es la opción encontrada con mayor correspondencia con el objetivo: su investigación y conjunto de entrenamiento se centran en personajes anime, su etapa de reconstrucción 3D recibe cuatro vistas y genera una malla con apariencia/textura. No está demostrado que supere a TripoSG en Niki; solo una comparación local, con aprobación artística del fundador, puede demostrarlo.

La recomendación artística sigue siendo **condicional**: todavía no hay una inferencia ni evidencia visual que demuestre superioridad en Niki. El preflight nativo se completó en un runtime aislado tras autorización específica para instalar la toolchain y las bibliotecas CUDA faltantes. `nvdiffrast` conserva una licencia de investigación/evaluación no comercial; la prueba actual es privada y no comercial. No distribuir ni integrar comercialmente esa dependencia sin autorización escrita o una solución licenciada.

**Alternativa de compatibilidad: Hunyuan3D-2mv.** Acepta vistas front/back/left/right, declara Windows y su documentación estima 6 GB de VRAM para generación de forma. Es más fácil de alinear con el hardware, pero está enfocado en activos 3D generales, no específicamente en personajes anime, y su licencia comunitaria tiene exclusiones territoriales y condiciones que requieren aprobación legal para distribución.

**No se eligió Hunyuan3D-2mini como candidato multivista:** el checkpoint publicado es de imagen individual. Puede servir como referencia de menor tamaño, pero no cumple la prueba principal de vistas reales.

## Estado de la auditoría

- Durante la fase de investigación Genesis Evolution I solo se consultaron páginas, código y metadatos públicos. La preparación de Genesis Awakening está registrada abajo.
- La rama y el checkpoint indicados arriba están activos. Se conservaron los cambios locales preexistentes en `character_sheet_dialog.py` y `.vscode/`.
- No se generaron resultados sintéticos ni se ejecutaron motores alternativos. No hay evidencia física que demuestre superioridad artística de CharacterGen o Hunyuan sobre TripoSR/TripoSG.
- La comparación local de TripoSR/TripoSG y la decisión de detener la optimización TripoSG están registradas en [AETHRYX_STATUS.md](./AETHRYX_STATUS.md).

## Comparación técnica y de licencias

| Motor | Ajuste artístico y entrada | Windows / recursos | Licencia y distribución | Dictamen |
|---|---|---|---|---|
| **CharacterGen 3D Stage** | Reconstrucción de personajes anime desde exactamente cuatro vistas etiquetadas: back, front, right, left. La webui usa matrices de cámara fijas. Genera GLB/OBJ y admite proyección de textura desde las vistas. La etapa 2D opcional genera cuatro vistas a partir de una imagen individual. | El README indica Python 3.9, pero no confirma Windows. La inferencia carga el sistema en CUDA (`.to("cuda")`); no encontré offloading de CPU en la webui. No publica requisito de VRAM/RAM. `nvdiffrast` requiere extensión CUDA; `nvcc` y `cl` no aparecen en el PATH de este equipo y Python 3.9 no está instalado. Riesgo alto de preparación en Windows/RTX 5070. | El código y la tarjeta del modelo declaran Apache-2.0. `nvdiffrast`, dependencia importada por `refine.py`, tiene Nvidia Source Code License con limitación de uso a investigación/evaluación no comercial. La licencia de cada dependencia debe revisarse por separado. | Mayor probabilidad temática para anime; avanzar solo tras revisión legal y prueba aislada de compatibilidad. |
| **Hunyuan3D-2mv** | Forma multivista de 1–4 imágenes; la API de modelo muestra front/left/back y la webui oficial ofrece front/back/left/right. No está especializada en anime. El paso de forma no crea por sí solo texturas; la pintura es otro modelo. | La documentación oficial declara Windows y alrededor de 6 GB VRAM para forma. La tubería incluye `enable_model_cpu_offload`, pero la webui oficial no lo activa para el modelo de forma; `--low_vram_mode` lo activa para textura y después vacía caché. Un adaptador propio tendría que probar el offload de forma. 12 GB totales son plausibles; el muestreo actual dejó solo 5.962 MiB libres. | Licencia comunitaria propia, no una licencia permisiva estándar. Excluye UE, Reino Unido y Corea del Sur; restringe el uso fuera del territorio definido, impone reglas de uso/distribución y exige licencia adicional al superar un millón de usuarios activos mensuales, entre otras condiciones. | Mejor respaldo técnico multivista; uso y eventual distribución dependen de jurisdicción y autorización legal. |
| **Hunyuan3D-2mini** | Modelo de forma 0,6B para imagen individual. No resuelve la entrada de cuatro vistas reales. | Menor checkpoint y misma familia de código Windows; la documentación general estima 6 GB VRAM para generación de forma. Offloading de forma requiere validación propia. | Comparte la licencia comunitaria territorial de Hunyuan3D-2. | Referencia de memoria monovista, no candidato principal. |
| TripoSG / TripoSR | Bases locales monovista ya ensayadas. | RTX 5070 utilizada en las pruebas anteriores. | Revisar distribución antes de empaquetar. | Conservar como baselines experimentales; no volver a optimizar TripoSG. |
| TRELLIS / TRELLIS.2 | Alternativas de reconstrucción; no se encontró evidencia suficiente de especialización anime superior a CharacterGen. | La investigación previa registrada indica Linux y 16 GB VRAM para TRELLIS; Linux y 24 GB para TRELLIS.2. No encajan con el equipo Windows/12 GB. | Verificar licencias de cada revisión antes de cualquier prueba. | No priorizar para este hardware. |

### Tamaños de pesos visibles en las revisiones consultadas

Los valores son tamaños de archivos de pesos publicados, en GB decimales; no incluyen el entorno Python, cachés ni resultados.

- **CharacterGen, solo reconstrucción 3D:** `lrm.ckpt` (4,361,032,966 bytes) y base (346,392,713 bytes), aproximadamente **4.71 GB / 4.38 GiB**. Es el subconjunto requerido si se dispone de cuatro vistas Niki confirmadas.
- **CharacterGen, etapa 2D adicional:** aproximadamente **9.47 GB** de pesos visibles. Un flujo completo de una imagen individual requiere aproximadamente **14.18 GB** entre ambas etapas.
- **Hunyuan3D-2mv:** un solo `model.fp16.safetensors` de aproximadamente 4.93 GB, más el VAE de forma publicado aparte (0.43 GB): aproximadamente **5.36 GB / 4.99 GiB** para esa selección. Evitar bajar las variantes `.ckpt`, `fast` y `turbo` no elegidas.
- **Hunyuan3D-2mini:** pesos de forma y VAE seleccionados, aproximadamente **4.25 GB / 3.96 GiB**.

El tamaño en disco no predice el pico de VRAM. CharacterGen no publica una cifra fiable de memoria para la etapa 3D. Como presupuesto de planificación, no como requisito del fabricante, reservar **al menos 8 GiB libres de VRAM** antes de probarla y detener el ensayo ante OOM; la memoria del modelo y las activaciones pueden exceder el tamaño del checkpoint. Para cualquier motor, planificar hasta **16 GiB de RAM libre** durante la prueba y registrar el pico real. Hunyuan publica una estimación de aproximadamente 6 GB de VRAM para generación de forma, no una medición específica de 2mv en la RTX 5070.

## Equipo observado localmente

- Windows 11 Pro x64, build 26300.
- Intel Core Ultra 7 265KF; 31.63 GiB de RAM total, 13.46 GiB libres en la lectura.
- RTX 5070, 12,227 MiB; controlador 621.40; capacidad CUDA 12.0. En la lectura había 5,962 MiB libres.
- Entorno funcional: Python 3.10.11, PyTorch 2.11.0+cu128, CUDA runtime 12.8; una prueba local confirmó CUDA disponible en la RTX 5070.
- No aparece Python 3.9, `nvcc` ni `cl` en los comandos disponibles. Esto bloquea la afirmación de que CharacterGen/nvdiffrast compilan hoy en este equipo.
- Unidad E: 205.25 GiB libres. Es espacio suficiente para una prueba aislada de cualquiera de los subconjuntos descritos, pero no autoriza descargarlo.

Son instantáneas de la máquina, no garantías de capacidad durante la inferencia. Cerrar Unity y otros procesos gráficos antes de cualquier prueba y tomar nuevas lecturas.

## Entrada multivista y reutilización del analizador

La base existente que debe reutilizarse es [character_sheet.py](./character_sheet.py), [character_sheet_dialog.py](./character_sheet_dialog.py), [aethryx_engines.py](./aethryx_engines.py) y [aethryx_reference.py](./aethryx_reference.py).

Hallazgos del código actual:

- El editor permite recortes, etiqueta vistas y conserva confirmación/procedencia. `analyze_reference_image` no pretende inferir por sí solo vistas laterales o posteriores.
- `classify_reference_set` clasifica por nombres de archivo. El esquema corporal actualmente trata `front`, `side` y `back` como calibrados; `left_profile` y `right_profile` quedan en referencias de revisión, no como dos vistas corporales completas intercambiables.
- `missing_reference_views` solicita front/side/back/tres cuartos. No verifica todavía un conjunto front/back/left/right requerido por CharacterGen.
- `export_confirmed_panels` ya puede crear recortes separados a partir de regiones confirmadas. La separación automática completa de una hoja no está demostrada; mantener revisión/corrección humana antes de inferencia.

Diseño propuesto, compatible con proyectos `.aeth` previos:

1. Añadir una capa de entrada no destructiva: imagen individual, archivos etiquetados por vista o hoja. Nunca enviar la hoja completa como si fuera una vista.
2. Reutilizar el editor y guardar cada recorte en una copia, con su hash de fuente y caja normalizada.
3. Preservar campos explícitos de vista (`front`, `back`, `left`, `right`), `origin` (`user_image`, `sheet_crop`, `ai_inferred`), `confirmed`, confianza y metadatos de pose/cámara. No convertir una vista lateral ambigua en izquierda o derecha por heurística.
4. Mostrar vistas inferidas por IA en un grupo visual distinto y solicitar revisión/aceptación; jamás contarlas como referencias aportadas por el usuario.
5. Si faltan ángulos, CharacterGen 2D puede proponerlos desde una imagen si se aprueba su descarga. Cada salida se marca `ai_inferred`; se conserva la referencia fuente y el usuario revisa antes de usarlas.
6. El adaptador CharacterGen debe enviar cuatro imágenes en el orden de su API y con las cámaras calibradas esperadas. Hunyuan debe recibir un mapa con claves de vistas, no un panel compuesto.

`aethryx_engines.py` ya expone un catálogo de capacidades, pero no hay adaptadores intercambiables implementados para estos candidatos. Extenderlo después de la prueba con un contrato común de solicitud/resultados, capacidades de entradas, estado de disponibilidad, hashes/model revision, parámetros, GLB de salida y telemetría. Mantener TripoSR/TripoSG como opciones experimentales; OneClick y el puente Unity seguirán consumiendo el contrato existente y no se reemplazarán durante esta operación.

## Procedimiento de prueba propuesto (pendiente de autorización)

**A. Aprobaciones y preflight**

- Kiria y el fundador confirman candidato, jurisdicción/licencia, referencias de Niki autorizadas y alcance de evaluación. No distribuir pesos ni resultados antes de la revisión de licencia.
- Inventariar referencias existentes. Si hay cuatro paneles reales, confirmarlos manualmente y probar CharacterGen 3D Stage únicamente (4.71 GB de pesos). Si solo existe una imagen, solicitar aprobación separada para el pipeline 2D+3D (14.18 GB), pues las vistas faltantes serán inferidas por IA.
- Definir de antemano una carpeta nueva e ignorada para runtime y checkpoints. No reutilizar ni alterar `.venv`, `models`, `pretrained_weights`, proyectos `.aeth` ni recursos del usuario.
- Para CharacterGen, resolver primero el entorno: Python compatible con Blackwell, PyTorch/CUDA, herramientas MSVC/CUDA para nvdiffrast y restricciones de licencia. Detenerse si no se puede mantener el entorno aislado o si hay incompatibilidad; no instalar toolchains automáticamente.

**B. Reproducción**

- Guardar hashes de cada referencia/crop y el commit exacto del código y de los modelos.
- Usar Niki y las mismas referencias en las baselines locales TripoSR/TripoSG y el nuevo motor. Sin plantillas ni sustitución procedural. Componer alfa sobre un fondo controlado igual para todos.
- Exportar cada candidato como GLB independiente. No modificar la fuente; no declarar un GLB articulado ni listo para VRChat sin rigging y pruebas separadas.
- Registrar tiempos, RAM inicial/pico/final, VRAM global antes/durante/después y advertencia de que `nvidia-smi` no atribuye la memoria a este proceso, resolución, pasos/seed, topología, materiales, UV y limitaciones.

**C. Comparación artística**

- Renderizar frontal, posterior, lateral izquierda, lateral derecha, tres cuartos, rostro, cabello, manos, vestuario y accesorios con cámaras/iluminación constantes.
- Mostrar la procedencia debajo de cada imagen: vista real del usuario, recorte de hoja o vista inferida por IA.
- Revisión ciega del fundador por identidad facial, cabello, anatomía, vestuario, accesorios y consistencia multivista. IoU de silueta será auxiliar, no criterio artístico único.
- Si no mejora de forma clara la identidad y no conserva los elementos relevantes, detener el candidato y conservar resultados como evidencia. No continuar afinando parámetros indefinidamente.

**D. Reversión**

- Cerrar solo el worker del ensayo. Mantener GLB, hashes e informes autorizados para revisión.
- Eliminar únicamente el entorno/checkpoints exactos de la prueba, y solo con autorización; no borrar directorios comunes ni alterar instalaciones del usuario. La reversión no toca OneClick, Unity, la fuente Niki ni cambios preexistentes.

## Preparación física autorizada — 3 de diciembre de 2026

- Se clonó el repositorio oficial en `external/charactergen-experiment/source`, commit `f329a835dbd5003060a5653eafd83d4d8868b043`; se conserva su archivo `LICENSE`. El árbol `external/` está ignorado por Git.
- Se creó `external/charactergen-experiment/runtime`, un entorno aislado con Python 3.10.11. El README recomienda Python 3.9; se eligió 3.10 para probar una rueda Windows disponible de xFormers. La desviación sigue siendo experimental.
- Dependencias instaladas solo en ese entorno: PyTorch 2.7.0+cu128, torchvision 0.22.0+cu128, xFormers 0.0.30, Diffusers 0.24.0, Transformers 4.44.2, Hugging Face Hub 0.25.2, Gradio 4.44.1 y `typeguard` 2.13.3 (no listado, requerido al importar la configuración 3D). `pip check` termina sin conflictos.
- PyTorch reconoce físicamente la RTX 5070 (capacidad 12.0, `sm_120`, CUDA 12.8). Una operación mínima de atención xFormers en FP16 terminó con valores finitos. Medición del smoke test, no de inferencia: proceso 525.5–642.7 MiB RAM; anfitrión 31.63 GiB total y 12.85 GiB disponibles; GPU 12,200 MiB total, 11,035 MiB libres antes y 11,031 después; pico PyTorch 0.13 MiB asignados/2 MiB reservados. xFormers avisa que Triton no está disponible, pero la operación probada sí funcionó.
- Los imports de modelos 2D y módulos base 3D, y la construcción del componente `gr.Image`, pasan. La primera resolución sin fijar versiones instaló Hugging Face Hub 2.5.0, incompatible con Diffusers 0.24.0 (`hf_cache_home` ausente); se corrigió con las versiones fijadas arriba. La primera importación de Transformers migró su caché compartida con 0 elementos; las verificaciones siguientes apuntaron `HF_HOME` al directorio aislado.
- La referencia está confirmada en `E:\Descargas\TEST\nikifinal.png`; se copió sin modificar a `external/charactergen-experiment/inputs/nikifinal.png`. SHA-256 de ambas: `0026B234217A54C25E5A37A875E5E9E3E41A8774AF401EA47337AE7FEFB61988`.
- Tras autorización se instalaron MSVC 19.44.35229, Windows SDK 10.0.26100.0 y CUDA Toolkit 12.8.61, incluyendo NVCC/cudart y los componentes de desarrollo/runtime cuSPARSE, cuBLAS y cuSOLVER. El driver permaneció en 621.40; se comprobó que la cabecera y biblioteca cuSPARSE y el driver NVIDIA High Definition Audio 1.4.6.6 seguían presentes tras la instalación.
- El primer fallo de Ninja se debió a sobrescribir el `PATH` inicializado por `VsDevCmd`; se corrigió usando expansión retardada. Después, MSVC señaló cabeceras CUDA ausentes (`cusparse.h`, luego `cublas_v2.h`); al instalar los componentes autorizados, `nvdiffrast 0.4.0` compiló e instaló en el runtime aislado. `pip check` quedó limpio y pasan los imports de `3D_Stage/refine.py` y `3D_Stage/lrm/utils/rasterize.py`.
- Prueba física de rasterización, no inferencia: triángulo CUDA de 32 × 32, 338 píxeles cubiertos en la RTX 5070 (`sm_120`); pico PyTorch de 0.04 MiB asignados. VRAM global: 12,227 MiB total; 10,223 MiB libres antes y 10,214 MiB después; el controlador siguió en 621.40. La memoria RAM del proceso no se midió en esta prueba.
- Ya existe el recurso local `models/anime/isnetis.onnx` (176,069,933 bytes; SHA-256 `F15622D853E8260172812B657053460E20806F04B9E05147D49AF7BED31A6E99`), documentado en el proyecto como ISNet ONNX Apache-2.0. Se conservó intacto. La webui oficial, sin embargo, llama a `hf_hub_download("skytnt/anime-seg", "isnetis.onnx")` y no selecciona automáticamente ese archivo local; validar hash/procedencia o usar una ruta local controlada antes de evitar una descarga redundante.
- No se iniciaron las webuis, no se descargaron checkpoints CharacterGen ni se ejecutó el segmentador. Además de los ~14.18 GB estimados para los archivos CharacterGen 2D+3D, la configuración 2D referencia el modelo externo `stabilityai/stable-diffusion-2-1`, que no está en la caché aislada. Hugging Face devuelve `401 Unauthorized` al consultar el modelo; se requiere acceso autenticado y aceptación de sus condiciones. No se usaron ni solicitaron credenciales, así que el tamaño y licencia exactos siguen pendientes de verificación. No hubo GLB ni comparación artística.

## Estado de modelos, licencia y ejecución

Los pesos de CharacterGen siguen sin descargarse. La revisión pública fijada `5b733f0e90d9fe51a126c8462ea33d49ae3bdabe` declara Apache-2.0, pero la red local a Hugging Face se restableció y produjo `ConnectionError`/`ReadTimeoutError`. El primer `snapshot_download` devolvió engañosamente el directorio fuente existente tras el timeout; se verificaron ausentes los tres pesos de la etapa 2D, el encoder, `3D_Stage/models/lrm.ckpt` y el modelo base DINOv2. No contar esa operación como descarga. El runtime aislado tampoco dispone de token (`LocalTokenNotFoundError`); no se inspeccionó ni imprimió ningún secreto. La API del modelo `stabilityai/stable-diffusion-2-1` había respondido `401 Unauthorized`; el tamaño y licencia exactos siguen pendientes de una consulta autenticada. La referencia disponible es una sola imagen completa, no cuatro vistas reales, por lo que requiere la etapa 2D y el modelo base Stable Diffusion. No lanzar las webuis hasta tener los archivos verificados: el código upstream consulta `list_repo_files` en `main` al importar, sin fijar esa revisión. El segmentador local de AETHRYX tiene hash ya verificado contra `skytnt/anime-seg`, pero el código upstream pide descargarlo; usar una ruta local explícita antes de evitar la copia redundante. No se ejecutó inferencia ni se generó GLB. Registrar hashes, RAM/VRAM y tiempos durante una futura prueba. No se ha probado CPU offloading. El resultado actual solo demuestra que la extensión de rasterización compila, importa y ejecuta una operación CUDA elemental; no demuestra que la inferencia CharacterGen funcione o supere TripoSR/TripoSG. Esta evaluación no es asesoría legal ni aprobación de distribución.

## Fuentes primarias

- [CharacterGen — repositorio](https://github.com/zjp-shadow/CharacterGen), [README](https://raw.githubusercontent.com/zjp-shadow/CharacterGen/main/README.md), [licencia del código](https://raw.githubusercontent.com/zjp-shadow/CharacterGen/main/LICENSE), [checkpoint y metadatos](https://huggingface.co/zjpshadow/CharacterGen).
- [CharacterGen — artículo](https://arxiv.org/abs/2402.17214), [sitio del proyecto](https://charactergen.github.io/).
- [nvdiffrast — README y licencia](https://github.com/NVlabs/nvdiffrast), [licencia NVIDIA](https://raw.githubusercontent.com/NVlabs/nvdiffrast/main/LICENSE.txt).
- [Hunyuan3D-2 — repositorio y documentación](https://github.com/Tencent-Hunyuan/Hunyuan3D-2), [2mv model card](https://huggingface.co/tencent/Hunyuan3D-2mv), [2mini model card](https://huggingface.co/tencent/Hunyuan3D-2mini), [licencia comunitaria](https://huggingface.co/tencent/Hunyuan3D-2/blob/main/LICENSE.txt), [informe técnico](https://arxiv.org/abs/2501.12202).
- Las cifras de pesos provienen de los metadatos públicos de archivos: [CharacterGen model API](https://huggingface.co/api/models/zjpshadow/CharacterGen?blobs=true), [Hunyuan3D-2mv model API](https://huggingface.co/api/models/tencent/Hunyuan3D-2mv?blobs=true), [Hunyuan3D-2mini model API](https://huggingface.co/api/models/tencent/Hunyuan3D-2mini?blobs=true) y [VAE Hunyuan](https://huggingface.co/api/models/tencent/Hunyuan3D-2/tree/main/hunyuan3d-vae-v2-0?recursive=true).
