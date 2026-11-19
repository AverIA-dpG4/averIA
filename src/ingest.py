import re
from typing import Any, Dict, List

import pymupdf4llm
import pymupdf


class PDFIngestor:

    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path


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
            if re.match(r"^\**\s*DOCUMENTACI[OÓ]N SINT[EÉ]TICA", line.strip(), re.I):
                continue                                    # aviso legal repetido
            line = self._fix_heading(line)
            line = re.sub(r"^(\s*)-\s+•\s+", r"\1- ", line)  # "- • **Escalado:**" -> "- **Escalado:**"
            lines.append(line.rstrip())
        text = "\n".join(lines)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return self._normalize_ids(text).strip()


    def extract_pages(self) -> List[Dict[str, Any]]:
        extracted_pages = []

        pages = pymupdf4llm.to_markdown(
            self.pdf_path,
            page_chunks=True,
            header=False,
            footer=False
        )

        for page_num, page in enumerate(pages, start=1):
            cleaned_text = self._clean_page(page["text"])
            if not cleaned_text:
                # La detección de cabeceras/pies puede descartar todo el texto
                # en páginas cortas de PDF ajenos al corpus.
                with pymupdf.open(self.pdf_path) as document:
                    cleaned_text = self._clean_page(document[page_num - 1].get_text())

            if cleaned_text:
                extracted_pages.append({
                    "page_number": page_num,
                    "text": cleaned_text
                })

        return extracted_pages
