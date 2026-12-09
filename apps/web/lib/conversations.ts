import { parseWorkflowResponse, QuestionContext, WorkflowResponse } from "./client";
import type { ErrorDisplay } from "./error-display";

/**
 * Conversation history kept in this browser only. The Query API does not remember conversations (each
 * question is answered on its own), so history is for reading back, never sent to the server.
 */
export type Turn = {
  id: number;
  question: string;
  context: QuestionContext;
  phase: "PENDING" | "DONE" | "FAILED" | "CANCELLED";
  response?: WorkflowResponse;
  failure?: ErrorDisplay;
};

export type Conversation = {
  id: string;
  title: string;
  createdAt: number;
  updatedAt: number;
  turns: Turn[];
};

export const STORAGE_KEY = "edu-law-chat.conversations.v1";
export const MAX_CONVERSATIONS = 50;
const TITLE_LENGTH = 80;

export function conversationTitle(question: string): string {
  const line = question.replace(/\s+/g, " ").trim();
  return line.length > TITLE_LENGTH ? `${line.slice(0, TITLE_LENGTH - 1).trimEnd()}…` : line;
}

/**
 * Editing a question in place (as in ChatGPT/Claude): the edited turn is replaced by `replacement` and every
 * later turn is dropped, since it was asked after the old question. An unknown id appends instead.
 */
export function replaceTurn(turns: Turn[], id: number, replacement: Turn): Turn[] {
  const index = turns.findIndex((turn) => turn.id === id);
  return index === -1 ? [...turns, replacement] : [...turns.slice(0, index), replacement];
}

/** A turn still waiting when the page closed cannot resume: the browser no longer holds its request. */
function settled(turn: Turn): Turn {
  return turn.phase === "PENDING" ? { ...turn, phase: "CANCELLED" } : turn;
}

export function upsertConversation(list: Conversation[], conversation: Conversation): Conversation[] {
  const next = [{ ...conversation, turns: conversation.turns.map(settled) }, ...list.filter((item) => item.id !== conversation.id)];
  return next.sort((left, right) => right.updatedAt - left.updatedAt).slice(0, MAX_CONVERSATIONS);
}

export function removeConversation(list: Conversation[], id: string): Conversation[] {
  return list.filter((item) => item.id !== id);
}

function fold(text: string): string {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D").toLowerCase();
}

/** Case- and accent-insensitive search over titles and every question of a conversation. */
export function filterConversations(list: Conversation[], query: string): Conversation[] {
  const needle = fold(query.trim());
  if (!needle) return list;
  return list.filter((item) => [item.title, ...item.turns.map((turn) => turn.question)].some((text) => fold(text).includes(needle)));
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function readContext(value: unknown): QuestionContext {
  if (!isRecord(value)) return {};
  const context: QuestionContext = {};
  if (typeof value.documentId === "string") context.documentId = value.documentId;
  if (typeof value.admissionYear === "number" && Number.isInteger(value.admissionYear)) context.admissionYear = value.admissionYear;
  return context;
}

function readFailure(value: unknown): ErrorDisplay | undefined {
  if (!isRecord(value)) return undefined;
  const { title, text, detail } = value;
  return typeof title === "string" && typeof text === "string" && typeof detail === "string" ? { title, text, detail } : undefined;
}

/** Stored data is untrusted: responses go through the same parser as live ones, and a bad turn is dropped. */
function readTurn(value: unknown): Turn | null {
  if (!isRecord(value) || typeof value.id !== "number" || typeof value.question !== "string" || !value.question.trim()) return null;
  const turn: Turn = { id: value.id, question: value.question, context: readContext(value.context), phase: "CANCELLED" };
  if (value.phase === "DONE") {
    try {
      return { ...turn, phase: "DONE", response: parseWorkflowResponse(value.response) };
    } catch {
      return null;
    }
  }
  if (value.phase === "FAILED") {
    const failure = readFailure(value.failure);
    return failure ? { ...turn, phase: "FAILED", failure } : null;
  }
  return turn;
}

function readConversation(value: unknown): Conversation | null {
  if (!isRecord(value) || typeof value.id !== "string" || !value.id || !Array.isArray(value.turns)) return null;
  const turns = value.turns.map(readTurn).filter((turn): turn is Turn => turn !== null);
  if (!turns.length) return null;
  const updatedAt = typeof value.updatedAt === "number" ? value.updatedAt : 0;
  return {
    id: value.id,
    title: typeof value.title === "string" && value.title.trim() ? value.title : conversationTitle(turns[0].question),
    createdAt: typeof value.createdAt === "number" ? value.createdAt : updatedAt,
    updatedAt,
    turns,
  };
}

export function parseConversations(raw: string | null): Conversation[] {
  if (!raw) return [];
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    return [];
  }
  if (!Array.isArray(value)) return [];
  const list = value.map(readConversation).filter((item): item is Conversation => item !== null);
  return list.sort((left, right) => right.updatedAt - left.updatedAt).slice(0, MAX_CONVERSATIONS);
}

type KeyValueStore = Pick<Storage, "getItem" | "setItem">;

/** Private windows and blocked site data can make storage throw; history then simply starts empty. */
export function loadConversations(storage: KeyValueStore | null): Conversation[] {
  try {
    return storage ? parseConversations(storage.getItem(STORAGE_KEY)) : [];
  } catch {
    return [];
  }
}

export function saveConversations(storage: KeyValueStore | null, list: Conversation[]): boolean {
  try {
    if (!storage) return false;
    storage.setItem(STORAGE_KEY, JSON.stringify(list.map((item) => ({ ...item, turns: item.turns.map(settled) }))));
    return true;
  } catch {
    return false;
  }
}
