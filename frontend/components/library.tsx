"use client";
import Link from "next/link";
import { useState } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { Grid2X2, List, SlidersHorizontal } from "lucide-react";
import { useWorkspace, PreviewBoundary } from "./workspace-state";
import {
  AddTitleLink,
  Cover,
  Dialog,
  EmptyState,
  PageHeading,
  Poster,
  ProgressDisplay,
  SearchField,
  SelectField,
  StatusLabel,
  StatusTabs,
} from "./ui";
import { QuickLog } from "./dashboard";
import { kind, kindLabel, type PreviewEntry } from "../lib/workspace-model";
const readingTypes = [
  ["", "All reading types"],
  ["manga", "Manga"],
  ["manhwa", "Manhwa"],
  ["manhua", "Manhua"],
  ["unclassified", "Unclassified"],
] as const;
export default function Library({
  reading,
  mixed = false,
}: {
  reading: boolean;
  mixed?: boolean;
}) {
  const { data, remove } = useWorkspace();
  const params = useSearchParams();
  const router = useRouter();
  const [status, setStatus] = useState(params.get("status") ?? "");
  const [query, setQuery] = useState(params.get("q") ?? "");
  const [type, setType] = useState(params.get("type") ?? "");
  const [genre, setGenre] = useState(params.get("genre") ?? "");
  const [sort, setSort] = useState(params.get("sort") ?? "title");
  const [view, setView] = useState(
    params.get("view") === "list" ? "list" : "grid",
  );
  const [filter, setFilter] = useState(false);
  const [confirm, setConfirm] = useState<PreviewEntry | null>(null);
  function updateParam(
    key: string,
    value: string,
    apply: (value: string) => void,
  ) {
    apply(value);
    const next = new URLSearchParams(location.search);
    if (value) next.set(key, value);
    else next.delete(key);
    router.replace(
      `${mixed ? "/library/all" : reading ? "/library/reading" : "/library/anime"}${next.size ? "?" + next.toString() : ""}`,
      { scroll: false },
    );
  }
  const source =
    data?.entries.filter(
      (entry) =>
        mixed || entry.title.medium === (reading ? "reading" : "anime"),
    ) ?? [];
  const entries = source
    .filter(
      (e) =>
        (!status || e.status === status) &&
        (!type || kind(e.title) === type) &&
        (!genre || e.title.genres?.includes(genre)) &&
        e.title.display_title
          .toLowerCase()
          .includes(query.trim().toLowerCase()),
    )
    .sort((a, b) =>
      sort === "rating"
        ? (b.rating ?? -1) - (a.rating ?? -1) ||
          a.title.display_title.localeCompare(b.title.display_title)
        : sort === "recent"
          ? b.revision - a.revision
          : sort === "progress"
            ? (b.progress?.percentage ?? -1) - (a.progress?.percentage ?? -1)
            : a.title.display_title.localeCompare(b.title.display_title),
    );
  const genres = [
    ...new Set(source.flatMap((entry) => entry.title.genres ?? [])),
  ];
  const controls = (
    <>
      {reading && (
        <SelectField
          label="Reading type"
          value={type}
          onChange={(v) => updateParam("type", v, setType)}
          options={readingTypes}
        />
      )}
      <SelectField
        label="Genre"
        value={genre}
        onChange={(v) => updateParam("genre", v, setGenre)}
        options={[["", "All genres"], ...genres.map((g) => [g, g] as const)]}
      />
      <SelectField
        label="Sort"
        value={sort}
        onChange={(v) => updateParam("sort", v, setSort)}
        options={[
          ["title", "Title"],
          ["recent", "Recently edited"],
          ["rating", "Personal rating"],
          ["progress", "Known progress"],
        ]}
      />
    </>
  );
  return (
    <>
      <PageHeading
        title={
          mixed ? "My Library" : reading ? "My Manga & Comics" : "My Anime"
        }
        subtitle={
          data
            ? `${source.length} ${source.length === 1 ? "title" : "titles"}`
            : undefined
        }
        action={data && <AddTitleLink />}
      />
      <PreviewBoundary>
        {!data ? (
          <EmptyState title="Library services unavailable">
            Your private collection will appear once the authenticated library
            services are implemented.
          </EmptyState>
        ) : (
          <>
            <StatusTabs
              value={status}
              onChange={(v) => updateParam("status", v, setStatus)}
              options={[
                ["", "All"],
                ["active", mixed ? "Active" : reading ? "Reading" : "Watching"],
                ["completed", "Completed"],
                [
                  "planned",
                  mixed
                    ? "Planned"
                    : reading
                      ? "Plan to Read"
                      : "Plan to Watch",
                ],
                ["on_hold", "On Hold"],
                ["dropped", "Dropped"],
              ]}
            />
            <div className="filters">
              <SearchField
                value={query}
                onChange={(v) => updateParam("q", v, setQuery)}
                placeholder="Search library"
              />
              <div className="desktop-filters">{controls}</div>
              <button
                className="btn filter-mobile"
                onClick={() => setFilter(true)}
              >
                <SlidersHorizontal size={18} /> Filters
              </button>
              <span className="spacer" />
              <button
                className={`icon-btn ${view === "grid" ? "selected" : ""}`}
                aria-label="Grid view"
                title="Grid view"
                aria-pressed={view === "grid"}
                onClick={() =>
                  updateParam("view", "grid", () => setView("grid"))
                }
              >
                <Grid2X2 size={19} />
              </button>
              <button
                className={`icon-btn ${view === "list" ? "selected" : ""}`}
                aria-label="List view"
                title="List view"
                aria-pressed={view === "list"}
                onClick={() =>
                  updateParam("view", "list", () => setView("list"))
                }
              >
                <List size={20} />
              </button>
            </div>
            {!entries.length ? (
              <EmptyState
                title={
                  source.length
                    ? "No titles match your filters"
                    : "Your library is empty"
                }
                action={<AddTitleLink />}
              >
                {source.length
                  ? "Try another status, title or filter."
                  : "Add a title to start tracking."}
              </EmptyState>
            ) : view === "grid" ? (
              <div className="grid">
                {entries.map((entry) => (
                  <Poster
                    key={entry.entry_id}
                    title={entry.title}
                    entry={entry}
                    action={<QuickLog entry={entry} />}
                  />
                ))}
              </div>
            ) : (
              <div className="list-box">
                {entries.map((entry) => (
                  <article className="list-row" key={entry.entry_id}>
                    <Link
                      href={`/title/${entry.title.title_id}`}
                      prefetch={false}
                    >
                      <Cover title={entry.title} thumb />
                    </Link>
                    <div>
                      <h3>
                        <Link
                          href={`/title/${entry.title.title_id}`}
                          prefetch={false}
                        >
                          {entry.title.display_title}
                        </Link>
                      </h3>
                      <p className="meta">
                        {kindLabel(entry.title)}
                        {entry.rating !== null &&
                          ` · Rating ${entry.rating}/10`}
                      </p>
                    </div>
                    <div className="list-extra">
                      <StatusLabel entry={entry} />
                    </div>
                    <div className="list-extra">
                      <ProgressDisplay progress={entry.progress} />
                    </div>
                    <div className="actions">
                      <QuickLog entry={entry} />
                      <details className="menu">
                        <summary
                          className="icon-btn"
                          aria-label={`Actions for ${entry.title.display_title}`}
                        >
                          ···
                        </summary>
                        <div className="menu-panel">
                          <Link
                            className="menu-option"
                            href={`/title/${entry.title.title_id}`}
                          >
                            Edit entry
                          </Link>
                          <button
                            className="menu-option danger"
                            type="button"
                            onClick={() => setConfirm(entry)}
                          >
                            Remove from library
                          </button>
                        </div>
                      </details>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </>
        )}
      </PreviewBoundary>
      {filter && (
        <Dialog title="Library filters" onClose={() => setFilter(false)}>
          <div className="field">{controls}</div>
          <button className="btn primary" onClick={() => setFilter(false)}>
            Apply filters
          </button>
        </Dialog>
      )}
      {confirm && (
        <Dialog title="Remove title?" onClose={() => setConfirm(null)}>
          <p>
            Remove {confirm.title.display_title} from your library. Its history is retained.
          </p>
          <div className="actions">
            <button className="btn" onClick={() => setConfirm(null)}>
              Cancel
            </button>
            <button
              className="btn danger"
              onClick={async () => {
                if (!await remove(confirm.entry_id)) return;
                setConfirm(null);
              }}
            >
              Remove library entry
            </button>
          </div>
        </Dialog>
      )}
    </>
  );
}
