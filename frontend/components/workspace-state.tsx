"use client";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import {
  addPreviewUnit,
  changeUnits,
  createPreviewEntry,
  currentSession,
  orderedUnits,
  startPreviewSession,
  updateUnit,
  validRating,
  type Activity,
  type EntryStatus,
  type PreviewData,
  type PreviewEntry,
  type Scenario,
  type Title,
  type UnitKind,
} from "../lib/workspace-model";
import { AlertCircle, Check, X } from "lucide-react";
import { ErrorState, Skeleton } from "./ui";

type State = {
  data: PreviewData | null;
  scenario: Scenario;
  setScenario: (value: Scenario) => void;
  add: (title: Title, status?: EntryStatus) => void;
  edit: (
    id: string,
    fields: Partial<Pick<PreviewEntry, "status" | "rating" | "private_notes">>,
  ) => void;
  remove: (id: string) => void;
  next: (id: string) => void;
  log: (
    id: string,
    kind: UnitKind,
    label: string,
    date: string | null,
    mode: "single" | "range" | "correct",
  ) => void;
  startPass: (id: string) => void;
  notify: (text: string) => void;
};
const Context = createContext<State | null>(null);
export function useWorkspace() {
  const value = useContext(Context);
  if (!value) throw new Error("Workspace context required");
  return value;
}
const uuid = () => crypto.randomUUID();
export default function WorkspaceState({
  seed,
  children,
}: {
  seed: PreviewData | null;
  children: ReactNode;
}) {
  const [data, setData] = useState(seed);
  const [scenario, setScenarioValue] = useState<Scenario>("ready");
  const [message, setMessage] = useState("");
  useEffect(() => {
    if (!message) return;
    const timer = setTimeout(() => setMessage(""), 5000);
    return () => clearTimeout(timer);
  }, [message]);
  const router = useRouter();
  function setScenario(value: Scenario) {
    setScenarioValue(value);
  }
  const visible = scenario === "empty" && data ? { ...data, entries: [], activity: [] } : data;
  function notify(text: string) {
    setMessage(text);
  }
  function add(title: Title, status: EntryStatus = "planned") {
    if (!visible) return;
    if (visible.entries.some((entry) => entry.title.title_id === title.title_id)) {
      notify("This title is already in your preview library.");
      router.push(`/title/${title.title_id}`);
      return;
    }
    const entry = createPreviewEntry(
      title,
      status,
      uuid(),
      uuid(),
      orderedUnits(title, () => uuid()),
    );
    setData((previous) => {
      const base = scenario === "empty" && previous ? { ...previous, entries: [], activity: [] } : previous;
      if (base?.entries.some(entry => entry.title.title_id === title.title_id)) return base;
      return base
        ? {
            ...base,
            titles: base.titles.some(
              (item) => item.title_id === title.title_id,
            )
              ? base.titles
              : [...base.titles, title],
            entries: [...base.entries, entry],
          }
        : null;
    });
    setScenarioValue("ready");
    notify("Added to this session’s development preview.");
    router.push(`/title/${title.title_id}`);
  }
  function edit(
    id: string,
    fields: Partial<Pick<PreviewEntry, "status" | "rating" | "private_notes">>,
  ) {
    if (fields.rating !== undefined && !validRating(fields.rating)) {
      notify("Choose a rating from 0 to 10 in half-point steps.");
      return;
    }
    setData((previous) =>
      previous
        ? {
            ...previous,
            entries: previous.entries.map((entry) =>
              entry.entry_id === id
                ? { ...entry, ...fields, revision: entry.revision + 1 }
                : entry,
            ),
          }
        : null,
    );
    notify("Preview updated on this page. No server write.");
  }
  function remove(id: string) {
    setData((previous) =>
      previous
        ? {
            ...previous,
            entries: previous.entries.filter((entry) => entry.entry_id !== id),
            activity: previous.activity.filter(
              (event) => event.entry_id !== id,
            ),
          }
        : null,
    );
    notify("Removed from the development preview.");
    router.push("/dashboard");
  }
  function applyLog(
    id: string,
    kind: UnitKind,
    label: string,
    date: string | null,
    mode: "single" | "range" | "correct",
  ) {
    const entry = data?.entries.find((item) => item.entry_id === id);
    if (!entry) return;
    if (entry.status === "completed" || entry.status === "dropped") {
      notify(
        "Start another session or change the title status before logging.",
      );
      return;
    }
    const units = currentSession(entry).units;
    const selected = units.find(
      (item) => item.unit_kind === kind && item.display_label === label,
    );
    let updated = entry;
    if (mode === "range") {
      if (!selected) {
        notify(
          "Choose an explicitly ordered existing unit for a sequential range.",
        );
        return;
      }
      if (
        !units.some(
          (item) =>
            item.unit_kind === kind &&
            !item.is_extra &&
            item.order_key <= selected.order_key &&
            item.state !== "completed",
        )
      ) {
        notify("All units in that range are already completed.");
        return;
      }
      updated = changeUnits(
        entry,
        units.map((item) =>
          item.unit_kind === kind &&
          !item.is_extra &&
          item.order_key <= selected.order_key
            ? { ...item, state: "completed" }
            : item,
        ),
      );
    } else if (mode === "correct") {
      if (!selected || selected.state !== "completed") {
        notify("Choose an existing completed unit to correct.");
        return;
      }
      updated = updateUnit(entry, selected.unit_id, "unlogged");
    } else {
      updated = addPreviewUnit(entry, label, kind, uuid());
    }
    if (updated === entry) {
      notify("No change. Check the unit label, type and known total.");
      return;
    }
    if (entry.status === "planned" || entry.status === "on_hold")
      updated = { ...updated, status: "active" };
    const instant = date?.includes("T") ?? false;
    const event: Activity = {
      event_id: uuid(),
      entry_id: id,
      session_id: currentSession(entry).id,
      title: entry.title,
      unit_label: label,
      action: mode === "correct" ? "correct" : "complete",
      recorded_at: new Date().toISOString(),
      occurred_at: instant ? date : null,
      occurred_on: !instant ? date : null,
      time_precision: instant ? "instant" : date ? "date" : "unknown",
    };
    setData((previous) => {
      if (!previous) return null;
      const current = previous.entries.find((item) => item.entry_id === id);
      // Rapid repeat interactions must not duplicate a fixture completion event.
      if (!current || current.revision !== entry.revision) return previous;
      return {
        ...previous,
        entries: previous.entries.map((item) =>
          item.entry_id === id ? updated : item,
        ),
        activity: [event, ...previous.activity],
      };
    });
    notify(
      mode === "correct"
        ? "Correction applied to the development preview."
        : "Progress preview updated. No server write.",
    );
  }
  function next(id: string) {
    const entry = data?.entries.find((item) => item.entry_id === id);
    const unit = entry?.progress?.resume_unit;
    if (unit)
      applyLog(
        id,
        unit.unit_kind,
        unit.display_label,
        new Date().toISOString(),
        "single",
      );
    else
      notify(
        "No ordered next unit. Open the progress editor and choose a unit.",
      );
  }
  function startPass(id: string) {
    setData((previous) =>
      previous
        ? {
            ...previous,
            entries: previous.entries.map((entry) =>
              entry.entry_id === id
                ? startPreviewSession(entry, uuid())
                : entry,
            ),
          }
        : null,
    );
    notify("New preview session started. Earlier sessions are retained.");
  }
  return (
    <Context.Provider
      value={{
        data: visible,
        scenario,
        setScenario,
        add,
        edit,
        remove,
        next,
        log: applyLog,
        startPass,
        notify,
      }}
    >
      {children}
      {message && (
        <div className="toast" role="status">
          <Check size={18} />
          <span>{message}</span>
          <button
            type="button"
            className="bare"
            title="Dismiss"
            aria-label="Dismiss notification"
            onClick={() => setMessage("")}
          >
            <X size={18} />
          </button>
        </div>
      )}
    </Context.Provider>
  );
}
export function PreviewBanner() {
  const { data, scenario, setScenario } = useWorkspace();
  return data ? (
    <div className="preview-banner">
      <span>
        <AlertCircle size={16} /> Development preview · fictional data · changes
        reset when you reload
      </span>
      <label>
        Preview state{" "}
        <select
          className="select"
          value={scenario}
          onChange={(event) => setScenario(event.target.value as Scenario)}
        >
          <option value="ready">Normal</option>
          <option value="empty">Empty library</option>
          <option value="loading">Loading</option>
          <option value="error">Failed service</option>
        </select>
      </label>
    </div>
  ) : (
    <div className="preview-banner">
      <span>
        <AlertCircle size={16} /> Connected account · catalogue and tracking
        services unavailable
      </span>
    </div>
  );
}
export function PreviewBoundary({ children }: { children: ReactNode }) {
  const { scenario, setScenario } = useWorkspace();
  if (scenario === "loading")
    return (
      <>
        <p className="muted">Loading-state demonstration</p>
        <Skeleton />
      </>
    );
  if (scenario === "error")
    return (
      <ErrorState
        title="Service unavailable"
        message="Development error-state demonstration. Try again or return to the normal preview."
        retry={() => setScenario("ready")}
      />
    );
  return children;
}
