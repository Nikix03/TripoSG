# AETHRYX Genesis Metamorphosis X2

## Recuperación y controles

La misión parte de `2187e9a`, que conserva Ascension X2. El detector de KIRIA `5106fec` se incorporó por cherry-pick en la rama aislada `kiria/genesis-metamorphosis-x2`. Se reprodujeron sus cuatro pruebas en Windows y se añadió una prueba de extracción y reapertura GLB. Neural Orchestra expone el cribado para cabezas aisladas. Sus alertas de fragmentación, género topológico y compacidad orientan la revisión visual.

La RTX 5070 reportó 12.227 MiB físicos, 10.435 MiB libres y 44,50 °C al preparar la misión. Windows tenía 14,72 GiB disponibles y el disco 150,89 GiB libres. La primera carga Hunyuan se detuvo por la reserva de RAM antes de inferencia. La rama conserva los perfiles de producto y usa en los ensayos el presupuesto dinámico de Máximo rendimiento.

## Control facial

Se reutiliza el recorte de cara sin cabello de Night Shift, verificado contra el registro del Hunyuan histórico, con semilla 2333, 8 pasos, guía 5, nivel cero y el snapshot mini turbo. La auditoría del upstream confirmó que Marching Cubes recibe un campo float32, pero las consultas y la evaluación de ese campo heredan la precisión del VAE y sus latentes. El exportador invierte el winding y materializa la malla. La auditoría compara el campo antes de exportar y la geometría al reabrir el GLB.

Los datos privados, registros y candidatos de esta misión se guardan localmente bajo `user_images/metamorphosis-x2`.
