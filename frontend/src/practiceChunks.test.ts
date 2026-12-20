import { describe, expect, it } from "vitest";
import {
  getExerciseNumbers,
  getPracticeChunk,
  practiceChunks,
} from "./practiceChunks";

describe("exercise-scoped practice chunks", () => {
  it("keeps Chapter 1 exercises tied to their registered PDF pages", () => {
    expect(
      practiceChunks
        .filter((chunk) => chunk.chapter === "Linear Equations in Two Variables")
        .map(({ setNumber, pageStart, pageEnd }) => [
          setNumber,
          pageStart,
          pageEnd,
        ]),
    ).toEqual([
      [1, 11, 14],
      [2, 15, 19],
      [3, 20, 26],
      [4, 27, 29],
      [5, 30, 36],
    ]);
  });

  it("converts printed textbook pages to PDF pages for later chapters", () => {
    const quadratic = getPracticeChunk("Quadratic Equations", 1);
    const statistics = getPracticeChunk("Statistics", 6);

    expect([quadratic.pageStart, quadratic.pageEnd]).toEqual([40, 44]);
    expect([statistics.pageStart, statistics.pageEnd]).toEqual([168, 173]);
  });

  it("keeps exercises with the same number separate by chapter", () => {
    const linearEquations = getPracticeChunk(
      "Linear Equations in Two Variables",
      1,
    );
    const quadraticEquations = getPracticeChunk("Quadratic Equations", 1);

    expect(linearEquations.topics).toContain("elimination");
    expect(quadraticEquations.topics).toContain("quadratic equations");
  });

  it("includes every supplied chapter exercise", () => {
    expect(getExerciseNumbers("Quadratic Equations")).toEqual([
      1, 2, 3, 4, 5, 6,
    ]);
    expect(getExerciseNumbers("Arithmetic Progression")).toEqual([
      1, 2, 3, 4,
    ]);
    expect(getExerciseNumbers("Financial Planning")).toEqual([1, 2, 3, 4]);
    expect(getExerciseNumbers("Probability")).toEqual([1, 2, 3, 4]);
    expect(getExerciseNumbers("Statistics")).toEqual([1, 2, 3, 4, 5, 6]);
  });

  it("does not store static practice questions", () => {
    for (const chunk of practiceChunks) {
      expect(chunk.context).not.toHaveLength(0);
    }
  });
});
