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

Comprueban el evaluador, no AverIA.
