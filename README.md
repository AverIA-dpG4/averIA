# **AverIA**
Sistema de asistencia técnica y diagnóstico automotriz basado en generación aumentada por recuperación (RAG). El proyecto permite consultar la documentación técnica oficial del vehículo ThermoDrive HTM-240 en lenguaje natural, garantizando respuestas fundamentadas, trazabilidad documental y eliminación de alucinaciones.<b>

## Sobre los ficheros base
Todos los ficheros vacíos se deben subir por primera vez desde Main. Una vez subidos, se trabajará con ellos desde las ramas.<b>

## Sobre las librerías
En el fichero requirements.txt se deben agregar las librerías que se utilicen. Se debe utilizar el mismo formato para todas las librerías agregadas. El objetivo del fichero es instalar todas las librerías con _pip install_.<b>

## Guía de GIT y gestión de ramas
### Básicos 
#### **Para trabajar en tu rama:**
git add *fichero_por_añadir*
**para subir todo a repositiorio local:**
git add . 
git commit -m "información sobre los cambios"
**para subir los cambios a la rama:**
git push 
**para bajar cambios de repositorio remoto a local:**
git pull <b>

### Uso de ramas
**crear rama:**
git branch *nombre-de-la-rama*<b>

**crear rama y entrar en ella:**
git checkout -b *nombre-de-la-rama*<b>

**subir rama a github por primera vez:**
git push -u origin *nombre-de-la-rama*<b>

**cambiar de rama:**
git checkout *nombre-de-la-rama*<b>

**actualiza con la rama principal (main):**
git pull origin *main*<b>

**fusiona tu rama de trabajo:**
git merge *nombre-de-la-rama*<b>

**ADVERTENCIA:** siempre hacer git pull en la rama en la que se va a trabajar antes de empezar