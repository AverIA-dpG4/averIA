
import pymupdf  # PyMuPDF
from typing import List, Dict, Any
import re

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
        #Obtener bloques de texto (tupla: x0, y0, x1, y1, text, block_no, block_type)
        # block_type == 0 indica bloque de texto (evita imágenes o gráficos)
        blocks = [b[4] for b in page.get_text("blocks") if b[6] == 0]
        
        cleaned_blocks = []
        for block in blocks:
            #eliminar guiones de final de linea que dividen palabras
            text = re.sub(r'(\w+)-\n(\w+)', r'\1\2', block)
            
            #reemplazar saltos simples dentro del mismo bloque por espacios
            text = re.sub(r'(?<!\n)\n(?!\n)', ' ', text)
            
            #normalizar múltiples espacios dentro del texto
            text = re.sub(r'[ \t]+', ' ', text).strip()
            
            if text:
                cleaned_blocks.append(text)

        #unir bloques con salto doble (\n\n) para preservar la estructura de párrafos que puede usar el chunker
        return "\n\n".join(cleaned_blocks)
