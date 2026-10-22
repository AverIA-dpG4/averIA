
import pymupdf  # PyMuPDF
from typing import Dict, List, Any
import re
from collections import Counter

class PDFIngestor:
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path

    def extract_pages(self) -> List[Dict[str, Any]]:
        extracted_pages = []

        with pymupdf.open(self.pdf_path) as doc:
            for page_num in range(len(doc)):
                page = doc[page_num]
                
                # bloques de texto para no partir contenido a la mitad
                cleaned_text = self._clean_page_text(page)

                if cleaned_text.strip():
                    extracted_pages.append({
                        "page_number": page_num + 1,
                        "text": cleaned_text
                    })

        return extracted_pages

    def _clean_page_text(self, page: pymupdf.Page) -> str:
        # El formato dict conserva el tamaño de fuente de cada línea.
        text_blocks = [
            block for block in page.get_text("dict")["blocks"]
            if block.get("type") == 0
        ]
        block_sizes = [
            self._block_font_size(block)
            for block in text_blocks
            if self._block_font_size(block) is not None
        ]
        if not block_sizes:
            return ""

        body_size = Counter(block_sizes).most_common(1)[0][0]
        heading_levels = {
            size: "#" * (index + 1)
            for index, size in enumerate(
                sorted({size for size in block_sizes if size > body_size}, reverse=True)
            )
            if index < 3
        }

        cleaned_blocks = []
        for block in text_blocks:
            raw_text = "\n".join(
                "".join(span["text"] for span in line.get("spans", []))
                for line in block.get("lines", [])
            )
            text = self._clean_block_text(raw_text)
            if not text:
                continue

            font_size = self._block_font_size(block)
            heading = heading_levels.get(font_size)
            cleaned_blocks.append(f"{heading} {text}" if heading else text)

        # Los saltos dobles preservan los párrafos y permiten que el chunker
        # interprete las jerarquías Markdown.
        return "\n\n".join(cleaned_blocks)

    @staticmethod
    def _block_font_size(block: Dict[str, Any]) -> float | None:
        sizes = [
            span["size"]
            for line in block.get("lines", [])
            for span in line.get("spans", [])
            if span.get("text", "").strip()
        ]
        return max(sizes) if sizes else None

    @staticmethod
    def _clean_block_text(text: str) -> str:
        # Eliminar guiones de final de línea que dividen palabras.
        text = re.sub(r"(\w+)-\n(\w+)", r"\1\2", text)
        # Reemplazar saltos simples dentro del mismo bloque por espacios.
        text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
        #normalizar múltiples espacios dentro del texto.
        return re.sub(r"[ \t]+", " ", text).strip()
