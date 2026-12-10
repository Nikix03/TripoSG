# AETHRYX Genesis Metamorphosis X2

## Recuperación y controles

La misión parte de `2187e9a`, que conserva Ascension X2. El detector de KIRIA `5106fec` se incorporó por cherry-pick en la rama aislada `kiria/genesis-metamorphosis-x2`. Se reprodujeron sus cuatro pruebas en Windows y se añadió una prueba de extracción y reapertura GLB. Neural Orchestra expone el cribado para cabezas aisladas. Sus alertas de fragmentación, género topológico y compacidad orientan la revisión visual.

La RTX 5070 reportó 12.227 MiB físicos, 10.435 MiB libres y 44,50 °C al preparar la misión. Windows tenía 14,72 GiB disponibles y el disco 150,89 GiB libres. La primera carga Hunyuan se detuvo por la reserva de RAM antes de inferencia. La rama conserva los perfiles de producto y usa en los ensayos el presupuesto dinámico de Máximo rendimiento.

## Control facial

Se reutiliza el recorte de cara sin cabello de Night Shift, verificado contra el registro del Hunyuan histórico, con semilla 2333, 8 pasos, guía 5, nivel cero y el snapshot mini turbo. La auditoría del upstream confirmó que Marching Cubes recibe un campo float32, pero las consultas y la evaluación de ese campo heredan la precisión del VAE y sus latentes. El exportador invierte el winding y materializa la malla. La auditoría compara el campo antes de exportar y la geometría al reabrir el GLB.

Los datos privados, registros y candidatos de esta misión se guardan localmente bajo `user_images/metamorphosis-x2`.

## Experimentos controlados

La carga escalonada instancia y traslada cada submodelo a CUDA antes de cargar el siguiente. El ensayo FP16 a 128³ reprodujo la huella del GLB histórico exactamente. Su superficie extraída y el GLB reabierto coinciden en 242.732 caras, 162 componentes y género estimado de 1.483 en el componente dominante. Las estrías ya estaban presentes antes de la exportación. El caché local safetensors vincula los latentes con referencia, semilla, pasos, guía, precisión, configuración, pesos y adaptador upstream.

Con el mismo latente, el decodificador FP32 a 128³ mantuvo las estrías. La inferencia completa FP32 a 128³ usando el mismo snapshot tampoco eliminó el defecto. A 192³, el decodificador FP32 redujo el número de componentes a 35, pero el género estimado subió a 2.197. Las observaciones separan fragmentación y continuidad del relieve. El cierre de una celda mantuvo las estrías, y el desenfoque gaussiano sin ajustar nivel destruyó superficie facial. Esas variantes se descartaron como donantes.

La variante `field-envelope.glb` parte del campo de 128³ del decodificador FP32. Usa cierre de dos celdas, suavizado con sigma 0,55 y nivel −0,35. Frente a ese control reduce de 161 a 3 componentes, conserva una IoU de silueta de 0,974–0,977 con cámara fija y vuelve más legibles la nariz y los labios. Persiste una abertura de 100 aristas en la superficie dominante y quedan estrías residuales, pérdida de volumen local y ausencia de UV. Es una mejora localizada de continuidad visual y un candidato de comparación. Falta verificar la identidad tridimensional, las anclas independientes y la unión al cuerpo antes de considerar su integración.

El expediente local contiene `face-envelope-comparison/comparison.png` con la referencia y las vistas frontal, lateral y posterior, y `topology-comparison.json` con métricas y huellas. El informe conserva tanto las variantes descartadas como los parámetros reproducibles.

## Resolución y recursos

El checkout Hunyuan3D-2 fue `f8db63096c8282cb27354314d896feba5ba6ff8a`. El worker usó PyTorch 2.11.0+cu128, safetensors 0.8.0 y scikit-image 0.25.2. El cribado se ejecutó con Trimesh 4.0.5. Se conservaron 1.024 MiB de reserva CUDA y un margen del monitor de 3.072 MiB de RAM de sistema. La primera carga no llegó a la inferencia. El monitor observó 3.056 MiB de RAM disponible y 12.137 MiB de RSS del árbol antes de detenerla.

