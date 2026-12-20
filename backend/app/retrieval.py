import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Self

import pymupdf
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models import PracticeProblem

_CHUNK_DIRECTORIES = (
    Path("/app/data/chunks"),
    Path(__file__).resolve().parents[1] / "data" / "chunks",
    Path("/data/chunks"),
    Path(__file__).resolve().parents[2] / "data" / "chunks",
)


def _load_chapter_definitions(
    chunks_dir: Path | None = None,
) -> tuple["ChapterDefinition", ...]:
    env_dir = os.environ.get("CHUNKS_DIR")
    candidates = (
        *((Path(env_dir),) if env_dir else ()),
        *((chunks_dir,) if chunks_dir is not None else ()),
        *_CHUNK_DIRECTORIES,
    )
    chunk_directory = next(
        (directory for directory in candidates if directory.is_dir()),
        None,
    )
    if chunk_directory is None:
        raise FileNotFoundError("The exercise chunk directory was not found.")
    definition_paths = sorted(chunk_directory.glob("*.json"))
    if not definition_paths:
        raise FileNotFoundError(
            f"No exercise chunk definitions were found in {chunk_directory}."
        )
    return tuple(
        ChapterDefinition.model_validate_json(
            definition_path.read_text(encoding="utf-8")
        )
        for definition_path in definition_paths
    )


class ExerciseDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exercise_id: int = Field(ge=1)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    topics: list[str] = Field(min_length=1)
    pattern_keywords: list[str] = Field(min_length=1)
    difficulty: str
    context_start: str | None = None
    context_page_end: int | None = Field(default=None, ge=1)
    context: str
    fallback_problem: PracticeProblem

    @model_validator(mode="after")
    def validate_page_ranges(self) -> Self:
        if self.page_end < self.page_start:
            raise ValueError("An exercise page range must end after it starts.")
        if self.context_page_end is not None and not (
            self.page_start <= self.context_page_end <= self.page_end
        ):
            raise ValueError("The context page end must be inside the exercise range.")
        return self


class ChapterDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str
    chapter: str
    pdf_page_offset: int = Field(ge=0)
    chunks: list[ExerciseDefinition]


@dataclass(frozen=True)
class ExerciseChunk:
    exercise_id: int
    chapter: str
    page_start: int
    page_end: int
    topics: tuple[str, ...]
    pattern_keywords: tuple[str, ...]
    difficulty: str
    context: str
    context_page_end: int
    fallback_problem: PracticeProblem
    textbook_page_start: int | None = None
    textbook_page_end: int | None = None


class ExerciseVectorStore:
    """Metadata-filtered retrieval of only the registered PDF page range."""

    def __init__(self, pdf_path: str = "../data/source/Maths_Textbook.pdf") -> None:
        path = Path(pdf_path)
        if path.is_absolute():
            self.pdf_path = path
        else:
            repo_root_from_app = Path(__file__).resolve().parents[1]
            repo_root_from_parent = Path(__file__).resolve().parents[2]
            relative_data_path = path.as_posix().removeprefix("../")
            candidates = (
                Path.cwd() / path,
                Path("/app") / relative_data_path,
                repo_root_from_app / path,
                repo_root_from_app / relative_data_path,
                repo_root_from_parent / path,
                repo_root_from_parent / relative_data_path,
            )
            self.pdf_path = next(
                (candidate for candidate in candidates if candidate.is_file()),
                candidates[0],
            )
        self.chapter_definitions = _load_chapter_definitions()

    def search(self, chapter: str, exercise_id: int) -> ExerciseChunk:
        for definition in self.chapter_definitions:
            if definition.chapter != chapter:
                continue
            for exercise in definition.chunks:
                if exercise.exercise_id != exercise_id:
                    continue
                pdf_page_start = exercise.page_start + definition.pdf_page_offset
                pdf_page_end = exercise.page_end + definition.pdf_page_offset
                context_page_end = (
                    exercise.context_page_end
                    if exercise.context_page_end is not None
                    else exercise.page_end
                ) + definition.pdf_page_offset
                return ExerciseChunk(
                    exercise_id=exercise.exercise_id,
                    chapter=definition.chapter,
                    page_start=pdf_page_start,
                    page_end=pdf_page_end,
                    topics=tuple(exercise.topics),
                    pattern_keywords=tuple(exercise.pattern_keywords),
                    difficulty=exercise.difficulty,
                    context=self._extract_pages(
                        pdf_page_start,
                        context_page_end,
                        exercise.context_start,
                    ),
                    context_page_end=context_page_end,
                    fallback_problem=exercise.fallback_problem,
                    textbook_page_start=(
                        exercise.page_start
                        if definition.pdf_page_offset
                        else None
                    ),
                    textbook_page_end=(
                        exercise.page_end
                        if definition.pdf_page_offset
                        else None
                    ),
                )
        raise LookupError(
            f"No textbook context found for chapter {chapter!r}, "
            f"exercise {exercise_id}."
        )

    def _extract_pages(
        self, start: int, end: int, context_start: str | None = None
    ) -> str:
        if not self.pdf_path.is_file():
            raise LookupError(f"Textbook PDF was not found at {self.pdf_path}.")
        with pymupdf.open(self.pdf_path) as document:  # type: ignore[no-untyped-call]
            if end > document.page_count:
                raise LookupError("The requested textbook pages are unavailable.")
            context = "\n".join(
                document[page_number - 1].get_text("text")
                for page_number in range(start, end + 1)
            ).strip()
        if context_start:
            start_pattern = re.escape(context_start).replace(r"\ ", r"\s+")
            match = re.search(start_pattern, context, flags=re.IGNORECASE)
            if match is None:
                raise LookupError(
                    f"The selected exercise section {context_start!r} "
                    "was not found in its registered page range."
                )
            context = context[match.start() :]
        context = re.split(
            r"\b(?:Practice\s+Set|Problem\s+Set)\b",
            context,
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0].strip()
        if not context:
            raise LookupError("The requested textbook pages contain no readable text.")
        return context
