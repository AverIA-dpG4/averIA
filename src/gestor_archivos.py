
from pathlib import Path
from datetime import datetime
import re
import fitz  # PyMuPDF


# =====================================================
# 1. TIPOS DOCUMENTALES ESPECIALIZADOS
# =====================================================

TIPOS_ESPECIALIZADOS = {
    "MAN", "OPE", "MNT", "SEG", "CAT",
    "DTC", "BOL", "PRC", "DIA", "HIS",
    "ADV", "ESQ", "DIC"
}


# =====================================================
# 2. DETECCIÓN DE ESTRATEGIA
# =====================================================

def detectar_estrategia(documento):
    """
    Detecta los tipos documentales especializados
    presentes en el PDF.

    No depende de HTM240 ni de ningún identificador
    documental concreto.

    Si encuentra alguno de los tipos reconocidos,
    asigna la estrategia especializada.

    En caso contrario, asigna la estrategia genérica.
    """

    texto = "\n".join(
        pagina.get_text("text")
        for pagina in documento
    )

    # Buscar los tipos especializados como códigos
    # independientes, evitando coincidencias parciales.
    patron = re.compile(
        r"(?<![A-Z0-9])("
        + "|".join(sorted(TIPOS_ESPECIALIZADOS, key=len, reverse=True))
        + r")(?![A-Z0-9])",
        re.IGNORECASE
    )

    tipos_detectados = {
        coincidencia.upper()
        for coincidencia in patron.findall(texto)
    }

    if tipos_detectados:

        return {
            "etiqueta": "especializado",
            "estrategia": "especializado",
            "tipos_documento": sorted(tipos_detectados),
            "motivo": (
                "Se han identificado tipos documentales "
                "compatibles con las estrategias especializadas."
            )
        }

    return {
        "etiqueta": "generico",
        "estrategia": "generico",
        "tipos_documento": [],
        "motivo": (
            "No se han identificado tipos documentales "
            "especializados."
        )
    }


# =====================================================
# 3. DETECCIÓN DE ESTRATEGIA
# =====================================================

def detectar_estrategia(documento):
    """
    Comprueba si el contenido extraído del PDF
    es compatible con la estrategia TextChunker.

    En caso contrario, utiliza la estrategia genérica.
    """

    texto = "\n".join(
        pagina.get_text("text")
        for pagina in documento
    )

    # Buscar cabeceras de documentos HTM240
    cabeceras = HEADING_RE.findall(texto)

    tipos_detectados = set()

    for titulo in cabeceras:

        coincidencia = DOC_RE.match(titulo.strip())

        if coincidencia:

            tipo = coincidencia.group(2)

            if tipo in TIPOS_ESPECIALIZADOS:
                tipos_detectados.add(tipo)

    if tipos_detectados:
        return {
            "etiqueta": "especializado",
            "estrategia": "text_chunker",
            "tipos_documento": sorted(tipos_detectados),
            "motivo": (
                "Se han identificado cabeceras HTM240 "
                "compatibles con TextChunker."
            )
        }

    return {
        "etiqueta": "generico",
        "estrategia": "generico",
        "tipos_documento": [],
        "motivo": (
            "No se han identificado cabeceras "
            "compatibles con las estrategias especializadas."
        )
    }


# =====================================================
# 4. ALMACENAMIENTO
# =====================================================

def guardar_archivo(nombre, contenido):
    """
    Guarda el PDF en data/raw sin sobrescribir
    archivos que ya existan.
    """

    nombre = Path(nombre).name
    destino = RAW_DIR / nombre

    if destino.exists():

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        destino = RAW_DIR / (
            f"{destino.stem}_{timestamp}{destino.suffix}"
        )

    destino.write_bytes(contenido)

    return destino


# =====================================================
# 5. PROCESAMIENTO DE UN ARCHIVO
# =====================================================

def procesar_archivo(archivo):
    """
    Recibe un PDF, lo valida, clasifica y almacena.
    """

    nombre = archivo.name
    contenido = archivo.getvalue()

    # Validar PDF
    documento = comprobar_pdf(nombre, contenido)

    try:
        # Detectar estrategia
        clasificacion = detectar_estrategia(documento)

    finally:
        documento.close()

    # Guardar archivo
    ruta = guardar_archivo(nombre, contenido)

    return {
        "nombre": ruta.name,
        "ruta": str(ruta),
        "formato": "pdf",
        "etiqueta": clasificacion["etiqueta"],
        "estrategia": clasificacion["estrategia"],
        "tipos_documento": clasificacion["tipos_documento"],
        "motivo": clasificacion["motivo"],
        "estado": "subido"
    }


# =====================================================
# 6. PROCESAMIENTO DE VARIOS ARCHIVOS
# =====================================================

def procesar_archivos(archivos):
    """
    Procesa varios PDF individualmente.
    Un error no interrumpe la subida de los demás.
    """

    resultados = []

    for archivo in archivos:

        try:
            resultado = procesar_archivo(archivo)
            resultados.append(resultado)

        except Exception as error:

            resultados.append({
                "nombre": archivo.name,
                "estado": "error",
                "motivo": str(error)
            })

    return resultados
