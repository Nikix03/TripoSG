# Revisión geométrica 014

El menú de imágenes distingue los cuatro recorridos. Ninguna ruta de alta calidad sustituye un fallo con la vista previa de Genesis.

| Recorrido | Entrada | Alcance |
|---|---|---|
| Procedural Preview en Reference Vision | Panel frontal revisado | Prototipo de la generación 013 |
| Neural Reconstruction | Entrada del diálogo CharacterGen | Trabajo neuronal aislado, con revisión de resultados |
| Adaptive Anatomy | Perfil JSON revisado y siluetas PNG | Volumen corporal en GLB y matrices NPZ para ajustar en Blender |
| Artistic Master | Archivo Blender local | Abre el maestro elegido sin ejecutar scripts incrustados |

## Preparar las secciones

Separa los paneles con Reference Vision. Corrige los recortes y revisa reflejos y paneles adyacentes. Guarda los recortes con fondo transparente como `front.png`, `side.png` y opcionalmente `back.png`, junto a `sections.json`. Cada vista se escala por la altura del recorte. Las vistas no se consideran cámaras calibradas. Usa la misma pose o excluye las filas incompatibles.

El perfil contiene `version` igual a 1, `height` en unidades del estudio, `meters_per_unit`, `step` para el muestreo volumétrico, `axes` con la abscisa central en píxeles por vista y `parts`. Cada entrada de `parts` contiene un radio positivo de unión `blend` y una lista `anchors` ordenada desde la coronilla hacia los pies. Cada fila tiene siete números.

| Posición | Significado |
|---|---|
| 1 | Altura desde arriba en unidades del estudio |
| 2 y 3 | Centro lateral positivo hacia la derecha y profundidad positiva hacia atrás |
| 4 y 5 | Semiancho y semiprofundidad positivos |
| 6 y 7 | Permitir ajustar ancho o profundidad, respectivamente, con 1. Conservar la medida manual con 0 |

La superficie interpola secciones elípticas, une las regiones y refleja una mitad. Requiere simetría bilateral. Un intervalo combinado de ropa y cuerpo puede sesgar el resultado. El límite de deformación se aplica a cada radio. Los dedos, articulaciones y zonas ocultas requieren anclas revisadas. El algoritmo rechaza perfiles sin evidencia, volúmenes discontinuos y presupuestos de celdas excesivos.

Desde el intérprete de Studio se puede reproducir el mismo cálculo en una carpeta nueva.

```python
from aethryx_sections import reconstruct
reconstruct("Inputs/sections.json", "Replay")
```

Revisa `fit.json` para conocer los radios ajustados. El NPZ conserva las coordenadas del estudio. El GLB usa metros con Y hacia arriba. El cuerpo de esta fase es una superficie de estudio sin articulación. La generación del maestro completo requiere modelado artístico adicional.
