import type { components } from "./contracts/draft.generated";
export type Title = components["schemas"]["TitleSummary"];
export type Entry = components["schemas"]["LibraryEntry"];
export type Unit = components["schemas"]["Unit"];
export type Progress = components["schemas"]["ProgressSummary"];
export type Activity = components["schemas"]["ActivityEvent"];
export type EntryStatus = Entry["status"];
export type MediaKind =
  | "anime"
  | "manga"
  | "manhwa"
  | "manhua"
  | "unclassified";
export type UnitKind = Unit["unit_kind"];
export type LocalSession = { id: string; number: number; units: Unit[]; revision?:number; status?:components["schemas"]["Session"]["status"]; details?: components["schemas"]["Session"] };
export type PreviewEntry = Entry & {
  sessions: LocalSession[];
  activeSession: number;
};
export type PreviewData = {
  titles: Title[];
  collections?: import("./contracts/foundation.generated").components["schemas"]["CollectionSummary"][];
  tags?: import("./contracts/foundation.generated").components["schemas"]["Tag"][];
  franchises?: import("./contracts/foundation.generated").components["schemas"]["FranchiseSummary"][];
  entries: PreviewEntry[];
  activity: Activity[];
  aliases: Record<string, string[]>;
  formats: Record<string, string>;
  dashboard?: import("./contracts/foundation.generated").components["schemas"]["Dashboard"];
};
export type Scenario = "ready" | "empty" | "loading" | "error";

export function kind(title: Pick<Title, "medium" | "reading_type">): MediaKind {
  return title.medium === "anime"
    ? "anime"
    : (title.reading_type ?? "unclassified");
}
export function kindLabel(title: Pick<Title, "medium" | "reading_type">): string {
  const value = kind(title);
  return value[0].toUpperCase() + value.slice(1);
}
export function statusLabel(entry: Entry & Partial<Pick<PreviewEntry, "sessions" | "activeSession">>): string {
  if(entry.status==="active" && entry.sessions && (entry.sessions[entry.activeSession??0]?.number??0)>1) return entry.title.medium==="anime"?"Rewatching":"Rereading";
  return {
    active: entry.title.medium === "anime" ? "Watching" : "Reading",
    planned: entry.title.medium === "anime" ? "Plan to Watch" : "Plan to Read",
    completed: "Completed",
    on_hold: "On Hold",
    dropped: "Dropped",
  }[entry.status];
}
export function totalFor(title: Title, unitKind: UnitKind): number | null {
  return (
    (unitKind === "episode"
      ? title.episode_total
      : unitKind === "chapter"
        ? title.chapter_total
        : title.volume_total) ?? null
  );
}
export const mainKind = (title: Title): UnitKind =>
  title.medium === "anime" ? "episode" : "chapter";
