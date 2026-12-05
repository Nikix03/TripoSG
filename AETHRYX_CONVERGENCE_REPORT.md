# AETHRYX · Genesis Convergence

5 de diciembre de 2026. Continuidad en `kiria/genesis-rebirth` desde `6d041fd`. Se conservaron el trabajo del fundador y las ramas de otros agentes. Perfection aporta evidencia histórica sobre mechones y rig de plantillas. Sus resultados se mantienen con su propio alcance. [Unification](AETHRYX_UNIFICATION_REPORT.md) · [Overdrive](AETHRYX_OVERNIGHT_REPORT.md) · [Master Roadmap](AETHRYX_MASTER_ROADMAP.md)

## Qué muestran las seis etapas

| Etapa | Evidencia física en Niki |
|---|---|
| Referencia | Ilustración de tres cuartos con heterocromía magenta/cian, cabello por capas, detalles de joyería y una mano cercana al rostro. El perfil opuesto y la espalda permanecen ocluidos. |
| Segmentación | Conserva la heterocromía y gran parte de la información del rostro, dedos visibles y vestuario. Quedó parte del reflejo bajo las botas. La máscara no explica por sí sola la pérdida posterior de identidad. |
| Síntesis multivista | Cambian la forma facial y el color de los iris. La pose A reorganiza brazos, prendas y accesorios. El cabello se vuelve más recto y estilizado. Ciertos extremos llegan al borde del encuadre. |
| Reconstrucción nativa | Se difuminan más la cara, los dedos y la joyería. La textura conserva la paleta, pero cabello y ropa se unen en zonas de la malla. |
| GLB suavizado | Conserva los defectos de identidad y registra 85 componentes por posición frente a 34 en el derivado del OBJ. Su componente mayor está abierto. |
| Copia OneClick | Mantiene cara, textura y silueta de la reconstrucción nativa después de orientar el derivado a +Z. El control de entrega detuvo el intento antes de que se escribiera un rig. |

[Lámina reproducible de las seis etapas](external/genesis-convergence/stage-comparison.png) · [Comparativa multivista de síntesis](external/charactergen-experiment/outputs/first-life-02/four-view-review.png) · [Captura OneClick](external/genesis-convergence/oneclick.png)

## Implementado

- **Vision.** El worker privado preserva alfa existente y rechaza imágenes completamente transparentes. Las entradas opacas conservan ISNet CPU. Las métricas indican la procedencia de la segmentación. Se verificó el bloque de preprocesamiento con una imagen sintética RGBA, incluida la igualdad de sus píxeles de salida. Se mantiene la ruta de cuatro vistas proporcionadas por el operador para pasar directamente a 3D.
- **Anatomy y Life.** Studio distingue la aceptación del resultado en la cola de la revisión anatómica manual. Antes de preparar un rig se confirman por separado cabeza/torso, extremidades/manos y el efecto de pelo/prendas sobre la deformación. La entrega verifica que las confirmaciones pertenecen al GLB editable mediante SHA-256. Un proyecto anterior sin revisión requiere pasar nuevamente por la preparación. Las prendas o accesorios independientes pueden tener superficies abiertas. El control de volumen permanece en el componente elegido para el cuerpo.
- **Evidencia.** El proyecto guarda las dimensiones del candidato, eje de mayor extensión, cierre, bordes abiertos/no manifold y presencia de UV. La medición suelda por posición en memoria y conserva las costuras de la malla exportada. KIRIA muestra el estado registrado de la revisión y orienta hacia AutoRig sin añadir una base de datos.
- **Chroma.** Se conservó la textura embebida de Niki y se registró su origen de reconstrucción. El seguimiento no añade mapas PBR ni canales faciales estimados al avatar neuronal.
- **Preparación real.** La copia física de OneClick conservó 201.644 caras en 34 piezas. El grupo principal de diagnóstico tiene 197.092 caras, eje mayor Y, 0 bordes abiertos y 0 no manifold después de soldar. Sus dimensiones son aproximadamente 0,869 × 1,004 × 0,658 unidades de escena. Esto no confirma escala en metros ni separación anatómica. [Proyecto editable de diagnóstico](external/genesis-convergence/diagnostic-oneclick/Avatar-revisado.aeth) · [GLB preparado](external/genesis-convergence/diagnostic-oneclick/avatar-modular.glb) · [Métricas](external/genesis-convergence/body-topology.json)

## Pendientes y bloqueos