| Difusión / decodificador | Rejilla | Caras | Componentes | Género dominante estimado | Tiempo interno (s) | CUDA asignada / reservada (MiB) | RSS máximo del árbol (MiB) | Temperatura máxima |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| FP16 / FP16 | 128³ | 242.732 | 162 | 1.483 | 38,70 | 4.244 / 4.548 | 8.824 | 67,54 °C |
| FP16 / FP32 | 128³ | 242.608 | 161 | 1.466 | 34,10 | 3.863 / 4.458 | 6.656 | 68,88 °C |
| FP16 / FP32 | 192³ | 577.752 | 35 | 2.197 | 48,36 | 3.863 / 4.530 | 8.141 | 72,80 °C |
| FP16 / FP32 | 256³ | 1.019.584 | 29 | 1.374 | 78,54 | 3.863 / 4.678 | 7.223 | 74,74 °C |
| FP32 / FP32 | 128³ | 242.588 | 168 | 1.476 | 45,89 | 8.478 / 9.106 | 8.728 | 71,12 °C |

Los tiempos incluyen carga y estados distintos de caché; el latente FP16 se generó una vez y se reutilizó. CPU y GPU alcanzaron 100 % en muestras globales. Hunyuan usó CPU y CUDA. La NPU no tuvo un ensayo en esta misión; se mantiene la evidencia previa de ISNet. En el ensayo completo FP32, el mínimo muestreado fue 1.144 MiB de VRAM libre. Los ensayos completados mantuvieron al menos 6.525 MiB de RAM de sistema libre.

La resolución 256³ con latente fijo reduce claramente las estrías visibles y conserva mejor el relieve de ojos, nariz y boca. La mejora ocurre al aumentar el muestreo del campo. La precisión FP32 por sí sola a 128³ no la explica. El componente principal de 256³ sigue mostrando una topología interna anómala, aunque se vea más liso externamente. La envolvente equivalente a 256³ baja a nueve componentes y conserva 988.522 caras, pero abre 106 aristas en el componente dominante. El control 256³ y su envolvente siguen siendo candidatos experimentales. El posterior se infiere de una referencia frontal recortada. El informe de manos reutiliza el control de Overdrive; esta ronda no ejecutó una reconstrucción nueva de manos.

| Evidencia local | Contenido |
| --- | --- |
| `face-resolution-comparison/comparison.png` | 128³, 192³ y 256³ con latente fijo, más el control FP32 completo |
| `face-envelope-comparison/comparison.png` | Envolvente 128³ frente al control, con encuadre común |
| `face-final-review/comparison.png` | Comparativa de salida y envolvente a 256³ |
| `hands-baseline.png` | Primeros planos del control de manos reutilizado |
| `physical-summary.json` | Resultados, consumo muestreado y auditorías |

## Admisión y alternativas

La envolvente de 128³ ofrece una base de revisión de menor densidad; la extracción de 256³ conserva mejor el detalle aparente. Ambas necesitan UV, validación del contorno de párpados y ojos, y anclas 3D con puntos de control independientes para rostro y cuello. La siguiente hipótesis es separar la superficie exterior de la lámina interna a partir de la rejilla de 256³, preservando la proyección del perfil y comprobando la transición de mandíbula. La malla corporal original, el rig Humanoid y Niki Edition siguen disponibles para su uso según sus criterios de aceptación previos. La heterocromía se conserva como referencia artística, ya que estos GLB de rostro son geometría sin textura.

Se revisaron las condiciones de Hunyuan mini, PAniC-3D/EG3D, StdGEN y HaMeR/MANO. Hunyuan tiene términos comunitarios y territoriales. Los pesos de PAniC-3D siguen sin una licencia de distribución verificada. MANO requiere sus propios términos y acceso; el MIT de HaMeR cubre su código. StdGEN ofrece una ruta semántica con código y ficha de pesos Apache-2.0, pero su entorno publicado CUDA 11.8 requiere adaptar dependencias nativas para Blackwell. Su repositorio de pesos ocupa 22,1 GB. Antes de descargarlo, el siguiente control es validar las extensiones con Torch/CUDA compatibles en un runtime aislado. [Hunyuan3D-2mini](https://huggingface.co/tencent/Hunyuan3D-2mini/blob/main/LICENSE) · [PAniC-3D](https://github.com/ShuhongChen/panic3d-anime-reconstruction) · [EG3D](https://github.com/NVlabs/eg3d/blob/main/LICENSE.txt) · [StdGEN](https://github.com/hyz317/StdGEN) · [Pesos StdGEN](https://huggingface.co/hyz317/StdGEN/tree/main) · [HaMeR](https://github.com/geopavlakos/hamer) · [MANO](https://mano.is.tue.mpg.de/license.html)

## Verificación

Pasaron cinco pruebas dirigidas de topología y extracción y la suite completa de 284 pruebas en 93,605 s. El inspector se abrió en Tk con la envolvente de tres componentes. `manifest-evidencia.json` registra las huellas de 16 artefactos locales. Awakening se mantuvo en `2187e9a`; las variantes, capturas y referencias privadas se conservaron fuera de Git.
