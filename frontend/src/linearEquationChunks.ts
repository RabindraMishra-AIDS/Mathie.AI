export type PracticeChunk = {
  setNumber: number;
  pageStart: number;
  pageEnd: number;
  topics: string[];
  context: string;
};

export const linearEquationChunks: PracticeChunk[] = [
  {
    setNumber: 1,
    pageStart: 11,
    pageEnd: 14,
    topics: ["linear equations", "simultaneous equations", "elimination"],
    context:
      "General form: ax + by + c = 0, where a and b are not both zero. For simultaneous equations, eliminate one variable by making its coefficients opposites, or write one variable in terms of the other and substitute.",
  },
  {
    setNumber: 2,
    pageStart: 15,
    pageEnd: 19,
    topics: ["linear graphs", "ordered pairs", "graphical method"],
    context:
      "A graph of a linear equation in two variables is a straight line. An ordered pair satisfying the equation represents a point on that line. The point of intersection of two lines is the solution of the simultaneous equations.",
  },
  {
    setNumber: 3,
    pageStart: 20,
    pageEnd: 26,
    topics: ["determinants", "Cramer's rule", "simultaneous equations"],
    context:
      "For a determinant |a b; c d|, its value is ad - bc. Write equations as a₁x + b₁y = c₁ and a₂x + b₂y = c₂. Then D = |a₁ b₁; a₂ b₂|, Dx = |c₁ b₁; c₂ b₂|, Dy = |a₁ c₁; a₂ c₂|, x = Dx/D, and y = Dy/D.",
  },
  {
    setNumber: 4,
    pageStart: 27,
    pageEnd: 29,
    topics: ["equations reducible to linear form", "substitution"],
    context:
      "Create new variables by replacing repeated expressions, then solve the resulting linear equations. For fractions, the denominator cannot be zero. In the source examples, m = 1/x and n = 1/y, or a = 1/(x - y) and b = 1/(x + y).",
  },
  {
    setNumber: 5,
    pageStart: 30,
    pageEnd: 36,
    topics: ["applications", "word problems", "simultaneous equations"],
    context:
      "Define the unknown quantities first, translate each condition into one equation, solve the pair, and interpret the variables in the stated situation. For a rectangle with length x and breadth y, the source uses 2(x + y) for the perimeter.",
  },
];

export function getPracticeChunk(setNumber: number): PracticeChunk {
  const chunk = linearEquationChunks.find((item) => item.setNumber === setNumber);
  if (!chunk) {
    throw new Error(`No textbook chunk exists for practice set ${setNumber}.`);
  }
  return chunk;
}
