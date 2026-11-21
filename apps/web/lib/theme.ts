/**
 * Light/dark theme. The reader's choice is kept in this browser; with no choice saved, the operating system's
 * setting decides. `THEME_SCRIPT` runs in <head> before the first paint, so a page in dark mode never flashes light.
 */
export type Theme = "light" | "dark";

export const THEME_KEY = "edu-law-chat.theme";

export function isTheme(value: unknown): value is Theme {
  return value === "light" || value === "dark";
}

export function resolveTheme(saved: unknown, prefersDark: boolean): Theme {
  return isTheme(saved) ? saved : prefersDark ? "dark" : "light";
}

export function otherTheme(theme: Theme): Theme {
  return theme === "dark" ? "light" : "dark";
}

type KeyValueStore = Pick<Storage, "getItem" | "setItem">;

/** Blocked or private storage only means the choice is not remembered. */
export function saveTheme(storage: KeyValueStore | null, theme: Theme): boolean {
  try {
    if (!storage) return false;
    storage.setItem(THEME_KEY, theme);
    return true;
  } catch {
    return false;
  }
}

/** Same rule as `resolveTheme`, as a self-contained script for <head>; any failure keeps the light default. */
export const THEME_SCRIPT = `(function(){var d=document.documentElement;try{var t=localStorage.getItem(${JSON.stringify(THEME_KEY)});`
  + `if(t!=="light"&&t!=="dark")t=window.matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";`
  + `d.setAttribute("data-theme",t)}catch(e){d.setAttribute("data-theme","light")}})()`;
