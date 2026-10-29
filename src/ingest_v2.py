
import pymupdf4llm
from typing import Dict, List, Any


class PDFIngestor:

    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path

    def extract_pages(self) -> List[Dict[str, Any]]:
        extracted_pages = []

        pages = pymupdf4llm.to_markdown(
            self.pdf_path,
            page_chunks=True,
            header=False,
            footer=False
        )

        for page in pages:
            cleaned_text = page["text"].strip()

            if cleaned_text:
                extracted_pages.append({
                    "page_number": page["metadata"]["page"],
                    "text": cleaned_text
                })

        return extracted_pages
