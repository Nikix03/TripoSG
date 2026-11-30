# AETHRYX Genesis · registro de calidad artística

## 30 de noviembre de 2026 · Referencias y puntas de cabello

### Métricas geométricas recuperadas

| Métrica | Base | Puntas afinadas |
| --- | ---: | ---: |
| Componentes cerrados | 21 | 21 |
| Área frontal proyectada | 530.858 px | 514.907 px |
| Área lateral proyectada | 268.703 px | 264.260 px |
| Volumen | 0,00143351 unidades cúbicas de malla | 0,00141982 unidades cúbicas de malla |

Se conservó el resultado previo de la camiseta F, 12 contactos y cero vértices interiores al elevar los brazos. La comparación posterior de seis cuerpos históricos se registró por separado. La revisión en poses sigue pendiente.

### Evidencia visual local

Se revisaron las dos parejas ortográficas guardadas con la misma cámara por vista. En frontal, el afinado abre más espacio entre los mechones largos cerca de sus extremos y conserva el contorno general de la coronilla. En lateral, la diferencia se concentra en extremos estrechos. Las máscaras verifican la silueta. Para decidir sobre volumen aparente, materiales y contactos faltan los renders sombreados, las vistas posterior y tres cuartos y la evaluación en pose. Las imágenes permanecen en almacenamiento local ignorado.

### Aprobación artística humana

Pendiente. Se conserva la variante anterior y el afinado permanece experimental. Las métricas y la revisión visual técnica sirven para elegir qué comparar en la próxima ronda.

### Comparación reproducida en seis cuerpos

Se reutilizaron los seis cuerpos GLB de Omega y el contorno frontal guardado cuando estaba disponible. Por cuerpo se generaron dos variantes procedurales en reposo con los mismos parámetros, ancho de punta de 1,00 y 0,55. Se guardaron 24 máscaras comparativas a 512 × 512 en almacenamiento local ignorado. Cada par comparte encuadre y escala en frente, perfil, espalda y tres cuartos. Son cámaras fijas de comparación de este ensayo.

- Los seis pares conservan 21 piezas cerradas y 21 asignaciones de material, con 21.916 a 25.504 triángulos según el cuerpo. El IoU de silueta entre variantes estuvo entre 96,9 % y 98,1 % en las cuatro cámaras. El IoU compara variantes entre sí.
- Antes de la corrección, la columna U se recalculaba con la geometría afinada. La corrección estrecha los anillos después de fijar el material y el mapeado del mechón base. Se verificaron las coordenadas U y V completas, los índices de caras y el volumen cerrado en las 126 piezas afinadas.
- Los contactos de la variante afinada quedaron iguales tras la corrección UV. Frente a la base, los vértices interiores subieron en tres casos (+1, +5 y +3), bajaron en dos (−3 y −2) y se mantuvieron en uno. El afinado sigue como candidato experimental. Se preservan los proyectos, los cuerpos y la variante base.
- La primera comparación tardó 10,443 s y las cinco siguientes entre 1,754 y 2,010 s por cuerpo, incluyendo preparación, máscaras y contactos en CPU. No se midió RAM pico. Se conservan los informes locales de geometría y la evidencia visual en reposo. Quedan pendientes los renders sombreados, primeros planos faciales y comparaciones durante animación.

### Referencias en Studio

La importación admite hasta cuatro imágenes nombradas. La revisión distingue perfiles izquierdo y derecho, tres cuartos, detalle facial, accesorio, vestuario y referencia auxiliar. Las vistas frontal, lateral y posterior mantienen el ajuste existente y sus comprobaciones de pose. Las vistas adicionales se visualizan y se guardan en el proyecto como referencias de revisión. La imagen frontal única sigue disponible. La asignación usa nombres y confirmación humana. La detección automática por contenido, la triangulación de una cuarta cámara y la validación cruzada de perspectivas siguen pendientes.
