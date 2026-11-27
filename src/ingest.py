import re
from typing import Any, Dict, List

import pymupdf4llm
import pymupdf


class PDFIngestor:

    def __init__(self, pdf_path: str, *, preserve_headers=False):
        self.pdf_path = pdf_path
        self.preserve_headers = preserve_headers


    @staticmethod
    def _normalize_ids(text: str) -> str:
        text = re.sub(
            r"\bHTM240-?([A-Z]+)-?(\d{3})\b",
            r"HTM240-\1-\2",
            text
        )
        text = re.sub(r"\bHTM(?=\d{4}\b)", "HTM-", text)   # HTM0142 -> HTM-0142
        text = re.sub(r"\bCMP(?=\d{2}\b)", "CMP-", text)   # CMP18   -> CMP-18
        text = re.sub(r"\bTES(?=\d{2}\b)", "TES-", text)   # TES01   -> TES-01
        text = re.sub(r"\bCIR(?=\d{2}\b)", "CIR-", text)   # CIR03   -> CIR-03
        return text


    @staticmethod
    def _fix_heading(line: str) -> str:
        return re.sub(
            r"^(#{1,6}\s+\**)\s*[—-]\s*(HTM240-[A-Z]+-\d{3})\s+(?![—-])",
            r"\1\2 — ",
            line
        )


    def _clean_page(self, text: str) -> str:
        text = text.replace("<br>", " ")
        lines = []
        for line in text.splitlines():
            encabezado = re.sub(r"</?u>|^#{1,6}\s+|\*\*", "", line).strip()
            if re.match(
                r"^(?:ThermoDrive HTM-240\s*[—–-]\s*)?DOCUMENTACI[OÓ]N SINT[EÉ]TICA\b",
                encabezado, re.I,
            ):
                continue  # Aviso que el extractor puede devolver como encabezado.
            line = self._fix_heading(line)
            line = re.sub(r"^(\s*)-\s+•\s+", r"\1- ", line)  # "- • **Escalado:**" -> "- **Escalado:**"
            lines.append(line.rstrip())
        text = "\n".join(lines)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return self._normalize_ids(text).strip()


    def extract_pages(self) -> List[Dict[str, Any]]:
        extracted_pages = []

        try:
            document = pymupdf.open(self.pdf_path)
        except pymupdf.FileDataError:
            raise ValueError("No se pudo leer el PDF. Comprueba que esté completo y se pueda abrir.") from None
        with document:
            if not document.is_pdf:
                raise ValueError("El archivo no es un PDF.")
            if document.needs_pass:
                raise ValueError("El PDF está protegido con contraseña.")
            pages = pymupdf4llm.to_markdown(
                document, page_chunks=True, header=self.preserve_headers, footer=False,
                use_ocr=False,
            )
            for page_num, page in enumerate(pages, start=1):
                cleaned_text = self._clean_page(page["text"])
                if not cleaned_text:
                    # La detección de cabeceras/pies puede descartar páginas cortas.
                    cleaned_text = self._clean_page(document[page_num - 1].get_text())

                if cleaned_text:
                    extracted_pages.append({"page_number": page_num, "text": cleaned_text})

        return extracted_pages
