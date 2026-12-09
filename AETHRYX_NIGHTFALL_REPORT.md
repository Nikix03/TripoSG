# Genesis Nightfall

## Resultado visual

El punto de partida fue Identity Restoration, commit `61fdb48dc700f7a8da41e7b97137f7bc5d6fd9d4`. Se conservaron CharacterGen, First Life, TripoSG y sus referencias. La comparación anterior sitúa el primer cambio de los iris y del flequillo en la síntesis multivista y la pérdida adicional de contornos en la reconstrucción 3D. La reproyección global y el volumen capilar por siluetas ya habían fallado la revisión visual. Se recuperaron sus resultados en la bitácora y se evitó repetirlos.

Se probó una corrección localizada de albedo sobre el GLB CharacterGen nativo. Dos máscaras se trazaron sobre la superficie visible en el render frontal y se trasladaron al atlas mediante intersección con los triángulos y sus coordenadas UV. Los tonos de revisión se eligieron a partir de los iris del original. Se modificaron 29 texeles para el rosa y 51 para el celeste. La ida y vuelta GLB verificó caras, posiciones, UV, transformación e imagen de salida. El resto del atlas conserva sus texeles. La comparación confirma que los dos tonos se distinguen mejor y que el borde palpebral y el flequillo aún se superponen. La variante se guarda para revisar color. El mejor candidato de cuerpo completo sigue siendo el CharacterGen nativo para evaluación de textura y vestuario, con problemas anatómicos pendientes.

## Herramientas incorporadas

- El editor de atlas genera variantes nuevas con máscaras explícitas y no superpuestas. Conserva la geometría y limita el área editable al 1 % del atlas. Esta operación cambia color superficial y no autoriza el rig.
- La bitácora local usa la huella de las fuentes y parámetros para reconocer ensayos. Conserva rechazos, salidas intermedias y candidatos. Permite hasta dos intentos por configuración cuando hay interrupción, y una decisión visual terminal bloquea otra ejecución de la misma configuración. Se verificó con los dos ensayos descartados anteriores y la variante de color. La revisión anatómica continúa siendo explícita.
- Studio incorpora **Imagen → Comparar evidencia visual…**. Abre dos imágenes locales reales en una ventana, conservando la escena y las referencias cargadas. El arranque Tk y la apertura del original y el render de la variante se verificaron con datos aislados.

## Materiales y evaluación

La separación semántica ya verificada cubre solo parches de pelo y ropa. Para edición futura, cada material debe apuntar a una primitiva con UV verificadas y conservar un identificador estable de componente. La propuesta mantiene Base Color y los parámetros PBR en el formato de intercambio, con materiales de piel, cabello, vestuario y accesorios independientes solo donde existan superficies atribuibles. Los iris rosa y celeste requieren dos superficies identificables, con sus materiales y pivotes editables. La conversión a Poiyomi corresponde al proyecto Unity una vez que haya un candidato anatómico; no requiere distribuir el shader ni incorporarlo al GLB. [Documentación oficial de Poiyomi](https://www.poiyomi.com/)

La inferencia local de TripoSG usa un recorte del original con máscara revisada y reencuadra el componente para el mismo encoder de imagen. La resolución efectiva de la región aumenta frente a una entrada de cuerpo entero, manteniendo fijos los pasos y la arquitectura. El código y el modelo publicado indican licencia MIT. Las inferencias monovista deben pasar un examen de volumen, puntos homólogos y UV antes de integrar su geometría. [Código y licencia](https://github.com/VAST-AI-Research/TripoSG/blob/main/LICENSE) · [Ficha de los pesos](https://huggingface.co/VAST-AI/TripoSG)

See-through puede producir capas 2.5D y guías semánticas para estudiar oclusiones. El checkpoint local V2 se conserva como analizador ya validado. Las variantes posteriores requerirían validar su licencia y su ruta de memoria antes de cualquier cambio. FP16 es la precisión configurada para TripoSG CUDA en este ensayo. BF16 e INT8/INT4 requieren pruebas con el modelo y el decodificador y siguen pendientes. [Implementación de See-through](https://github.com/shitagaki-lab/see-through)

## Criterios pendientes

La corrección cromática no arregla los dedos fusionados ni produce ojos articulables. Para integrar un donante se requiere registro espacial por puntos homólogos visibles, evaluación de deformaciones y preservación o reconstrucción de UV. No hay autorización anatómica para AutoRig, Unity o VRChat. Genesis Final Convergence y KIRIA Developer siguen en pausa. Se conservaron recursos privados y la configuración del fundador.

## Verificación de software

Pasaron 250 pruebas, incluidas las seis nuevas. El primer intento de la bitácora detectó una incompatibilidad con Python 3.10 en el cálculo de la huella. Se sustituyó por SHA-256 por bloques y se repitieron las pruebas dirigidas y la suite completa.
