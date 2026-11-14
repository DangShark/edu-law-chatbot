import { ApiStatusError } from "./error-display";

export type Citation = {
  evidenceId: string;
  nodeId: string;
  documentId: string;
  documentNumber: string;
  hierarchyPath: string[];
  canonicalPage: number;
};

export type Trace = {
  clarificationRequired?: boolean;
  missingSlots?: string[];
  routeDecision?: {
    route: string;
    confidence: number;
    reason: string;
    retrievalStrategy?: "HYBRID_ONLY" | "HIERARCHICAL_ONLY" | "BOTH" | "NOT_APPLICABLE" | null;
  } | null;
  evidenceCount?: number;
  evidenceIds?: string[];
  candidateEvidenceCount?: number;
  selectedEvidenceCount?: number;
  citedEvidenceCount?: number;
  reasoningMode?: "FAST" | "DEEP" | "FAST_TO_DEEP" | null;
  stageTimingsMs?: Record<string, number>;
  providerCallCount?: number;
  providerPromptTokens?: number | null;
  providerCompletionTokens?: number | null;
  providerReasoningTokens?: number | null;
  providerTotalTokens?: number | null;
  providerMaxPromptTokens?: number | null;
  providerMaxTotalTokens?: number | null;
  providerCalls?: {
    stage: string | null;
    elapsedMs: number;
    promptTokens: number | null;
    completionTokens: number | null;
    totalTokens: number | null;
  }[];
  firstVerification?: string | null;
  firstIssues?: string[];
  repairEligible?: boolean;
  repairAttempted?: boolean;
  finalVerification?: string | null;
  finalIssues?: string[];
};

type Common = { requestId: string; trace: Trace };
export type MissingFact = { name: string; question: string };
export type WorkflowResponse =
  | (Common & { type: "ANSWER"; answerMode: "GROUNDED"; route: "HYBRID_RAG" | "HIERARCHICAL_RAG"; answer: string; citations: Citation[] })
  | (Common & { type: "CLARIFICATION"; question: string; missingSlots: string[]; missingFacts?: MissingFact[] })
  | (Common & { type: "GENERAL_ANSWER"; answerMode: "GENERAL_KNOWLEDGE"; route: "GENERAL_LLM"; answer: string; notice: string; citations: [] })
  | (Common & { type: "ABSTENTION"; answerMode: "INSUFFICIENT_EVIDENCE"; route: "HYBRID_RAG" | "HIERARCHICAL_RAG"; reason: string; citations: [] })
  | (Common & { type: "ERROR"; code: string; message: string });

export type QuestionContext = {
  subject?: string;
  program?: string;
  documentId?: string;
  cohortCode?: string;
  admissionYear?: number;
  period?: string;
};

export type Source = {
  nodeId: string;
  documentId: string;
  documentNumber: string;
  documentTitle: string;
  hierarchyPath: string[];
  excerpt: string;
  canonicalPageStart: number;
  canonicalPageEnd: number;
  coveredNodeIds: string[];
};

function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("Phản hồi không hợp lệ.");
  return value as Record<string, unknown>;
}

function string(value: unknown): string {
  if (typeof value !== "string" || !value) throw new Error("Phản hồi không hợp lệ.");
  return value;
}

function strings(value: unknown): string[] {
  if (!Array.isArray(value) || !value.every((item) => typeof item === "string")) throw new Error("Phản hồi không hợp lệ.");
  return value;
}

function citations(value: unknown): Citation[] {
  if (!Array.isArray(value)) throw new Error("Phản hồi không hợp lệ.");
  return value.map((raw) => {
    const citation = record(raw);
    if (typeof citation.canonicalPage !== "number" || citation.canonicalPage < 1) throw new Error("Trang nguồn không hợp lệ.");
    return {
      evidenceId: string(citation.evidenceId),
      nodeId: string(citation.nodeId),
      documentId: string(citation.documentId),
      documentNumber: string(citation.documentNumber),
      hierarchyPath: strings(citation.hierarchyPath),
      canonicalPage: citation.canonicalPage,
    };
  });
}

function groundedRoute(value: unknown): "HYBRID_RAG" | "HIERARCHICAL_RAG" {
  if (value === "HYBRID_RAG" || value === "STANDARD_RAG") return "HYBRID_RAG";
  if (value === "HIERARCHICAL_RAG") return value;
  throw new Error("Chế độ trả lời không hợp lệ.");
}

