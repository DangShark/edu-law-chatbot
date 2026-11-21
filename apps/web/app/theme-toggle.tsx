"use client";

import { isTheme, otherTheme, saveTheme } from "@/lib/theme";
import { MoonIcon, SunIcon } from "./icons";

function storage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

/**
 * The theme lives only on <html data-theme>, set before paint by THEME_SCRIPT. The button holds no React state
 * (CSS shows the sun or the moon), so server and client markup are identical and hydration never re-renders the
 * page, which would reset fields a reader filled in before hydration finished.
 */
export function ThemeToggle() {
  function toggle() {
    const root = document.documentElement;
    const current = root.getAttribute("data-theme");
    const next = otherTheme(isTheme(current) ? current : "light");
    root.setAttribute("data-theme", next);
    saveTheme(storage(), next);
  }

  return (
    <button type="button" className="icon-button theme-toggle" aria-label="Đổi giao diện sáng/tối" title="Đổi giao diện sáng/tối" onClick={toggle}>
      <MoonIcon className="theme-icon-moon" />
      <SunIcon className="theme-icon-sun" />
    </button>
  );
}
