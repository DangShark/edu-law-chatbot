import { describe, expect, it } from "vitest";
import { documentDisplayName } from "./document-labels";

describe("documentDisplayName", () => {
  it("adds the trusted year to a locked decision number", () => {
    expect(documentDisplayName("vnu_qd_3079_2010", "3079/QĐ-ĐHQGHN")).toBe(
      "Quy chế 3079/QĐ-ĐHQGHN (2010)",
    );
  });

  it("does not duplicate a year already present in the number", () => {
    expect(documentDisplayName("vnu_qd_3626_2022", "3626/2022")).toBe(
      "Quy chế 3626/2022",
    );
  });

  it("does not infer labels for documents outside the locked corpus", () => {
    expect(documentDisplayName("other", "Văn bản A")).toBe("Văn bản A");
  });
});