export function parseWorkflowResponse(raw: unknown): WorkflowResponse {
  const value = record(raw);
  const common = { requestId: string(value.requestId), trace: record(value.trace) as Trace };
  if (value.type === "ANSWER") {
    if (value.answerMode !== "GROUNDED") throw new Error("Chế độ trả lời không hợp lệ.");
    const route = groundedRoute(value.route);
    const refs = citations(value.citations);
    if (!refs.length) throw new Error("Câu trả lời thiếu nguồn.");
    return { ...common, type: "ANSWER", answerMode: "GROUNDED", route, answer: string(value.answer), citations: refs };
  }
  if (value.type === "CLARIFICATION") {
    const missingSlots = strings(value.missingSlots);
    let missingFacts: MissingFact[] | undefined;
    if (value.missingFacts !== undefined) {
      if (!Array.isArray(value.missingFacts) || value.missingFacts.length > 6) throw new Error("Dữ kiện cần bổ sung không hợp lệ.");
      missingFacts = value.missingFacts.map((raw) => {
        const fact = record(raw);
        const name = string(fact.name).trim();
        const question = string(fact.question).trim();
        if (!name || name.length > 120 || !question || question.length > 500) throw new Error("Dữ kiện cần bổ sung không hợp lệ.");
        return { name, question };
      });
    }
    if (!missingSlots.length && !missingFacts?.length) throw new Error("Thiếu trường cần làm rõ.");
    return { ...common, type: "CLARIFICATION", question: string(value.question), missingSlots, ...(missingFacts ? { missingFacts } : {}) };
  }
  if (value.type === "GENERAL_ANSWER") {
    if (value.answerMode !== "GENERAL_KNOWLEDGE" || value.route !== "GENERAL_LLM" || citations(value.citations).length) throw new Error("Nguồn không hợp lệ cho câu trả lời chung.");
    return { ...common, type: "GENERAL_ANSWER", answerMode: "GENERAL_KNOWLEDGE", route: "GENERAL_LLM", answer: string(value.answer), notice: string(value.notice), citations: [] };
  }
  if (value.type === "ABSTENTION") {
    if (value.answerMode !== "INSUFFICIENT_EVIDENCE" || citations(value.citations).length) throw new Error("Từ chối không hợp lệ.");
    return { ...common, type: "ABSTENTION", answerMode: "INSUFFICIENT_EVIDENCE", route: groundedRoute(value.route), reason: string(value.reason), citations: [] };
  }
  if (value.type === "ERROR") return { ...common, type: "ERROR", code: string(value.code), message: string(value.message) };
  throw new Error("Loại phản hồi không được hỗ trợ.");
}

export type SseEvent = { event: string; data: unknown };

export class SseDecoder {
  private buffer = "";

  push(chunk: string): SseEvent[] {
    this.buffer = (this.buffer + chunk).replace(/\r\n/g, "\n");
    const events: SseEvent[] = [];
    let end = this.buffer.indexOf("\n\n");
    while (end !== -1) {
      const frame = this.buffer.slice(0, end);
      this.buffer = this.buffer.slice(end + 2);
      const event = frame.split("\n").find((line) => line.startsWith("event: "))?.slice(7);
      const data = frame.split("\n").filter((line) => line.startsWith("data: ")).map((line) => line.slice(6)).join("\n");
      if (event && data) events.push({ event, data: JSON.parse(data) as unknown });
      end = this.buffer.indexOf("\n\n");
    }
    return events;
  }
}

export async function streamAnswer(
  question: string,
  context: QuestionContext,
  onEvent: (event: SseEvent) => void,
  signal?: AbortSignal,
): Promise<WorkflowResponse> {
  const response = await fetch("/api/v1/answer-streams", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, context }),
    signal,
  });
  if (!response.ok || !response.body) throw new ApiStatusError(response.status);
  const reader = response.body.getReader();
  const decoder = new SseDecoder();
  const utf8 = new TextDecoder();
  let result: WorkflowResponse | undefined;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    for (const event of decoder.push(utf8.decode(value, { stream: true }))) {
      onEvent(event);
      if (event.event === "done") result = parseWorkflowResponse(event.data);
    }
  }
  if (!result) throw new Error("Luồng phản hồi kết thúc trước khi hoàn tất.");
  return result;
}

export async function fetchSource(citation: Citation, signal?: AbortSignal): Promise<Source> {
  const path = `/api/v1/sources/${encodeURIComponent(citation.documentId)}/nodes/${encodeURIComponent(citation.nodeId)}`;
  const response = await fetch(path, { signal });
  if (!response.ok) throw new Error("Không tải được nguồn trích dẫn.");
  const value = record(await response.json());
  if (value.nodeId !== citation.nodeId || value.documentId !== citation.documentId) throw new Error("Nguồn trả về không khớp trích dẫn.");
  return value as Source;
}
