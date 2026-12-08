# Genesis Ascension · 8 de diciembre de 2026

## Continuidad

Base publicada `ab38ae582564c8b3d6b7b129f3e117cc82bfd139` en `fork/kiria/genesis-rebirth`. El worktree conservó la modificación previa de `character_sheet_dialog.py` y `.vscode/` fuera del índice. Se preservaron la imagen de referencia y las entregas anteriores. Las nuevas capturas y registros se guardaron en una carpeta local ignorada.

## Adaptive Memory

CharacterGen lee RAM y VRAM libres antes de cada fase y registra ambos límites, lecturas y tiempo en cada intento. Los mínimos de partida siguen siendo 8 GiB de RAM y 5 GiB de VRAM libre. Los picos privados registrados por intentos previos de la misma etapa pueden elevar el requisito. Los perfiles conservan sus reservas. El presupuesto bajo 4,5 GiB se rechaza en CharacterGen. Los perfiles nominales de 6, 8, 12, 16 y 24 GiB pasan al mismo control de disponibilidad y reserva. El registro de un perfil representa configuración, y su compatibilidad física requiere una ejecución propia.

Los procesos 2D y 3D siguen separados y sus modelos salen de memoria al cerrar cada proceso. En OOM, el worker conserva su registro, las etapas validadas y el intento parcial. El reintento desde la cola vuelve a medir disponibilidad. Ningún escenario reinicia la inferencia automáticamente. KIRIA recibe exclusivamente estados y métricas permitidas, sin instrucciones procedentes de los registros del worker.

Con la imagen real `nikifinal.png`, el botón Automático llegó a la admisión 2D y registró 5,01 GiB de RAM y 1.602 MiB de VRAM disponibles. El motor se aplazó antes de inferir. Se mantienen pendientes la separación adicional de segmentación y texturas en CharacterGen, el control físico de allocator, bloques, reducción de cargas y una ejecución integral sin cerrar aplicaciones.

### Evidencia de recursos

| Prueba | Resultado |
|---|---|
| CharacterGen 2D, ensayo previo de 40 pasos, FP16 con transferencia secuencial | 587,75 s de proceso, 7,68 GiB de pico residente y 3,22 GiB reservados por PyTorch |
| CharacterGen 3D, ensayo previo sin retroproyección | 221,20 s, 3,31 GiB de pico residente y 4,34 GiB reservados por PyTorch |
| CUDA RTX 5070, nueva sonda | Cálculo verificado, 101,89 s con inicialización del entorno |
| ISNet ONNX CPU, nueva sonda | Salida finita en CPUExecutionProvider, 6,75 s con inicialización |
| OpenVINO, nueva sonda | ReLU ejecutada en Intel AI Boost, dispositivo reportado como NPU, 5,03 s |

Las cifras de CharacterGen de la tabla pertenecen a artefactos históricos. Las pruebas de OOM usan un subprocess controlado que reproduce el mensaje y comprueba la conservación del registro. En una simulación de admisión con 16 GiB de RAM libre y VRAM libre igual a cada perfil, 4 GiB se rechazó y 6, 8, 12, 16 y 24 GiB pasaron. Se comprobó la huella intacta de la imagen original.

En una prueba separada, ISNet procesó `nikifinal.png` en CPU y en Intel AI Boost, con ejecución atribuida a NPU. CPU tardó 2,05 s. NPU compiló en 13,86 s, infirió en 0,247 s y consumió 17,21 s de extremo a extremo sin precarga. La intersección sobre unión de las máscaras a umbral 128 fue 0,999947. El uso de NPU en CharacterGen y de su segmentación como entrada neuronal requiere otro ensayo.

## Identity y Anatomy

Las láminas privadas tienen frontal, lateral, posterior y detalle cara de los tres candidatos previos. First Life preserva mejor la distribución de tonos claros, rosa y celeste del pelo y la apariencia de la falda y de las botas. La ampliación muestra ojos y cara imprecisos, dedos poco definidos y evidencias visuales de superficies fusionadas. TripoSG conserva una silueta anatómica más continua y muestra algunos dedos, con pérdida de ropa, accesorios distintivos y color en el GLB revisado. El borrador Genesis permite rig independiente, con pelo rosado, ojos cálidos y vestuario simplificado. La heterocromía rosa y celeste y el conjunto de accesorios siguen sin acreditarse.

Studio puede sugerir un componente cuando uno solo cubre la mayor parte de la altura desde la base, encierra el eje central y su dimensión dominante es vertical. En la malla previa de First Life, la partición detectó 34 componentes y el filtro sugirió el de 197.092 caras. La selección sigue explícita cuando hay ambigüedad. La sugerencia geométrica carece de efecto sobre la puerta anatómica del rig. Siguen abiertos la identificación de regiones fusionadas y la transferencia experimental de detalles desde la frontal original.

## Studio y Unity

La consola ofrece copia explícita al portapapeles y exportación de un diagnóstico estructurado de lista permitida. Importar en Unity comprueba la integridad de la entrega, detecta la versión declarada en las instalaciones estándar de Hub y crea un proyecto único de trabajo. El ensayo comprueba el prefab, el Humanoid y la deformación del brazo. Los archivos del proyecto aislado y su log quedan en el espacio local de recuperación.

El botón se ejecutó en Tk con el borrador de Fase I. Unity 2022.3.22f1 creó `GenesisAvatar.prefab` y Studio informó Humanoid verificado. El ensayo de consola comprobó la copia local y que el diagnóstico guardado excluye el texto privado del registro. Se usó la licencia oficial de la estación. Este resultado corresponde al borrador.

La consola y los botones principales permanecieron visibles a 1420 × 920 y 1120 × 760. Durante una etapa activa, la ventana de KIRIA muestra el estado en modo de lectura y permite seguir usando Studio. La consulta en ejecución no inicia el modelo conversacional. Queda pendiente la matriz física de escalados DPI.

## Cierre del checkpoint

Checkpoint funcional `e5297beaa272f2648d802feed623bd64bd3925ae`. La suite de Studio pasó 216 pruebas en 154,635 s. Las comprobaciones dirigidas de CharacterGen y OneClick pasaron 11 pruebas. El recorrido de CharacterGen con la imagen real se detuvo en admisión y queda pendiente como prueba de inferencia. El ensayo de importación Unity aprobó para el borrador y el diagnóstico NPU aprobó para ISNet.

## Próximos hitos

La aceptación Living Avatar depende de una nueva malla neuronal apta y de verificar en la misma entrega manos, cuello, piernas, ojos, rig y materiales. VRChat, Poiyomi, el SDK, el escalado visual de Windows, la evaluación completa de KIRIA y la actualización autenticada de Forge conservan sus propias pruebas. La aprobación de distribución sigue separada.
