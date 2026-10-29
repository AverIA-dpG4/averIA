
import pymupdf4llm, re
from typing import Dict, List, Any



class PDFIngestor:

    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path


    @staticmethod
    def _normalize_ids(text: str) -> str:
        return re.sub(
            r"\bHTM240-?([A-Z]+)-?(\d{3})\b",
            r"HTM240-\1-\2",
            text
        )

    def extract_pages(self) -> List[Dict[str, Any]]:
        extracted_pages = []

        pages = pymupdf4llm.to_markdown(
            self.pdf_path,
            page_chunks=True,
            header=False,
            footer=False
        )

        for page_num, page in enumerate(pages, start=1):
            cleaned_text = self._normalize_ids(page["text"].strip())

            if cleaned_text:
                extracted_pages.append({
                    "page_number": page_num,
                    "text": cleaned_text
                })

        with open("extracted.md", "w", encoding="utf-8") as f:
            for page in extracted_pages:
                f.write(f"\n\n<!-- Página {page['page_number']} -->\n\n")
                f.write(page["text"])
                
        return extracted_pages
