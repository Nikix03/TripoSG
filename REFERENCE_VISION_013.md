# Reference Vision en Studio

En el menú de imágenes elige **Reference Vision · máscaras y perfil**. Selecciona entre una y cuatro imágenes locales y un directorio privado. Cada ejecución crea una carpeta nueva. Las imágenes con transparencia usan el alfa. Las hojas con fondo uniforme pueden producir recortes rectangulares de detalle. Las demás entradas usan ISNet. El análisis semántico opcional requiere See-through V2 y CUDA locales. Si falla, consulta el registro de la imagen. Los perfiles completos de las vistas anteriores siguen disponibles.

Los números de la superposición identifican paneles. Verifica los bordes y la orientación antes de elegir **Estudio GLB**. Selecciona un panel frontal de cuerpo completo con ambos ojos visibles. Puedes escoger otra imagen individual como referencia de vestuario y longitud capilar. No mezcles personajes en el mismo estudio. La cámara no está calibrada. No uses las anchuras de silueta para tomar medidas físicas. Las regiones ausentes pueden deberse a oclusión, falta de detalle o error del modelo.

El botón genera una base anime neutra. Para reproducir los tres estudios de evaluación con el perfil femenino, usa las rutas de una ejecución con la imagen vestida en la primera posición y el atlas en la segunda. Confirma que el panel 2 siga siendo el frontal.

```python
from pathlib import Path
from vision_candidate import build

root = Path("Profiles")
for index, strength in enumerate((0, 1, 1)):
    build(root/"2", 2, Path(f"Study{index}"), "Anime femenino", strength,
          wardrobe=root/"1" if index == 2 else None)
```

La intensidad interpola el ancho ocular. El modelo conserva el cuerpo, vestido y peinado procedurales de Genesis. El ajuste capilar toma muestras de color y estima longitud. El estudio no reconstruye el patrón de la ropa ni deduce las zonas ocultas. El fichero de ajustes conserva los parámetros aplicados. No se infieren licencias, autorización de distribución ni aprobación artística.

Para revisar un rig propio en Blender con cámara frontal ya encuadrada y eje vertical Z, ejecuta en una copia con el personaje mirando hacia −Y y dos controles de forma identificados por el operador.

```
blender -b copia.blend --disable-autoexec --python-exit-code 1 -P scripts/review_eye_fit.py -- profile.json nueva_carpeta parpadeo ancho_ocular
```

La comparación mide la extensión horizontal de los vértices que desplaza el parpadeo. Esa extensión incluye párpados y puede incluir pestañas. El error frente a la máscara ocular sirve para revisar tendencias entre variantes del mismo rig. No selecciona automáticamente un ganador.

Para una escena Unity independiente añade ReferenceStudy.cs a una instancia del FBX con mallas articuladas. Asigna la cámara ortográfica y el brazo. Usa una luz frontal. La escena controla directamente las expresiones y el brazo. Conserva el prefab de VRChat separado. El control de cámara asume la orientación del FBX procedente de Blender.
