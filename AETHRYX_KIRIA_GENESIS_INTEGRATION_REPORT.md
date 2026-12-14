# AETHRYX Studio · integración de KIRIA Genesis

14 de diciembre de 2026. Rama codex/aethryx-kiria-genesis, implementación 6d32ac5. Requiere una instalación de confianza de [KIRIA independiente](https://github.com/Nikix03/KIRIA-AI/commit/2d897ac41beaaa69a6f1445f8d5c9901a88281ba) para habilitar el panel adicional. El inicio normal no requiere KIRIA AI.

## Selección de base

Se verificó primero la publicación de KIRIA. Después se contrastaron las ramas locales y las del fork mediante ls-remote con el almacén de certificados de Windows. Se eligió b1bfd12880113637605f140b139ae26caee7e75b de codex/genesis-stability. Contiene codex/development con 119 commits adicionales, Nightfall, Metamorphosis X3, Ascension X, Liberation, los cambios de rig de Genesis Architect y la trayectoria de Copilot development. Conserva las pruebas de deformación, cierre de piezas, reducción, párpados, visemas y el importador de Unity. Tiene comprobaciones de un GLB real anterior a la integración.

Se revisaron por separado las ramas Antigravity y Sentinel. La línea de unificación recupera correcciones auditadas, sin asumir que toda rama alternativa se haya fusionado. No se sustituyó el pipeline por los WIP divergentes de Reincarnation o Copilot Autonomous. Las ramas locales de KIRIA Awakening X y KIRIA Genesis contienen otras variantes del asistente. Se conserva la consola nativa anterior y se llama al núcleo publicado sin copiar el motor, el archivo de habilidades ni los pesos. Sin cambios en main ni en los otros worktrees.

## Inicio comprobado en este equipo

~~~powershell
Set-Location E:\Copilot\copilot-worktrees\TripoSG\nikix03-vigilant-lamp\agx
$py = '..\.venv\Scripts\python.exe'
& $py -B iniciar_studio_genesis.py E:\Copilot\KIRIA-Genesis-Final --assets E:\Copilot\KIRIA-AI\user_images --probe
& $py -B iniciar_studio_genesis.py E:\Copilot\KIRIA-Genesis-Final --assets E:\Copilot\KIRIA-AI\user_images
~~~

El primer comando de Python consulta estado sin abrir Studio. El segundo inicia Studio. Se eligió un lanzador Python al comprobar que la política de Windows bloqueaba la ejecución directa de PS1. No se modificó la política. En otro equipo usar la ruta del checkout verificado y, si difiere, `--python` con el intérprete de KIRIA. La ruta seleccionada es código ejecutable de confianza. No se obtiene desde proyectos ni mensajes. Para desactivar cerrar Studio y ejecutar `& $py -B app.py` sin AETHRYX_GENESIS_ROOT.

En Herramientas KIRIA seleccionar la operación de Genesis v1, escribir la consulta y pulsar Consultar Genesis. Documentación permite elegir una especialidad. Genesis Academy muestra estadísticas de solo lectura. El estudio y las aprobaciones permanecen en la aplicación independiente. Guardar decisión pide confirmación y requiere un .aeth guardado. Las notas viven en una SQLite privada por huella de la ruta y solo se envían al modelo al marcar Incluir notas. Al mover un proyecto cambia la clave. No se escribe en el .aeth.

## Arquitectura y permisos

El cliente lanza un proceso Python con -I, entorno acotado, stdin y stdout JSON v1. No abre un puerto de control. En cada solicitud se usa el motor local de KIRIA y sus recursos existentes. La selección de acciones pertenece a la persona. El texto de respuesta no se interpreta como una orden. El tiempo máximo predeterminado es 360 s con cancelación del árbol hijo propio. El coste de arranque puede ser alto.

Diagnóstico, Unity y VRChat reciben medidas locales agregadas del GLB guardado y de las vistas. No representan cambios del visor aún sin guardar. El resumen normal omite rutas, nombres de objetos e imágenes. Iris requiere confirmar la imagen. Atelier requiere confirmar la creación de una copia fuera del proyecto. El texto y las notas incluidas pueden contener datos privados. No hay telemetría del adaptador.

Los comandos de importación, preparación de vistas, segmentación guiada y componentes abren las herramientas existentes tras confirmación. El registro local mantiene la inspección topológica y los controles de escritura. No asigna nombres anatómicos por desconexión. El panel expone la auditoría de articulaciones, blendshapes, materiales y mapas, y la presencia del adaptador Poiyomi. Los mapas ausentes son puntos de revisión. La compilación del shader requiere Unity. Para FBX se comprueba solo la firma binaria. La función de entrega anterior conserva su flujo de autorización.

Los procesos de generación principal, CharacterGen, Orchestra y See-through reservan el mutex local de inferencia de KIRIA durante el trabajo. Un segundo trabajo recibe un aviso de ocupación. No se detienen procesos ajenos. No hay planificador de consumo global, ni garantía de exclusión con programas externos que ignoren ese mutex. No se cambió el asignador de memoria de los motores.

## Resultados y límites

El panel Tk sin servicio no incluyó controles Genesis. Con servicio, la selección real de Genesis Academy devolvió 20 habilidades y 28 contratos. La prueba del cliente directo tardó 0,16 s en estado y 0,39 s en recuperar cuatro pasajes de VRChat para viseme. Se recuperaron líneas de face-tracking y creating-your-first-avatar. El contexto de prueba usó dos entradas de cola simuladas y el GLB real existente. Qwen3 8B CUDA respondió en 67,2 s con las cantidades correctas y dejó la compatibilidad del SDK pendiente. La falta de validación externa tampoco prueba una incompatibilidad.

Se leyó el GLB privado de Voice antes y después de integrar. SHA-256 53a5dd721e78fb30bd8ea7cbb8ac916c28e1710e8b56b036780d744b8472c8b7 sin cambios. La auditoría combinada tardó 0,39 s. Se observaron 70 000 triángulos, 57 juntas, seis nodos con skinning, 21 morphs, 15 visemas, tres materiales con color base y tres imágenes. Hay 19 322 aristas de borde por nodo, cero aristas no manifold detectadas y cero caras degeneradas o duplicadas en ese análisis. Se contaron 514 componentes topológicos sin soldar costuras UV. No equivalen a 514 piezas anatómicas ni prueban cierre global. El activo sigue marcado research_only.

Se ejecutó unittest discover -s tests con el Python de .venv del directorio padre. Base de 303 pruebas en 127,474 s con cinco omisiones. Una ejecución intermedia coincidió con la inferencia real. Dos pruebas de CharacterGen y la del mutex informaron recurso ocupado. Se conservaron los límites y se repitió la suite en serie.

Resultado final de la suite en serie con `& $py -B -m unittest discover -s tests -v` en agx, 310 pruebas registradas en 92,105 s, cero errores y cinco omisiones. Incluye siete pruebas nuevas de protocolo, cancelación, memoria, privacidad, evidencia geométrica, bloqueo y modo desactivado. Las omisiones se debieron a copias privadas ausentes en el worktree aislado. Una de ellas correspondía al inicio de toda la clase Motion. Para comprobar esos casos también se ejecutaron los módulos originales idénticos desde el directorio de pruebas de Stability, manteniendo la implementación de agx y leyendo los archivos privados en su ubicación original. Las nueve pruebas pasaron en 6,068 s. Se verificaron conservación de texturas, pesos, visemas y movilidad, cobertura de párpados e intersecciones de tronco. Las dos tandas se solapan y no se suman.

~~~powershell
& $py -B -c "import sys,unittest,pathlib;sys.path.insert(0,str(pathlib.Path('../st/tests').resolve()));import test_genesis_motion,test_refine_calves,test_stability,scripts.stability;print(scripts.stability.__file__);r=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(m) for m in (test_genesis_motion,test_refine_calves,test_stability)));sys.exit(not r.wasSuccessful())"
~~~

No se entrenó, descargó ni duplicó el motor. No se hizo una nueva reconstrucción neuronal completa desde cero, exportación FBX completa, carga en Unity, compilación de Poiyomi, validación del SDK ni publicación de avatar. No se autorizó distribución. Quedan pendientes instalación limpia, revisión de licencias, compatibilidad de otros dispositivos, integración empaquetada y métricas de uso sostenido. El puente es opcional y local. Las respuestas generadas son propuestas sin capacidad para editar el proyecto.
