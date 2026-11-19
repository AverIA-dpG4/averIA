from typing import Literal
from uuid import UUID

from markdown_it import MarkdownIt
from pydantic import BaseModel, Field, computed_field, field_validator


ANSWER_MARKDOWN = MarkdownIt('commonmark', {'html': False}).enable('table').disable('image')


class ChatMessage(BaseModel):
    role: Literal['user', 'assistant']
    content: str = Field(min_length=1, max_length=4000)


class QueryRequest(BaseModel):
    question: str = Field(max_length=4000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=10)
    session_id: UUID | None = None

    @field_validator('question')
    @classmethod
    def nonempty(cls, value):
        value = value.strip()
        if not value:
            raise ValueError('La pregunta no puede estar vacía.')
        return value


class Source(BaseModel):
    document: str
    page: int
    page_end: int
    text: str


class QueryResponse(BaseModel):
    answer: str
    sources: list[Source]

    @computed_field
    @property
    def answer_html(self) -> str:
        return ANSWER_MARKDOWN.render(self.answer)


class HealthResponse(BaseModel):
    status: str
