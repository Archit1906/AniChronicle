"use client";
import { useEffect, useState } from "react";
import { Moon, Sun, Monitor } from "lucide-react";

export type Theme = "system" | "light" | "dark";
export function applyTheme(theme: Theme) {
  try {
    localStorage.setItem("ani-theme", theme);
  } catch {
    /* browser storage can be unavailable */
  }
  document.documentElement.dataset.preference = theme;
  document.documentElement.dataset.theme =
    theme === "system"
      ? matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light"
      : theme;
  window.dispatchEvent(new Event("ani-theme"));
}
export function ThemeSwitcher({ compact = false, onChange, disabled = false }: { compact?: boolean; onChange?: (theme:Theme)=>void; disabled?:boolean }) {
  const [theme, setTheme] = useState<Theme>("system");
  useEffect(() => {
    const sync = () => {
      const value = document.documentElement.dataset.preference;
      setTheme(value === "light" || value === "dark" ? value : "system");
    };
    const media = matchMedia("(prefers-color-scheme: dark)");
    const changeSystem = () => {
      if (document.documentElement.dataset.preference === "system")
        applyTheme("system");
    };
    const initial = () => sync();
    initial();
    window.addEventListener("ani-theme", sync);
    media.addEventListener("change", changeSystem);
    return () => {
      window.removeEventListener("ani-theme", sync);
      media.removeEventListener("change", changeSystem);
    };
  }, []);
  const choose = (value: Theme) => { if (onChange) onChange(value); else applyTheme(value); };
  const modes = [
    { value: "light", label: "Light", Icon: Sun },
    { value: "dark", label: "Dark", Icon: Moon },
    { value: "system", label: "System", Icon: Monitor },
  ] as const;
  if (compact)
    return (
      <details className="menu">
        <summary className="icon-btn" aria-label="Theme" title="Theme">
          {theme === "light" ? (
            <Sun size={20} />
          ) : theme === "dark" ? (
            <Moon size={20} />
          ) : (
            <Monitor size={20} />
          )}
        </summary>
        <div className="menu-panel">
          {modes.map(({ value, label, Icon }) => (
            <button
              type="button"
              className="menu-option"
              aria-pressed={theme === value}
              disabled={disabled}
              onClick={(event) => {
                choose(value);
                event.currentTarget.closest("details")?.removeAttribute("open");
              }}
              key={value}
            >
              <Icon size={18} />
              {label}
              {theme === value && <span className="check">✓</span>}
            </button>
          ))}
        </div>
      </details>
    );
  return (
    <div className="segments" aria-label="Appearance">
      {modes.map(({ value, label, Icon }) => (
        <button
          type="button"
          className={`btn ${theme === value ? "selected" : ""}`}
          aria-pressed={theme === value}
          key={value}
          onClick={() => choose(value)}
          disabled={disabled}
        >
          <Icon size={18} />
          {label}
        </button>
      ))}
    </div>
  );
}