export function currentSession(entry: PreviewEntry): LocalSession {
  return entry.sessions[entry.activeSession] ?? {id:"",number:0,units:[]};
}
export function progressFor(
  entry: PreviewEntry,
  unitKind = mainKind(entry.title),
): Progress {
  if(entry.updated_at && entry.progress && unitKind===mainKind(entry.title)) return entry.progress;
  if(entry.volume_progress && unitKind==="volume" && currentSession(entry).id) return entry.volume_progress;
  const units = currentSession(entry).units.filter(
    (unit) => unit.unit_kind === unitKind,
  );
  const completed = units.filter((unit) => unit.state === "completed");
  const canonical = completed.filter((unit) => !unit.is_extra).length;
  const extras = completed.length - canonical;
  const total = totalFor(entry.title, unitKind);
  return {
    unit_kind: unitKind,
    completed_canonical: canonical,
    completed_extras: extras,
    expected_total: total,
    skipped: units.filter((unit) => unit.state === "skipped").length,
    percentage:
      total !== null && total > 0 && canonical <= total
        ? (canonical / total) * 100
        : null,
    last_completed_label:
      completed.filter((unit) => !unit.is_extra).at(-1)?.display_label ??
      completed.at(-1)?.display_label ??
      null,
    resume_unit:
      units.find((unit) => !unit.is_extra && unit.state === "unlogged") ?? null,
    completion_suggested: total !== null && total > 0 && canonical === total,
    metadata_mismatch: total !== null && canonical > total,
  };
}
export function unit(
  id: string,
  label: string,
  unitKind: UnitKind,
  order: number,
  completed = false,
  extra = false,
): Unit {
  return {
    unit_id: id,
    unit_key: label,
    display_label: label,
    unit_kind: unitKind,
    order_key: order,
    state: completed ? "completed" : "unlogged",
    is_extra: extra,
  };
}
export function createPreviewEntry(
  title: Title,
  status: EntryStatus,
  id: string,
  sessionId: string,
  units: Unit[] = [],
): PreviewEntry {
  const entry: PreviewEntry = {
    entry_id: id,
    title,
    status,
    rating: null,
    revision: 1,
    favorite: false,
    private_notes: null,
    sessions: [{ id: sessionId, number: 1, units }],
    activeSession: 0,
  };
  return { ...entry, progress: progressFor(entry) };
}
export function orderedUnits(
  title: Title,
  idFor: (n: number) => string,
): Unit[] {
  const type = mainKind(title);
  const total = totalFor(title, type);
  return total === null || total > 500
    ? []
    : Array.from({ length: total }, (_, n) =>
        unit(idFor(n + 1), String(n + 1), type, n + 1),
      );
}
export function changeUnits(entry: PreviewEntry, units: Unit[]): PreviewEntry {
  const sessions = entry.sessions.map((session, index) =>
    index === entry.activeSession ? { ...session, units } : session,
  );
  const updated = { ...entry, sessions, revision: entry.revision + 1 };
  return { ...updated, progress: progressFor(updated) };
}
export function updateUnit(
  entry: PreviewEntry,
  unitId: string,
  state: Unit["state"],
): PreviewEntry {
  const units = currentSession(entry).units;
  const target = units.find((item) => item.unit_id === unitId);
  if (!target || target.state === state) return entry;
  return changeUnits(
    entry,
    units.map((item) => (item.unit_id === unitId ? { ...item, state } : item)),
  );
}
export function addPreviewUnit(
  entry: PreviewEntry,
  label: string,
  unitKind: UnitKind,
  id: string,
): PreviewEntry {
  const clean = label.trim();
  if (!clean || clean.length > 60) return entry;
  if (
    (unitKind === "episode" && entry.title.medium !== "anime") ||
    (unitKind !== "episode" && entry.title.medium === "anime")
  )
    return entry;
  const units = currentSession(entry).units;
  const existing = units.find(
    (item) =>
      item.unit_kind === unitKind &&
      item.display_label.toLocaleLowerCase() === clean.toLocaleLowerCase(),
  );
  if (existing) return updateUnit(entry, existing.unit_id, "completed");
  if (totalFor(entry.title, unitKind) !== null) return entry;
  const lastOrder = Math.max(0, ...units.map((item) => item.order_key));
  return changeUnits(entry, [
    ...units,
    unit(id, clean, unitKind, lastOrder + 1, true),
  ]);
}
export function startPreviewSession(
  entry: PreviewEntry,
  sessionId: string,
): PreviewEntry {
  const previous = currentSession(entry);
  const next = {
    id: sessionId,
    number: previous.number + 1,
    units: previous.units.map((item) => ({
      ...item,
      state: "unlogged" as const,
    })),
  };
  const updated = {
    ...entry,
    status: "active" as const,
    sessions: [...entry.sessions, next],
    activeSession: entry.sessions.length,
    revision: entry.revision + 1,
  };
  return { ...updated, progress: progressFor(updated) };
}
export function searchTitles(
  titles: Title[],
  query: string,
  type: string,
  status: string,
  genre: string,
  year: string,
  aliases: Record<string, string[]> = {},
): Title[] {
  const normalized = query.trim().toLocaleLowerCase();
  return titles.filter(
    (title) =>
      (!normalized ||
        [title.display_title, ...(aliases[title.title_id] ?? [])].some((name) =>
          name.toLocaleLowerCase().includes(normalized),
        )) &&
      (!type || kind(title) === type) &&
      (!status || title.release_status === status) &&
      (!genre || title.genres?.includes(genre)) &&
      (!year ||
        (year === "unknown"
          ? !title.start_date
          : title.start_date?.startsWith(year))),
  );
}
export function validRating(value: number | null): boolean {
  return (
    value === null ||
    (Number.isFinite(value) &&
      value >= 0 &&
      value <= 10 &&
      Number.isInteger(value * 2))
  );
}
export function seasonFor(title: Title): string {
  const month = Number(title.start_date?.slice(5, 7));
  return month >= 1 && month <= 3
    ? "winter"
    : month <= 6 && month >= 4
      ? "spring"
      : month <= 9 && month >= 7
        ? "summer"
        : month <= 12 && month >= 10
          ? "fall"
          : "unknown";
}


export function communityRatingLabel(rating: Title["community_rating"]): string | null {
  if (!rating || !Number.isFinite(rating.value) || !Number.isFinite(rating.scale) ||
      rating.scale <= 0 || rating.value < 0 || rating.value > rating.scale) return null;
  return `Community rating: ${rating.value} / ${rating.scale}`;
}

export function contentVisible(title:Pick<Title,"content_rating">,filter:unknown) {
  if(filter==="known_general_only")return title.content_rating==="general";
  if(filter==="hide_mature")return title.content_rating!=="mature";
  return true;
}
