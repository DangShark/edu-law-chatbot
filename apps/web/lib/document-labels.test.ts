import { describe, expect, it } from "vitest";
import { citationProvision, documentDisplayName } from "./document-labels";

describe("citationProvision", () => {
  it("starts at the article and keeps deeper levels", () => {
    expect(
      citationProvision(
        ["3626/QĐ-ĐHQGHN", "Quy chế đính kèm", "Chương III", "Điều 17", "Khoản 2", "Điểm a"],
        "3626/QĐ-ĐHQGHN",
      ),
    ).toBe("Điều 17, Khoản 2, Điểm a");
  });

  it("keeps a path that has no article", () => {
    expect(citationProvision(["3626/QĐ-ĐHQGHN", "Quy chế đính kèm", "Chương III"], "3626/QĐ-ĐHQGHN")).toBe("Chương III");
  });

  it("falls back to the document number when the path is only the document", () => {
    expect(citationProvision(["3626/QĐ-ĐHQGHN"], "3626/QĐ-ĐHQGHN")).toBe("3626/QĐ-ĐHQGHN");
  });
});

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
