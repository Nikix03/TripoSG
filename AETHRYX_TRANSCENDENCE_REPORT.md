# AETHRYX · Genesis Transcendence

12 de diciembre de 2026 · `codex/genesis-transcendence`

Base remota verificada `e4db74c46580a591862cfe684070184127fa6c94` de Genesis Singularity X. La ejecución se aisló en un worktree nuevo. Se conservaron las referencias privadas, los pesos, el proyecto original de Unity y las ramas anteriores.

## Runtime y motores

La RTX 5070 informó 12.227 MiB físicos y 10.486 MiB libres al inicio. Había 17.663 MiB de RAM disponible y 149 GiB libres en la unidad de trabajo. CharacterGen usó el perfil Máximo rendimiento del producto, con reserva obligatoria de 8 GiB de RAM y 512 MiB de VRAM en la admisión. El techo efectivo del asignador, en el intento admitido, fue 10.523 MiB. El primer arranque se aplazó en la segunda comprobación de RAM del worker. Se terminó una auditoría propia de geometría que había pasado de 12 GiB de RSS y se repitió con más memoria disponible. Se añadió un reintento automático acotado a una repetición con nueva admisión cuando el worker informa falta de memoria. Cada intento conserva su carpeta y las vistas ya validadas se reutilizan.

| Motor | Resultado de admisión |
| --- | --- |
| StdGEN | Código y ficha de pesos Apache-2.0. El entorno publicado fija Python 3.9, Torch 2.1/cu118, xFormers y torch-scatter. Blackwell requiere una ruta de Torch y extensiones comprobadas en este equipo. El checkpoint semántico y SAM externo quedan pendientes de esa prueba. |
| UniRig | Código MIT. La receta usa Python 3.11, spconv, extensiones PyG y un checkpoint separado. La combinación Windows/Blackwell y los términos exactos de sus pesos quedan pendientes. |
| Hunyuan3D 2.1 | Licencia comunitaria propia. Publica 10 GB de VRAM para forma, 21 GB para pintura y 29 GB para ambas. La pintura queda fuera del presupuesto físico local. La forma requiere portar la receta publicada Torch 2.5.1/cu124 a una combinación comprobada en Blackwell. |
| Pixal3D | La ruta multivista requiere cámaras, pesos específicos, TRELLIS.2 y NATTEN. El modo de VRAM reducida es una opción publicada. Su compatibilidad física aquí queda pendiente. |