- **Optimización y rig.** El grupo principal contiene el 97,74 % de las caras y abarca zonas fusionadas. Aun reduciendo todos los grupos restantes, el candidato seguiría por encima del presupuesto local PC. Priorizar límites de material, silhouette y partes revisadas antes de simplificar por región. No se produjeron variantes simplificadas ni se aplicó AutoRig a Niki. El siguiente candidato requiere corrección de rostro/manos y separación con evidencia revisada.
- **Validación física.** Unity, Humanoid, FBX, Poiyomi, PhysBones y ranking SDK siguen pendientes para un candidato neuronal. El antecedente de licencia 199 y el ranking histórico VeryPoor de los fixtures permanecen registrados. Ningún avatar fue publicado.
- **Recursos.** Durante la revisión Fortnite estaba activo, con 4.839 MiB de VRAM libre, 77 % de uso y 7,43 GiB de RAM libre en la primera sonda. Se reutilizaron los resultados de First Life. No se relanzó difusión ni se ensayaron nuevas semillas o resoluciones. No se recibió en esta operación otro set confirmado de vistas reales.
- El checkpoint privado de CharacterGen `0a30198` conserva el alfa de entrada. Los modelos, proyectos y datos locales permanecen fuera del instalador y fuera de Git. No hubo instalaciones, descargas de pesos, fusiones ni publicaciones.

## Cómo probarlo

1. Desde el checkout ejecuta `.\.venv\Scripts\python.exe app.py`. Pulsa **GENERAR AVATAR PARA UNITY → Sí**. Para revisar Niki sin inferir, escribe **resultado GLB** y elige `external/genesis-unification/native-first-life/first-life-native.glb`.
2. En la cola pulsa **Ver malla** para revisar. En un candidato que hayas inspeccionado y aceptado para preparar, pulsa **Preparar CharacterGen aceptado para Unity…**, confirma la orientación frontal y selecciona el componente corporal. Verás las tres comprobaciones anatómicas. Para Niki deja el caso pendiente y usa **Volver a revisión**.
3. Para abrir directamente la evidencia de preparación, usa **Archivo → Abrir proyecto** con `external/genesis-convergence/diagnostic-oneclick/Avatar-revisado.aeth`. El proyecto no contiene aprobación anatómica.
4. Para reproducir la lámina, ejecuta `python scripts/review_neural_stages.py ORIGINAL SEGMENTADA FRONTAL_2D CAPTURA_NATIVA CAPTURA_SUAVIZADA CAPTURA_ONECLICK --output NUEVA.png`. Las tres capturas de malla deben ser láminas de cuatro cuadrantes con frente arriba a la izquierda. Genera las capturas mediante `scripts/render_genesis_avatar.py` con el eje que corresponda.

## Validaciones de código y materiales

- Suite final **207 pruebas aprobadas en 161,706 s**. Pruebas dirigidas de OneClick y KIRIA aprobadas. El arranque de Studio y la prueba Tk del diálogo comprobaron que la confirmación empieza deshabilitada, se habilita al marcar las tres verificaciones y se puede volver sin guardar. La entrega real del proyecto diagnóstico se detuvo antes de crear la carpeta de rig. [Registro](external/genesis-convergence/studio-gate-final.log)
- Las 201.644 caras siguen teniendo UV y los píxeles RGB del albedo coinciden con los del GLB nativo. Los límites espaciales de la copia coinciden con el giro de 180° alrededor de Y. [Comprobación de materiales y ejes](external/genesis-convergence/prepared-materials.json)
- Checkpoint de Studio y herramienta de comparación `a621f44`. Checkpoint privado de entrada alfa `0a30198`. Los dos quedaron locales.
- PyMeshLab señaló 0 caras por auto-intersección en el componente mayor aislado y soldado por posición. El proxy de simetría por reflexión alrededor del punto medio X del volumen produjo distancias de vértice mediana de 0,01254 y P95 de 0,03433 veces la altura. El componente incluye ropa y cabello fusionados. El resultado describe la superficie en reposo y deja abiertas las colisiones durante la deformación. [Sonda geométrica](external/genesis-convergence/body-geometric-screen.json)

## Forge privado

- [AETHRYXStudio.exe](external/genesis-convergence/forge-private/dist/AETHRYXStudio/AETHRYXStudio.exe), junto a su carpeta `_internal`. Compilado sobre `a621f44` con el cambio preexistente del fundador en el diálogo de hojas. SHA-256 del EXE `919fc8b64ca9c5b80155feb6aa529f0bfb2eef85b3d863e03f2d520956de7d51`.
- El arranque con `--smoke-test`, PATH mínimo y carpeta de datos aislada terminó con código 0. El inventario de 4.029 archivos pasó los filtros de Forge. El EXE anterior permanece disponible. Este ensayo es en el equipo de desarrollo y no implica instalación ni autorización de distribución. [Build](external/genesis-convergence/forge-build.log) · [Smoke](external/genesis-convergence/forge-smoke.log) · [Inventario](external/genesis-convergence/forge-payload.json)
