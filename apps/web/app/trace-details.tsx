import { WorkflowResponse } from "@/lib/client";

const NO_METADATA = "Không có metadata";

function formatSeconds(ms: number): string {
  return `${(ms / 1000).toFixed(1).replace(".", ",")} giây`;
}

function Row({ label, value }: { label: string; value: string | number }) {
  return <div><dt>{label}</dt><dd>{value}</dd></div>;
}

/** Technical record for the thesis demo; collapsed so it never competes with the answer. */
export function TraceDetails({ response }: { response: WorkflowResponse }) {
  const { trace } = response;
  const totalMs = trace.stageTimingsMs?.total;
  const route = trace.routeDecision?.route ?? ("route" in response ? response.route : "—");
  const cited = trace.citedEvidenceCount ?? (response.type === "ANSWER" ? response.citations.length : 0);
  const issues = trace.finalIssues?.length ? trace.finalIssues : trace.firstIssues;
  return (
    <details className="trace">
      <summary>Chi tiết xử lý{totalMs ? ` · ${formatSeconds(totalMs)}` : ""}</summary>
      <dl>
        <Row label="Trạng thái" value={response.type} />
        <Row label="Nhánh" value={route} />
        <Row label="Chiến lược truy xuất" value={trace.routeDecision?.retrievalStrategy ?? "—"} />
        <Row label="Lý do chọn nhánh" value={trace.routeDecision?.reason ?? "—"} />
        <Row label="Ứng viên retrieval" value={trace.candidateEvidenceCount ?? trace.evidenceCount ?? 0} />
        <Row label="Evidence gửi LLM" value={trace.selectedEvidenceCount ?? trace.evidenceCount ?? 0} />
        <Row label="Căn cứ được dẫn" value={cited} />
        <Row label="Kiểm chứng" value={trace.finalVerification ?? trace.firstVerification ?? "Không áp dụng"} />
        {issues?.length ? <Row label="Vấn đề kiểm chứng" value={issues.join(", ")} /> : null}
        <Row label="Sửa đáp án" value={trace.repairAttempted ? "Đã thử" : "Không"} />
        <Row label="Mức suy luận" value={trace.reasoningMode ?? "—"} />
        <Row label="Lượt gọi LLM" value={trace.providerCallCount ?? "—"} />
        <Row label="Tổng token (mọi lượt)" value={trace.providerTotalTokens ?? NO_METADATA} />
        <Row label="Prompt lớn nhất/lượt" value={trace.providerMaxPromptTokens ?? NO_METADATA} />
        <Row label="Token lớn nhất/lượt" value={trace.providerMaxTotalTokens ?? NO_METADATA} />
        {trace.providerCalls?.map((call, index) => (
          <Row
            key={index}
            label={`Lượt ${index + 1} · ${call.stage ?? "LLM"}`}
            value={`${call.promptTokens ?? "?"} vào / ${call.completionTokens ?? "?"} ra`}
          />
        ))}
        <Row label="Tổng thời gian" value={totalMs === undefined ? "—" : formatSeconds(totalMs)} />
        <Row label="Mã yêu cầu" value={response.requestId} />
      </dl>
    </details>
  );
}
