"use client";
import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Plus, SlidersHorizontal } from "lucide-react";
import { useWorkspace, PreviewBoundary } from "./workspace-state";
import {
  ButtonLink,
  Cover,
  Dialog,
  EmptyState,
  ErrorState,
  PageHeading,
  Poster,
  SearchField,
  SelectField,
  StatusTabs,
  SectionHeading,
} from "./ui";
import {
  kindLabel,
  seasonFor,
  searchTitles,
  type EntryStatus,
  type Title,
  type MediaKind,
} from "../lib/workspace-model";
const types = [
  ["", "All"],
  ["anime", "Anime"],
  ["manga", "Manga"],
  ["manhwa", "Manhwa"],
  ["manhua", "Manhua"],
] as const;
const statuses = [
  ["", "All statuses"],
  ["ongoing", "Ongoing"],
  ["completed", "Completed"],
  ["upcoming", "Upcoming"],
  ["unknown", "Unknown"],
] as const;

export function ManualDialog({ onClose }: { onClose: () => void }) {
  const { add } = useWorkspace();
  const [title, setTitle] = useState("");
  const [type, setType] = useState<MediaKind>("anime");
  const [count, setCount] = useState("");
  const [status, setStatus] = useState<EntryStatus>("planned");
  const [error, setError] = useState("");
  return (
    <Dialog title="Add a title manually" onClose={onClose}>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const clean = title.trim();
          const total = count === "" ? null : Number(count);
          if (
            !clean ||
            clean.length > 200 ||
            (total !== null &&
              (!Number.isInteger(total) || total < 1 || total > 500))
          ) {
            setError(
              "Enter a title and a whole number between 1 and 500, or leave total unknown.",
            );
            return;
          }
          const item: Title = {
            title_id: crypto.randomUUID(),
            display_title: clean,
            medium: type === "anime" ? "anime" : "reading",
            reading_type: type === "anime" ? null : type,
            episode_total: type === "anime" ? total : null,
            chapter_total: type === "anime" ? null : total,
            volume_total: null,
            metadata_state: "fixture",
            release_status: "unknown",
            revision: 1,
            cover_url: null,
            genres: [],
          };
          add(item, status);
          onClose();
        }}
      >
        <p className="muted">
          This title is created only in the development preview.
        </p>
        <div className="field">
          <label htmlFor="manual-title">Title</label>
          <input
            id="manual-title"
            required
            maxLength={200}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="manual-type">Media type</label>
          <select
            id="manual-type"
            value={type}
            onChange={(event) => setType(event.target.value as MediaKind)}
          >
            {types.slice(1).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="manual-count">
            {type === "anime" ? "Episode" : "Chapter"} total (optional)
          </label>
          <input
            id="manual-count"
            type="number"
            min={1}
            max={500}
            step={1}
            value={count}
            placeholder="Unknown"
            onChange={(event) => setCount(event.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="manual-status">Library status</label>
          <select
            id="manual-status"
            value={status}
            onChange={(event) => setStatus(event.target.value as EntryStatus)}
          >
            <option value="planned">Planned</option>
            <option value="active">Active</option>
            <option value="completed">Completed</option>
            <option value="on_hold">On hold</option>
            <option value="dropped">Dropped</option>
          </select>
        </div>
        {error && (
          <p className="danger" role="alert">
            {error}
          </p>
        )}
        <div className="actions">
          <button className="btn" type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="btn primary" type="submit">
            Preview add
          </button>
        </div>
      </form>
    </Dialog>
  );
}
export default function Discover() {
  const { data, add } = useWorkspace();
  const router = useRouter();
  const params = useSearchParams();
  const [query, setQuery] = useState(params.get("q") ?? "");
  const [submitted, setSubmitted] = useState(query);
  const [type, setType] = useState(params.get("type") ?? "");
  const [status, setStatus] = useState(params.get("status") ?? "");
  const [genre, setGenre] = useState(params.get("genre") ?? "");
  const [year, setYear] = useState(params.get("year") ?? "");
  const [format, setFormat] = useState(params.get("format") ?? "");
  const [season, setSeason] = useState(params.get("season") ?? "");
  const [sort, setSort] = useState(params.get("sort") ?? "title");
  const [manual, setManual] = useState(params.get("manual") === "1");
  const [filters, setFilters] = useState(false);
  const [limit, setLimit] = useState(20);
  useEffect(() => {
    const id = setTimeout(() => setSubmitted(query.trim()), 300);
    return () => clearTimeout(id);
  }, [query]);
  useEffect(() => {
    const next = new URLSearchParams();
    for (const [key, value] of Object.entries({
      q: submitted,
      type,
      status,
      genre,
      year,
      format,
      season,
      sort: sort === "title" ? "" : sort,
    }))
      if (value) next.set(key, value);
    const suffix = next.toString();
    if (suffix !== params.toString() && params.get("manual") !== "1")
      router.replace(suffix ? `/discover?${suffix}` : "/discover", {
        scroll: false,
      });
  }, [
    submitted,
    type,
    status,
    genre,
    year,
    format,
    season,
    sort,
    params,
    router,
  ]);
  const titles = data?.titles ?? [];
  const matches = searchTitles(
    titles,
    submitted,
    type,
    status,
    genre,
    year,
    data?.aliases,
  )
    .filter(
      (title) =>
        (!format || (data?.formats[title.title_id] ?? "unknown") === format) &&
        (!season || seasonFor(title) === season),
    )
    .sort((a, b) =>
      sort === "type"
        ? kindLabel(a).localeCompare(kindLabel(b)) ||
          a.display_title.localeCompare(b.display_title)
        : a.display_title.localeCompare(b.display_title),
    );
  const years = Array.from(
    new Set(
      titles.flatMap((t) => (t.start_date ? [t.start_date.slice(0, 4)] : [])),
    ),
  );
  const formats = Array.from(new Set(Object.values(data?.formats ?? {})));
  const genres = Array.from(new Set(titles.flatMap((t) => t.genres ?? [])));
  const options = (
    <>
      <SelectField
        label="Genre"
        value={genre}
        onChange={setGenre}
        options={[["", "All genres"], ...genres.map((g) => [g, g] as const)]}
      />
      <SelectField
        label="Release status"
        value={status}
        onChange={setStatus}
        options={statuses}
      />
      <SelectField
        label="Year"
        value={year}
        onChange={setYear}
        options={[
          ["", "Any year"],
          ["unknown", "Date unknown"],
          ...years.map((y) => [y, y] as const),
        ]}
      />
      <SelectField
        label="Sort"
        value={sort}
        onChange={setSort}
        options={[
          ["title", "Title"],
          ["type", "Media type"],
        ]}
      />
      <SelectField
        label="Format (fixture)"
        value={format}
        onChange={setFormat}
        options={[
          ["", "All formats"],
          ["unknown", "Format unknown"],
          ...formats.map((f) => [f, f] as const),
        ]}
      />
      <SelectField
        label="Season"
        value={season}
        onChange={setSeason}
        options={[
          ["", "Any season"],
          ["unknown", "Season unknown"],
          ["winter", "Winter"],
          ["spring", "Spring"],
          ["summer", "Summer"],
          ["fall", "Fall"],
        ]}
      />
    </>
  );
  const reset = () => {
    setQuery("");
    setSubmitted("");
    setType("");
    setStatus("");
    setGenre("");
    setYear("");
    setFormat("");
    setSeason("");
    setSort("title");
  };
  const featured =
    !submitted &&
    !type &&
    !status &&
    !genre &&
    !year &&
    !format &&
    !season &&
    titles.length
      ? titles[0]
      : null;
  return (
    <>
      <PageHeading
        title="Discover"
        subtitle="Search anime, manga, manhwa and manhua."
        action={
          data && (
            <button className="btn" onClick={() => setManual(true)}>
              <Plus size={18} /> Add manually
            </button>
          )
        }
      />
      <PreviewBoundary>
        {!data ? (
          <ErrorState
            title="Catalogue search unavailable"
            message="Automatic discovery is disabled. Manual catalogue services are still pending."
          />
        ) : (
          <>
            <SearchField
              value={query}
              onChange={setQuery}
              onSubmit={() => setSubmitted(query.trim())}
              placeholder="Search titles and aliases"
            />
            <StatusTabs value={type} onChange={setType} options={types} />
            <div className="filters">
              <div className="desktop-filters">{options}</div>
              <button
                type="button"
                className="btn filter-mobile"
                onClick={() => setFilters(true)}
              >
                <SlidersHorizontal size={18} /> Filters
              </button>
              {(submitted ||
                type ||
                status ||
                genre ||
                year ||
                format ||
                season) && (
                <button className="btn" onClick={reset}>
                  Clear filters
                </button>
              )}
            </div>
            {featured && (
              <section className="banner">
                <Cover title={featured} />
                <div>
                  <div className="meta">
                    {kindLabel(featured)} ·{" "}
                    {featured.episode_total ?? "Unknown"} episodes
                  </div>
                  <h2 className="cinematic">{featured.display_title}</h2>
                  <p>
                    {featured.synopsis ??
                      "Fictional development fixture. Synopsis and release date unavailable."}
                  </p>
                  <div className="actions">
                    <ButtonLink href={`/title/${featured.title_id}`} primary>
                      View details
                    </ButtonLink>
                  </div>
                </div>
              </section>
            )}
            <section>
              <SectionHeading title={`Search results · ${matches.length}`} />
              {matches.length ? (
                <div className="grid">
                  {matches.slice(0, limit).map((title) => (
                    <Poster
                      title={title}
                      key={title.title_id}
                      action={
                        data.entries.some(
                          (entry) => entry.title.title_id === title.title_id,
                        ) ? (
                          <span className="status completed">
                            In preview library
                          </span>
                        ) : (
                          <button
                            className="btn"
                            type="button"
                            onClick={() => add(title)}
                          >
                            Preview add
                          </button>
                        )
                      }
                    />
                  ))}
                </div>
              ) : (
                <EmptyState
                  title="No titles match your filters"
                  action={
                    <>
                      <button className="btn" onClick={reset}>
                        Clear filters
                      </button>
                      <button
                        className="btn primary"
                        onClick={() => setManual(true)}
                      >
                        Add manually
                      </button>
                    </>
                  }
                >
                  Try a different title or create a manual preview entry.
                </EmptyState>
              )}
              {matches.length > limit && (
                <button
                  className="btn"
                  onClick={() => setLimit((value) => value + 20)}
                >
                  Load more
                </button>
              )}
            </section>
          </>
        )}
      </PreviewBoundary>
      {manual && data && (
        <ManualDialog
          onClose={() => {
            setManual(false);
            if (params.get("manual") === "1")
              router.replace("/discover", { scroll: false });
          }}
        />
      )}
      {filters && (
        <Dialog title="Filter titles" onClose={() => setFilters(false)}>
          <div className="field">{options}</div>
          <div className="actions">
            <button className="btn" onClick={reset}>
              Reset
            </button>
            <button className="btn primary" onClick={() => setFilters(false)}>
              Apply filters
            </button>
          </div>
        </Dialog>
      )}
    </>
  );
}
