import linearEquations from "../../data/chunks/linear-equations-in-two-variables.json";
import quadraticEquations from "../../data/chunks/quadratic-equations.json";
import arithmeticProgression from "../../data/chunks/arithmetic-progression.json";
import financialPlanning from "../../data/chunks/financial-planning.json";
import probability from "../../data/chunks/probability.json";
import statistics from "../../data/chunks/statistics.json";

type ChapterChunkDefinition = {
  exercise_id: number;
  page_start: number;
  page_end: number;
  topics: string[];
  context: string;
};

type ChapterDefinition = {
  chapter: string;
  pdf_page_offset: number;
  chunks: ChapterChunkDefinition[];
};

export type PracticeChunk = {
  chapter: string;
  setNumber: number;
  pageStart: number;
  pageEnd: number;
  topics: string[];
  context: string;
};

const chapterDefinitions: ChapterDefinition[] = [
  linearEquations,
  quadraticEquations,
  arithmeticProgression,
  financialPlanning,
  probability,
  statistics,
];

export const practiceChunks: PracticeChunk[] = chapterDefinitions.flatMap(
  (definition) =>
    definition.chunks.map((chunk) => ({
      chapter: definition.chapter,
      setNumber: chunk.exercise_id,
      pageStart: chunk.page_start + definition.pdf_page_offset,
      pageEnd: chunk.page_end + definition.pdf_page_offset,
      topics: chunk.topics,
      context: chunk.context,
    })),
);

export function getPracticeChunk(
  chapter: string,
  exerciseId: number,
): PracticeChunk {
  const chunk = practiceChunks.find(
    (item) => item.chapter === chapter && item.setNumber === exerciseId,
  );
  if (!chunk) {
    throw new Error(
      `No textbook chunk exists for ${chapter}, exercise ${exerciseId}.`,
    );
  }
  return chunk;
}

export function getExerciseNumbers(chapter: string): number[] {
  return practiceChunks
    .filter((chunk) => chunk.chapter === chapter)
    .map((chunk) => chunk.setNumber);
}
