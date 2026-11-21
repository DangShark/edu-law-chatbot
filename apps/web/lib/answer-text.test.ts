import { describe, expect, it } from "vitest";
import type { Citation } from "./client";
import { numberCitations } from "./answer-text";

function citation(evidenceId: string, nodeId = `node-${evidenceId}`): Citation {
  return {
    evidenceId,
    nodeId,
    documentId: "vnu_qd_3626_2022",
    documentNumber: "3626/QĐ-ĐHQGHN",
    hierarchyPath: ["Điều 5"],
    canonicalPage: 5,
  };
}

describe("numberCitations", () => {
  it("numbers by first appearance in the answer, not by evidence id", () => {
    const numbered = numberCitations("Ý [E7]. Ý [E2]. Lại [E7].", [citation("E2"), citation("E7")]);
    expect(numbered.map((item) => [item.number, item.citation.evidenceId])).toEqual([
      [1, "E7"],
      [2, "E2"],
    ]);
  });

  it("gives one number to all nodes of the same evidence", () => {
    const numbered = numberCitations("Ý [E1].", [citation("E1", "a"), citation("E1", "b")]);
    expect(numbered.map((item) => item.number)).toEqual([1, 1]);
  });

  it("still lists a citation the answer text never marks", () => {
    const numbered = numberCitations("Ý [E2].", [citation("E1"), citation("E2")]);
    expect(numbered.map((item) => [item.number, item.citation.evidenceId])).toEqual([
      [1, "E2"],
      [2, "E1"],
    ]);
  });
});
