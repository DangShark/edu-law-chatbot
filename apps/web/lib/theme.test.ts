import { describe, expect, it } from "vitest";
import { otherTheme, resolveTheme, saveTheme, THEME_KEY, THEME_SCRIPT } from "./theme";

function runScript(saved: string | null, prefersDark: boolean, storageThrows = false): string | null {
  const attributes = new Map<string, string>();
  const document = { documentElement: { setAttribute: (name: string, value: string) => void attributes.set(name, value) } };
  const localStorage = { getItem: (key: string) => { if (storageThrows) throw new Error("blocked"); return key === THEME_KEY ? saved : null; } };
  const window = { matchMedia: () => ({ matches: prefersDark }) };
  new Function("document", "localStorage", "window", THEME_SCRIPT)(document, localStorage, window);
  return attributes.get("data-theme") ?? null;
}

describe("resolveTheme", () => {
  it("prefers a saved choice, else the system setting", () => {
    expect(resolveTheme("dark", false)).toBe("dark");
    expect(resolveTheme("light", true)).toBe("light");
    expect(resolveTheme(null, true)).toBe("dark");
    expect(resolveTheme("blue", false)).toBe("light");
  });

  it("toggles between the two themes", () => {
    expect(otherTheme("light")).toBe("dark");
    expect(otherTheme("dark")).toBe("light");
  });
});

describe("THEME_SCRIPT", () => {
  it("applies the same rule as resolveTheme before the page paints", () => {
    for (const saved of ["light", "dark", null, "blue"]) {
      for (const prefersDark of [true, false]) {
        expect(runScript(saved, prefersDark)).toBe(resolveTheme(saved, prefersDark));
      }
    }
  });

  it("falls back to light when storage is blocked", () => {
    expect(runScript("dark", true, true)).toBe("light");
  });
});

describe("saveTheme", () => {
  it("stores the choice and survives a throwing or missing storage", () => {
    const data = new Map<string, string>();
    expect(saveTheme({ getItem: (key) => data.get(key) ?? null, setItem: (key, value) => void data.set(key, value) }, "dark")).toBe(true);
    expect(data.get(THEME_KEY)).toBe("dark");
    expect(saveTheme({ getItem: () => null, setItem: () => { throw new Error("blocked"); } }, "dark")).toBe(false);
    expect(saveTheme(null, "light")).toBe(false);
  });
});