[StdGEN](https://github.com/hyz317/StdGEN) · [Pesos StdGEN](https://huggingface.co/hyz317/StdGEN) · [Soporte Blackwell en PyTorch](https://pytorch.org/blog/pytorch-2-7/) · [UniRig](https://github.com/VAST-AI-Research/UniRig) · [Hunyuan3D 2.1](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1) · [Licencia Hunyuan](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE) · [Pixal3D](https://github.com/TencentARC/Pixal3D)

El lanzador de Windows enumeró Python 3.10 y el sistema tiene el toolkit CUDA 12.8. Los ensayos de StdGEN y UniRig quedan aplazados hasta preparar los ABI nativos y verificar los checkpoints correspondientes.

Se ejecutó ISNet sobre la referencia original de Niki en CPU ONNX e Intel AI Boost. La sesión caliente pasó de una mediana de 1,304 s en CPU a 0,149 s en NPU, con IoU de máscara 0,99995 y MAE de scores de 0,000054. La NPU compiló en 10,11 s y el proceso de prueba completo tardó 74,96 s bajo carga concurrente. La ventaja física corresponde a inferencias repetidas. CharacterGen mantuvo ISNet CPU en esta ejecución.

## Reconstrucción multivista de Niki

CharacterGen generó cuatro vistas sintéticas nuevas a 512 × 768 desde la referencia original SHA-256 `0026b234217a54c25e5a37a875e5e9e3e41a8774af401ea47337ae7fefb61988`. Se usaron semilla 617, 48 pasos, guía 5 e inferencia FP16. Las vistas conservaron huellas independientes. La síntesis tardó 613,58 s dentro del worker y 912,77 s de etapa con admisión, arranque y registro. El pico reportado fue de 2.809 MiB CUDA asignados, 3.294 MiB reservados y 9.512 MiB RSS.

La comparación mostró que el generador intercambió la espalda y el perfil izquierdo. Se detuvo el primer intento 3D antes de inferencia y se conservaron las vistas intactas. Se copiaron con el orden de índices `0, 2, 1, 3` para las funciones derecha, espalda, izquierda y frente. El reintento produjo 149.084 triángulos con atlas UV y albedo, 25 componentes por conectividad tras soldar costuras y 143.216 triángulos en el componente dominante. La auditoría de la malla soldada midió cero bordes abiertos y cero aristas no manifold. El GLB de revisión tiene SHA-256 `25191404a1db380bec6b11c76e6ee6bb187be2adc2acabbb025c59f9763d402a`. El worker 3D tardó 90,34 s, incluidos 33,80 s de despliegue UV, con 3.813 MiB asignados, 4.448 MiB reservados y 3.699 MiB RSS. El intento validado completo tardó 101,06 s.

El render de la nueva malla conserva mejor parte del contraste entre prendas y botas, pero deja huecos visibles en la silueta del cabello posterior. La cara continúa borrosa y la heterocromía original queda sin validar. Persisten regiones fusionadas. Se incorporó a Studio una revisión visual de los roles de las cuatro vistas sintéticas antes de ejecutar 3D. El orden confirmado se copia a un directorio aparte y se guarda con las huellas. La revisión funciona sobre etapas recuperadas de la cola. El ensayo de interfaz reprodujo `0, 2, 1, 3` con las capturas físicas.

## Auditoría anatómica multivista

Se añadieron triangulación ortográfica, error de reproyección y distancia a la superficie con cámaras verificadas por huella. Dos cámaras separadas permiten medir profundidad. Cámaras colineales se rechazan. Se midieron cuatro marcas sobre los renders frontal y lateral de la envolvente Hunyuan de Niki. La punta nasal pasó la revisión interna con un máximo de 2,37 px. El labio inferior, el mentón y el surco mentolabial superaron el margen de 6 px. El surco alcanzó 6,55 px y quedó a 0,617 % de la diagonal de la superficie, por encima del margen de 0,5 %. Son observaciones aproximadas de dos capturas del mismo GLB. La identidad exige una vista lateral independiente de origen. Los nuevos puntos quedaron fuera del ajuste de Singularity X y el límite histórico del 2,5 % permanece vigente. ARAP, correspondencia corporal densa y reconstrucción paramétrica localizada quedan pendientes de correspondencias aceptadas.

## Cierre localizado de topología

Se localizaron dos bucles de 102 y 4 bordes a la misma coordenada Y inferior. Se cerraron exclusivamente las fronteras del corte de extracción en las variantes Hunyuan de 70.000 y 100.000. Se exigieron caras y vértices de origen intactos, conservación de la matriz de instancia, caras de parche en el plano, orientación consistente, cero bordes abiertos, cero aristas no manifold y cero caras auto-intersectadas tras reabrir el GLB.

| Variante | Caras antes | Caras después | Bordes abiertos |
| --- | ---: | ---: | ---: |
| Hunyuan 70k | 70.000 | 70.102 | 106 → 0 |
| Hunyuan 100k | 100.000 | 100.102 | 106 → 0 |

Studio expone el cierre en **Neural Orchestra → Cerrar corte de una malla neuronal…** y abre la copia en el visor. La ruta requiere una superficie sin texturas, con fronteras coplanares en el corte inferior. Los nuevos discos son reparación geométrica. La retopología para deformación, sus bucles anatómicos, UV, textura y materiales propios del rostro siguen pendientes.

En la comparación a cámara fija, la variante de 70.102 y su fuente de 70.000 tuvieron IoU 1,000 en frente, perfil y espalda. El error RGB medio máximo entre vistas fue 0,009 sobre 255.

## Rig corporal neuronal de investigación

Se seleccionó el componente dominante de la reconstrucción CharacterGen previa y se conservó su primitiva UV. Para interpretar el frente verificado en −Z, la copia se giró 180° sobre Y. La capa experimental conservó la geometría neuronal y generó 53 articulaciones con pesos normalizados en 14,52 s, excluyendo 19 nodos topológicos secundarios. El componente tiene 198.956 caras. El ensayo usa AutoRig Genesis, con un segundo cálculo de pesos orientados a dedos, y no agrega ojos de plantilla ni expresiones. El GLB de investigación lleva un marcador persistente que impide empaquetarlo como entrega.

| Pose | Pico de desplazamiento respecto de la altura | Cambio de arista P95 |
| --- | ---: | ---: |
| Brazo izquierdo a 30° | 20,13 % | 16,57 % |
| Rodilla derecha a 25° | 14,91 % | 7,09 % |
| Índice izquierdo a 20° | Aproximadamente cero en ambos perfiles | Aproximadamente cero |

Este control identifica respuesta corporal y fallo de articulación individual. Las capturas de la pose muestran arrastre del cabello y el vestido fusionados al elevar el brazo. El rig neuronal aprobado, ojos, parpadeo, visemas, PhysBones y optimización de exportación siguen pendientes.

El componente de 143.216 caras de la nueva semilla también se riggeó con AutoRig Genesis. Sobre la altura de la malla, el brazo desplazó un máximo de 24,17 %, la rodilla 14,06 % y la pose de índice 5,10 %. El perfil de pesos orientado a dedos alcanzó 5,19 %. Ambos perfiles movieron 760 vértices en esa pose. El ensayo de rodilla registró dos aristas con compresión extrema. La respuesta al hueso del índice requiere corroborar su localización anatómica y no permite aprobar la mano. La primera exportación detectó normales nulas al serializar. La segunda omitió ese canal en la copia de investigación para permitir su recálculo en Unity. SHA-256 del rig de la nueva semilla `c57abd25bf734b616209389d310ac93f688ad447cda0de93bef6d93a3371a61c`.

Unity 2022.3.22f1 importó el mismo GLB y creó `GenesisAvatar.prefab`. El Animator validó Humanoid y la prueba de brazo midió 0,2023 unidades de desplazamiento. La API instalada de VRChat 3.10.6 midió 198.956 triángulos, un skinned renderer, un material, 12 MB de texturas, 53 huesos, cero visemas y cero PhysBones. El SDK clasificó **Very Poor** en PC y móvil por `PolyCount`. La primera importación registró errores de rutas largas para recursos auxiliares de Poiyomi y del SDK. Al reabrir la copia aislada por una ruta corta, se generó `GenesisPoiyomi.prefab` y se comprobó que el shader conservó el mismo albedo de 1.024 × 1.024. El Avatar Descriptor rechazó la copia por falta de los 15 visemas.

Se ensayó la reducción del cuerpo dominante por separado con colapso de aristas y atlas. Las copias de 100.000 y 70.000 conservaron el atlas y los conteos topológicos de la fuente. El P95 de cobertura de vértices fue 0,285 % y 0,340 % de la diagonal. La comprobación posterior en geometría soldada midió 34 y 25 caras auto-intersectadas, respectivamente, frente a cero en la fuente. Ambas propuestas quedaron rechazadas para el rig de entrega.

## KIRIA

Se descargó y verificó en una ruta aislada Qwen3 1.7B INT4 de OpenVINO, revisión `6f32d81e9deebeca30bb5490a7176cf4fa8c79e3`, Apache-2.0. El peso principal ocupa 1.181.738.708 bytes. La descarga tuvo reinicios de conexión. Se recuperaron los archivos con el mismo origen y se verificaron los tamaños y las huellas LFS publicadas cuando estaban disponibles. El selector **Ligero / Técnico** aparece cuando se configura `AETHRYX_KIRIA_TECH_MODEL` con la carpeta verificada. El worker valida las huellas de los archivos IR antes de habilitar el perfil técnico y requiere 6 GiB de RAM disponible. Conserva el perfil ligero por defecto y los permisos existentes.

La prueba física en CPU comparó los dos perfiles con un informe de ICP de 20,91 % y límite de 2,5 %. El ligero repitió las cifras sin resolver el veredicto. El técnico citó ambas cifras, pero aprobó erróneamente el registro. El resultado de aceptación que presenta Studio para la herramienta anatómica procede del diagnóstico determinista. El ensayo único midió 73,14 y 35,63 tokens/s para ligero y técnico, respectivamente. El tiempo de pared del ligero estuvo afectado por la concurrencia del equipo. Sobre una consulta no se establece una mejora general de calidad. [Modelo y licencia](https://huggingface.co/OpenVINO/Qwen3-1.7B-int4-ov)

La variante Qwen2.5-Coder 3B publica Qwen Research License. Su distribución para AETHRYX requiere una evaluación separada. Qwen3 4B INT4 publica una ficha Apache-2.0 con 2,29 GB de artefactos. Se descargó y verificó en una carpeta aislada. La primera consulta CPU excedió el límite de 90 s del worker y se terminó su proceso. [Licencia Qwen Coder 3B](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct/blob/main/LICENSE) · [Qwen3 4B INT4](https://huggingface.co/OpenVINO/Qwen3-4B-int4-ov/tree/main)

## Reproducción y evidencia

```powershell
..\.venv\Scripts\python.exe -m scripts.review_multiview_landmarks SUPERFICIE.glb OBSERVACIONES.json INFORME.json
..\.venv\Scripts\python.exe -m scripts.repair_neural_floor SUPERFICIE.glb SUPERFICIE-CERRADA.glb
..\.venv\Scripts\python.exe -m scripts.retopology_atlas CUERPO-ATLAS.glb REVISION 70000
..\.venv\Scripts\python.exe -m scripts.review_neural_rig CUERPO.glb RIG-INVESTIGACION.glb --body-node component-001 --front-z -1
..\.venv\Scripts\python.exe -m unittest discover -s tests
```

El GLB articulado de investigación tiene SHA-256 `ddd10e02808ca401ad1f9b12bbf45f139845f9e1ab6b3e4403d6c251544e2845`. Para repetir la prueba aislada de Unity, usar `AethryxBridgeSmoke.TestGeneratedAvatar` con la ruta en `AETHRYX_UNITY_FIXTURE` y `AETHRYX_UNITY_RESEARCH_SDK=1` para añadir la consulta al SDK. Los GLB, las comparaciones, los logs, pesos y prefabs se conservan localmente bajo `user_images/transcendence-20261212` del worktree padre. La aprobación de distribución sigue separada.
