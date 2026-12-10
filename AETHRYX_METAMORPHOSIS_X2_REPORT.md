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
