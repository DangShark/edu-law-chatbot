import { describe, expect, it } from "vitest";
import {
  Conversation, conversationTitle, filterConversations, loadConversations, MAX_CONVERSATIONS,
  parseConversations, removeConversation, replaceTurn, saveConversations, STORAGE_KEY, Turn, upsertConversation,
} from "./conversations";
import type { WorkflowResponse } from "./client";

const answer: Extract<WorkflowResponse, { type: "ANSWER" }> = {
  type: "ANSWER", requestId: "r-1", answerMode: "GROUNDED", route: "HYBRID_RAG", answer: "Được [E1].",
  citations: [{ evidenceId: "E1", nodeId: "n-1", documentId: "vnu_qd_3626_2022", documentNumber: "3626/QĐ-ĐHQGHN", hierarchyPath: ["Điều 5"], canonicalPage: 5 }],
  trace: {},
};

function turn(id: number, change: Partial<Turn> = {}): Turn {
  return { id, question: `Câu hỏi ${id}`, context: {}, phase: "DONE", response: structuredClone(answer), ...change };
}

function conversation(id: string, updatedAt: number, turns: Turn[] = [turn(1)]): Conversation {
  return { id, title: conversationTitle(turns[0].question), createdAt: updatedAt, updatedAt, turns };
}

function memoryStorage(initial: Record<string, string> = {}) {
  const data = new Map(Object.entries(initial));
  return { getItem: (key: string) => data.get(key) ?? null, setItem: (key: string, value: string) => void data.set(key, value), data };
}

describe("conversationTitle", () => {
  it("is the first question on one line, cut with an ellipsis", () => {
    expect(conversationTitle("  Điểm B+\nlà bao nhiêu?  ")).toBe("Điểm B+ là bao nhiêu?");
    const long = conversationTitle("a".repeat(200));
    expect(long).toHaveLength(80);
    expect(long.endsWith("…")).toBe(true);
  });
});

describe("upsertConversation / removeConversation", () => {
  it("keeps the newest first, replaces by id and caps the list", () => {
    let list: Conversation[] = [];
    for (let index = 0; index < MAX_CONVERSATIONS + 5; index += 1) list = upsertConversation(list, conversation(`c-${index}`, index));
    expect(list).toHaveLength(MAX_CONVERSATIONS);
    expect(list[0].id).toBe(`c-${MAX_CONVERSATIONS + 4}`);
    list = upsertConversation(list, conversation("c-10", 999));
    expect(list[0].id).toBe("c-10");
    expect(list.filter((item) => item.id === "c-10")).toHaveLength(1);
    expect(removeConversation(list, "c-10").some((item) => item.id === "c-10")).toBe(false);
  });

  it("stores a still-pending turn as stopped", () => {
    const [saved] = upsertConversation([], conversation("c", 1, [turn(1), turn(2, { phase: "PENDING", response: undefined })]));
    expect(saved.turns.map((item) => item.phase)).toEqual(["DONE", "CANCELLED"]);
  });
});

describe("filterConversations", () => {
  it("matches titles and later questions without accents or case", () => {
    const list = [
      conversation("a", 2, [turn(1, { question: "Điều kiện tốt nghiệp?" })]),
      conversation("b", 1, [turn(1, { question: "Học phí" }), turn(2, { question: "Đăng ký học lại thế nào?" })]),
    ];
    expect(filterConversations(list, "tot nghiep").map((item) => item.id)).toEqual(["a"]);
    expect(filterConversations(list, "DANG KY").map((item) => item.id)).toEqual(["b"]);
    expect(filterConversations(list, "  ")).toHaveLength(2);
  });
});

describe("parseConversations", () => {
  it("round-trips through storage", () => {
    const storage = memoryStorage();
    const list = [conversation("c", 5, [turn(1, { context: { documentId: "vnu_qd_3626_2022", admissionYear: 2022 } })])];
    expect(saveConversations(storage, list)).toBe(true);
    expect(loadConversations(storage)).toEqual(list);
  });

  it("drops turns whose stored response would not pass the live parser", () => {
    const tampered = { ...answer, citations: [] };
    const raw = JSON.stringify([
      { id: "c", title: "x", createdAt: 1, updatedAt: 1, turns: [{ id: 1, question: "Q", context: {}, phase: "DONE", response: tampered }, { id: 2, question: "Q2", context: {}, phase: "DONE", response: answer }] },
      { id: "empty", title: "y", createdAt: 1, updatedAt: 2, turns: [{ id: 1, question: "Q", context: {}, phase: "DONE", response: tampered }] },
    ]);
    const list = parseConversations(raw);
    expect(list.map((item) => item.id)).toEqual(["c"]);
    expect(list[0].turns.map((item) => item.id)).toEqual([2]);
  });

  it("keeps only known context fields and a well-formed failure", () => {
    const raw = JSON.stringify([{ id: "c", title: "t", createdAt: 1, updatedAt: 1, turns: [
      { id: 1, question: "Q", context: { documentId: "vnu_qd_5115_2014", admissionYear: "2014", injected: "x" }, phase: "FAILED", failure: { title: "T", text: "X", detail: "HTTP 503" } },
      { id: 2, question: "Q2", context: {}, phase: "FAILED", failure: { title: 1 } },
    ] }]);
    const [item] = parseConversations(raw);
    expect(item.turns).toEqual([
      { id: 1, question: "Q", context: { documentId: "vnu_qd_5115_2014" }, phase: "FAILED", failure: { title: "T", text: "X", detail: "HTTP 503" } },
    ]);
  });

  it("returns no history for corrupt data or a throwing storage", () => {
    expect(parseConversations("{not json")).toEqual([]);
    expect(parseConversations(JSON.stringify({ id: "c" }))).toEqual([]);
    expect(loadConversations(memoryStorage({ [STORAGE_KEY]: "[1, null, \"x\"]" }))).toEqual([]);
    const broken = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); } };
    expect(loadConversations(broken)).toEqual([]);
    expect(saveConversations(broken, [])).toBe(false);
    expect(loadConversations(null)).toEqual([]);
  });
});

describe("replaceTurn", () => {
  it("replaces the edited turn in place and drops the turns asked after it", () => {
    const edited = turn(9, { question: "Câu đã sửa", phase: "PENDING", response: undefined });
    const turns = [turn(1), turn(2), turn(3)];
    expect(replaceTurn(turns, 2, edited).map((item) => item.id)).toEqual([1, 9]);
    expect(replaceTurn(turns, 3, edited).map((item) => item.question)).toEqual(["Câu hỏi 1", "Câu hỏi 2", "Câu đã sửa"]);
    expect(replaceTurn(turns, 1, edited)).toEqual([edited]);
    expect(turns.map((item) => item.id)).toEqual([1, 2, 3]);
  });

  it("appends when the edited turn is no longer shown", () => {
    expect(replaceTurn([turn(1)], 7, turn(8)).map((item) => item.id)).toEqual([1, 8]);
  });
});
