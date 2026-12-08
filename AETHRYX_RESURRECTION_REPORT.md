# Genesis Sentinel · recuperación independiente

Base de la auditoría `1307d545501c78dbea773d027510ca317a8e5345`. La recuperación preservó por separado los 14 archivos de Singularity y los 6 del prototipo Sentinel con sus huellas SHA-256. El checkpoint se preparó en una copia aislada. Los originales y los cambios de Copilot se conservaron.

| Hallazgo | Alcance recuperado |
|---|---|
| AUD-02 | La reconstrucción abre la cola para revisión. La preparación reutiliza referencias disponibles y normaliza la orientación de CharacterGen nativo. Se conserva la puerta anatómica antes del rig. |
| AUD-03 | El índice encuentra Git en instalaciones estándar de Windows y Visual Studio, además de PATH. |
| AUD-04 | El diálogo conserva botones de acción visibles en altura compacta. |
| AUD-05 | Studio registra tracebacks de callbacks y muestra errores del flujo de interfaz. |
| AUD-06 | El índice recupera símbolos, importaciones locales, documentación y marcos de traceback. Se excluyó la aplicación autónoma de parches del checkpoint. |
| AUD-07 | La recuperación registra fallos antes silenciosos y solicita recolección de basura antes de la limpieza CUDA. El efecto sobre picos físicos queda pendiente. |
| AUD-08 | El worker valida CPU o NPU, admite caché local y mantiene CPU como opción predeterminada. Se retiró la búsqueda implícita en un worktree vecino de la copia publicada. |

La auditoría original reportó 60,8 tokens/s en CPU frente a 2,27 tokens/s en Intel AI Boost para un ensayo de Qwen3 INT4. Es evidencia recuperada. La repetición de esa inferencia y una comparación con caché caliente quedan pendientes. Las pruebas dirigidas verifican el contrato del worker y el manejo de la caché mediante un proceso simulado.

La bitácora de Copilot se corrigió en su propio worktree. Una prueba en Tk registró la denegación de un permiso sin aplicar el parche y las 24 pruebas dirigidas de KIRIA pasaron allí. Ese avance permanece separado del checkpoint de Antigravity. El mínimo de 8 GiB de RAM es una protección confirmada por la directiva. Máximo rendimiento volvió a aplazar la reconstrucción con 5,53 GiB de RAM disponible y 6.025 MiB de VRAM libre. Las cuatro vistas sintéticas guardadas conservaron su validez de archivo. El avatar neuronal en Unity sigue pendiente.

El prototipo Sentinel previo pasó seis pruebas dirigidas, y la copia de Singularity pasó cuatro pruebas de su orquestador. Esos módulos se preservan localmente. La revisión encontró que un comando `unittest` importado admite rutas amplias y que la configuración del servidor puede superar el límite local. El orquestador de Singularity también requiere revisar el orden de permisos de prueba y las operaciones sobre respaldos. La publicación se limita a las correcciones verificadas. La integración con la rama de KIRIA requiere revisar los cambios en común.

La copia aislada de publicación pasó las 230 pruebas de Studio en 110,187 s. La rama de trabajo de Antigravity y la auditoría originales conservan sus archivos. Los recursos privados, registros absolutos y credenciales quedaron fuera de este checkpoint.
