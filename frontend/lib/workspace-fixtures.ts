import { createFixtureService } from "./fixture-service";
import {
  createPreviewEntry,
  orderedUnits,
  unit,
  type PreviewData,
  type EntryStatus,
} from "./workspace-model";

const id = (n: number) =>
  "00000000-0000-4000-8000-" + n.toString(16).padStart(12, "0");

/** Server-only entry point. Existing contract fixture gating controls serialization. */
export function getWorkspaceFixtures(): PreviewData | null {
  const service = createFixtureService();
  if (!service) return null;
  const catalogue = service.get("catalogue");
  const library = service.get("library");
  const progress = service.get("sessionProgress");
  const activity = service.get("activity");
  const detail = service.get("mediaDetail");
  if (
    catalogue.status !== "ready" ||
    library.status !== "ready" ||
    progress.status !== "ready" ||
    activity.status !== "ready" ||
    detail.status !== "ready"
  )
    return null;
  const genres = [["Adventure"], ["Mystery"], ["Fantasy"], ["Drama"]];
  const titles = catalogue.data.items.map((title, index) => ({
    ...title,
    genres: genres[index] ?? [],
  }));
  const entries = titles.map((title, index) => {
    const original = library.data.items.find(
      (entry) => entry.title.title_id === title.title_id,
    );
    const status: EntryStatus =
      original?.status ??
      (title.medium === "anime"
        ? "active"
        : title.reading_type === "manhua"
          ? "on_hold"
          : "planned");
    const units = original
      ? [
          ...["0", "1", "2", "3", "4", "5"].map((label, n) =>
            unit(id(200 + n), label, "chapter", n, true),
          ),
          ...progress.data.items,
          unit(id(299), "Special 1", "chapter", 14000, true, true),
        ]
      : orderedUnits(title, (n) => id(index * 600 + n + 1000)).map(
          (item, n) => ({
            ...item,
            state: n < 7 ? ("completed" as const) : ("unlogged" as const),
          }),
        );
    const entry = createPreviewEntry(
      title,
      status,
      original?.entry_id ?? id(index + 20),
      original ? progress.data.session.session_id : id(index + 40),
      units,
    );
    return {
      ...entry,
      rating: original?.rating ?? (title.medium === "anime" ? 8.5 : null),
    };
  });
  const candidate = {
    title_id: id(900),
    display_title: "Silver Comet Sketchbook",
    medium: "reading" as const,
    reading_type: "manga" as const,
    metadata_state: "fixture" as const,
    release_status: "unknown" as const,
    revision: 1,
    genres: ["Adventure"],
    chapter_total: null,
    volume_total: null,
    cover_url: null,
  };
  const catalogueTitles = [...titles, candidate];
  const formats = Object.fromEntries(
    catalogueTitles.map((title) => [
      title.title_id,
      title.medium === "anime" ? "TV series" : "Comic",
    ]),
  );
  return {
    titles: catalogueTitles,
    entries,
    activity: activity.data.items,
    formats,
    aliases: { [detail.data.title_id]: detail.data.aliases ?? [] },
  };
}
