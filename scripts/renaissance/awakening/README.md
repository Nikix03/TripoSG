# AETHRYX · Anime HD 016

La entrada privada es el maestro 015 con la candidata 2 activa. Las rutas del ejemplo se resuelven desde el worktree artístico. Usa un directorio nuevo para cada ejecución. El generador rechaza reemplazar un maestro HD existente. Las imágenes, los archivos de escena, las capturas y los registros locales quedan fuera del repositorio.

## Qué se puede reutilizar

- `anime.py` define cuatro perfiles y campos de pigmentación, rugosidad e iris. La paleta usa muestras sRGB de 8 bits y el diámetro del iris se expresa como fracción de la abertura. Un perfil alternativo puede aportar sus propias muestras y proporciones. Las imágenes de referencia nunca se usan como texturas.
- `materials.Library.shader` crea grafos de Blender. En la escena HD, `Material` selecciona el perfil entre 1 y 4. `VistaX` y `VistaY` van de 0 a 2 con centro en 1. `Reflejo` controla la mezcla con la variante sin destellos. Los mapas se incrustan en el maestro. Para cambiar de configuración usa `artistic_controls.apply_preset(controller, data, controller.keys())` con el contenido de Niki_Anime_Preset.json sobre el objeto 00 | ANIME HD.
- `AnimeHD.shader` y `AnimeReview.cs` se destinan al pipeline integrado de Unity. El shader recibe la paleta, los perfiles y las señales de material. Emplea un sombreado orientado a la cámara. La dispersión real de Cycles se aproxima suavizando la transición entre luz y sombra.
- El lector de referencias contiene anotaciones manuales de 008A. Los anillos de la cabeza, las superficies oculares, la escala, los grupos, el ajuste del traje y el constructor de escena dependen del maestro revisado. Para otra identidad se necesitan correspondencias de malla y anotaciones propias. Las guías no son pesos de un rig.

## Reproducción

Define las variables de PowerShell con las rutas locales de Blender, Python, Unity, la carpeta Renaissance_X y el nuevo destino. La carpeta 008A debe contener el manifiesto junto a Facial_References.

~~~powershell
$code = 'scripts/renaissance/awakening'
$atlas = "$root/008A_Facial_Intelligence_X/20261221-112338"
$source = "$root/015_Divine_Perfection_X/Niki_Master.blend"
$master = "$output/Niki_Master_HD.blend"
New-Item -ItemType Directory $output
& $python "$code/profile.py" "$atlas/Facial_References" "$root/../nikifinal2.png" "$atlas/008A_References.json" "$output/Facial_Reference_Analysis.json"
& $python "$code/anime.py" $output
& $blender -b $source --python-exit-code 1 -P "$code/build.py" -- $output
& $blender -b $master --python-exit-code 1 -P "$code/review.py" -- test
& $blender -b $master --python-exit-code 1 -P "$code/review.py" -- final
& $blender -b $master --python-exit-code 1 -P "$code/export.py" -- $source
& $blender -b --factory-startup --python-exit-code 1 -P "$code/verify.py" -- $output
& $python -m unittest discover -s tests
~~~

Para repetir la revisión de Unity crea un proyecto vacío Unity016 de Unity 2022.3.22f1 junto a los resultados. Con el editor cerrado copia Unity a Assets/Anime016, el FBX y el preset a Assets, y los directorios 2048 y 1024 a Assets/Textures_HD y Assets/Lite respectivamente. Ejecuta en lote sin el argumento de salida automática. El método abre el modo Play y sale tras verificarlo.

~~~powershell
& $unity -batchmode -projectPath "$output/Unity016" -executeMethod BuildAnimeReview.Run -logFile "$output/finalplay.log"
~~~

La recopilación específica de esta ejecución espera el registro de unittest, las muestras numéricas de memoria global en MiB durante la pasada final y las salidas del proyecto dedicado. Usa `collect.py STAGE OUTPUT TEST_LOG VRAM_LOG SOURCE` después de comprobar OptiX. STAGE y OUTPUT pueden coincidir. Copia Comparacion_016.html junto a los renders en la carpeta hermana de 014, 014.1 y 015.

## Decisiones de sombreado

El [manual de Principled BSDF](https://docs.blender.org/manual/en/latest/render/shader_nodes/shader/principled.html) orientó el control independiente de rugosidad y dispersión. Se eligió Burley con escala de 1,5 mm para la piel en Cycles. Se revisaron los [modos de sombreado de Poiyomi](https://www.poiyomi.com/shading/main) al comparar la luz uniforme y la gradación matemática. El proyecto incluye un adaptador opcional previo. No se incorporaron shaders, texturas ni paquetes de terceros en esta implementación.
