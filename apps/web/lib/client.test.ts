import { describe, expect, it } from "vitest";

import { parseWorkflowResponse, SseDecoder } from "./client";

describe("parseWorkflowResponse", () => {
  it("accepts missing facts outside the legacy slots and preserves legacy shape", () => {
    const base = { type: "CLARIFICATION", requestId: "facts", question: "GPA?", trace: {} };
    const missingFacts = [{ name: "GPA", question: "GPA của bạn là bao nhiêu?" }];
    expect(parseWorkflowResponse({ ...base, missingSlots: [], missingFacts })).toEqual({
      ...base, missingSlots: [], missingFacts,
    });
    expect(parseWorkflowResponse({ ...base, missingSlots: ["COHORT"] })).not.toHaveProperty("missingFacts");
    for (const facts of [[], [{ name: "GPA" }], [{ name: "", question: "?" }], Array(7).fill(missingFacts[0])]) {
      expect(() => parseWorkflowResponse({ ...base, missingSlots: [], missingFacts: facts })).toThrow();
    }
  });
  it("accepts a grounded answer with trusted citation fields", () => {
    const response = parseWorkflowResponse({
      type: "ANSWER",
      requestId: "req-1",
      answerMode: "GROUNDED",
      route: "STANDARD_RAG",
      answer: "Điều kiện X.",
      citations: [
        {
          evidenceId: "E1",
          nodeId: "node-1",
          documentId: "vnu_qd_3626_2022",
          documentNumber: "3626/2022",
          hierarchyPath: ["Điều 5"],
          canonicalPage: 5,
        },
      ],
      trace: {
        candidateEvidenceCount: 101,
        selectedEvidenceCount: 12,
        citedEvidenceCount: 1,
        reasoningMode: "FAST",
        providerCallCount: 3,
        providerTotalTokens: 4200,
        stageTimingsMs: { total: 8500 },
      },
    });

    expect(response.type).toBe("ANSWER");
    if (response.type === "ANSWER") {
      expect(response.route).toBe("HYBRID_RAG");
      expect(response.citations[0].canonicalPage).toBe(5);
      expect(response.trace.candidateEvidenceCount).toBe(101);
      expect(response.trace.selectedEvidenceCount).toBe(12);
      expect(response.trace.providerTotalTokens).toBe(4200);
    }
  });

  it("rejects general answers with a citation", () => {
    expect(() =>
      parseWorkflowResponse({
        type: "GENERAL_ANSWER",
        requestId: "req-2",
        answerMode: "GENERAL_KNOWLEDGE",
        route: "GENERAL_LLM",
        answer: "Chung",
        notice: "Không dùng nguồn ĐHQGHN",
        citations: [{ nodeId: "invented" }],
        trace: {},
      }),
    ).toThrow();
  });
});

describe("SseDecoder", () => {
  it("handles chunk boundaries and named events", () => {
    const decoder = new SseDecoder();
    expect(decoder.push('event: del')).toEqual([]);
    expect(decoder.push('ta\r\ndata: {"text":"Xin')).toEqual([]);
    expect(decoder.push(' chào"}\r\n\r\n')).toEqual([
      { event: "delta", data: { text: "Xin chào" } },
    ]);
  });

  it("handles a CRLF boundary split between chunks", () => {
    const decoder = new SseDecoder();
    expect(decoder.push('event: done\r')).toEqual([]);
    expect(decoder.push('\ndata: {"type":"ERROR"}\r')).toEqual([]);
    expect(decoder.push('\n\r\n')).toEqual([{ event: "done", data: { type: "ERROR" } }]);
  });
});
