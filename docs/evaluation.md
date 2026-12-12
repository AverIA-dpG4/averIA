# Evaluación de AverIA

Comprueba si AverIA responde correctamente a una batería de preguntas.

> El adaptador predeterminado es simulado y usa preguntas del dispositivo ficticio DX-1. Para evaluar los pasajes recuperados del ThermoDrive, usa el adaptador documental indicado más abajo.

## 1. Preparar las preguntas

Un CSV separado por `;` con dos columnas:

```
pregunta;respuesta_esperada
¿...?;...
```

Si lo editas en Excel, guárdalo como **CSV UTF-8** para no perder las tildes. Hay un ejemplo en `data/evaluation/example_simulated.csv`.

## 2. Ejecutar

```bash
.venv\Scripts\python.exe -m src.evaluation.evaluate run data\evaluation\example_simulated.csv
```

Crea `results/<fecha-hora>-<aleatorio>/results.csv` con las columnas `pregunta;respuesta_esperada;respuesta_obtenida;error;correcta`. Cada ejecución va a una carpeta nueva; las simuladas terminan en `_simulated`. Si una pregunta falla, el error se anota, `correcta` queda en `no` y se sigue con las demás.

## 3. Revisar

Abre `results.csv` y rellena `correcta` con `si` o `no` comparando la respuesta obtenida con la esperada. Lo que dejes vacío cuenta como pendiente.

## 4. Ver el resultado

```bash
.venv\Scripts\python.exe -m src.evaluation.evaluate summary results\<carpeta>\results.csv
```

Muestra las correctas sobre las revisadas, las incorrectas (indicando cuántas se deben a errores de ejecución) y las pendientes.

## Conectar AverIA

Construye el índice y selecciona el adaptador que devuelve los pasajes citados. La revisión manual comprueba si esos pasajes contienen la evidencia esperada.

```bash
python -m src.main index
python -m src.evaluation.evaluate run src/test/csv/questions_and_answers.csv --adapter src.search:ask
```

El texto de los errores se guarda tal cual, así que no incluyas claves en los mensajes de excepción.

## Tests del evaluador

```bash
.venv\Scripts\python.exe -m pytest
```

`tests/test_evaluation.py` comprueba el evaluador original. La suite completa también cubre extracción y recuperación, gestor de PDFs, permisos, almacenamiento e historial del chat.

## Medir AverIA con el corpus ThermoDrive

La batería versionada en `data/evaluation/thermodrive_demo.json` contiene turnos con seguimientos de versión, conflicto, comparación explícita, DTC, ausencia de evidencia y una prueba opcional del PDF sintético. Revisa las expectativas contra el PDF base cuando amplíes la batería.

Con el índice y el modelo ya en caché, mide la recuperación sin servicios de generación. Usa un índice de ensayo o ejecuta la medición entre operaciones de carga y reindexación de PDFs:

```bash
docker compose exec -T api python -m src.evaluation.demo retrieval
# Backend local
python -m src.evaluation.demo retrieval
```

Hit@8 mide en qué proporción de las consultas aparece al menos un pasaje esperado entre los primeros ocho. MRR@8 promedia el inverso de la posición del primer acierto. Los casos sin pasaje esperado quedan fuera de esas métricas. El resultado imprime un JSON por caso y un resumen, incluido p50 y p95. La primera consulta de este proceso puede incluir la carga del modelo en RAM.

Para evaluar **NFR1** del proyecto, ejecuta `python -m src.evaluation.demo retrieval --top-k 5` y registra el **Hit@5**; el Hit@8 por defecto no mide el mismo criterio.

Para medir el chat real, crea una cuenta de prueba y usa el backend arrancado con un proveedor configurado:

```bash
python -m src.evaluation.demo chat --email evaluacion@example.com
```

Pide la contraseña por terminal y abre un chat de prueba por caso. El modo chat llama al proveedor configurado en la API, afecta a su cuota y envía los pasajes recuperados según el flujo normal de AverIA. Usa `--url` si cambiaste el puerto y `--with-pdf` solo cuando hayas subido la revisión sintética del procedimiento. El resultado verifica estados, expresiones esperadas y citas. Revisa a mano la conclusión, las unidades y la aplicabilidad, especialmente cuando una respuesta compara versiones. Guarda varias ejecuciones con el mismo conjunto si quieres comparar modelos y revisa los fallos por caso.

Para evaluar **NFR2**, mide de extremo a extremo desde el dispositivo físico con el proveedor y la red de la entrega. Los tiempos del evaluador de API y las pruebas simuladas no acreditan el cumplimiento del objetivo.

Para ver cobertura del backend en un entorno de desarrollo:

```bash
python -m pip install pytest-cov
python -m pytest --cov=src --cov-report=term-missing
```

En Flutter, `flutter test` comprueba la interfaz con HTTP simulado. Los siguientes huecos que merece la pena cubrir son los errores del proveedor (429, timeout y JSON inválido), el flujo de subida desde Flutter y más casos ambiguos basados en documentos reales. La cobertura de líneas, los aciertos de recuperación y la calidad de respuesta se interpretan con denominadores distintos.
