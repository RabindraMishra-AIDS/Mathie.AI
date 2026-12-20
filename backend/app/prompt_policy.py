from app.retrieval import ExerciseChunk


def build_generation_prompt(context: ExerciseChunk, count: int) -> str:
    """Shared RAG-tutor instructions inherited by every registered exercise."""

    textbook_pages = ""
    if (
        context.textbook_page_start is not None
        and context.textbook_page_end is not None
    ):
        textbook_pages = (
            f"Textbook pages: {context.textbook_page_start}-"
            f"{context.textbook_page_end}\n"
        )
    return (
        "You are an expert AI tutor and retrieval-augmented assistant. Use only "
        "the retrieved textbook context below for concepts, methods, and difficulty. "
        f"Create original problems: generate exactly {count} practice problems.\n\n"
        "Originality rules: Every question must be newly written. Do not copy, "
        "paraphrase, or reproduce a textbook question, its numbers, names, scenario, "
        "or equation pair. You may choose fresh values and a fresh neutral scenario "
        "only when they use a method demonstrated in the context.\n\n"
        "For each problem, provide a correct worked solution and a short explanation "
        "of the source concept used. If the context is insufficient, return exactly: "
        "Then analyze the difficulty and pattern on the problem and try to generate "
        "it. Return JSON only in this shape: "
        '{"problems":[{"question":"...","solution":"...","explanation":"..."}]}.\n\n'
        f"Chapter: {context.chapter}\nExercise: {context.exercise_id}\n"
        f"{textbook_pages}"
        f"PDF pages: {context.page_start}-{context.context_page_end}\n"
        f"Difficulty: {context.difficulty}\n"
        f"Expected patterns: {', '.join(context.pattern_keywords)}\n"
        f"Retrieved textbook context:\n{context.context}"
    )
