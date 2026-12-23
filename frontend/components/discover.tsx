"use client";
import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Plus, SlidersHorizontal } from "lucide-react";
import { useWorkspace, PreviewBoundary } from "./workspace-state";
import { CandidateResults } from "./candidate-results";
import { SpoilerContent } from "./spoiler";
import { contentVisible } from "../lib/workspace-model";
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
  ["unclassified", "Unclassified reading"],
] as const;
const statuses = [
  ["", "All statuses"],
  ["ongoing", "Ongoing"],
  ["completed", "Completed"],
  ["upcoming", "Upcoming"],
  ["unknown", "Unknown"],
] as const;

export function ManualDialog({ onClose, initial }: { onClose: (saved?: boolean) => void; initial?:Title }) {
  const { add, editTitle, pending } = useWorkspace();
  const [title, setTitle] = useState(initial?.display_title ?? "");
  const [type, setType] = useState<MediaKind>(initial?.medium==="reading"?initial.reading_type??"unclassified":"anime");
  const [count, setCount] = useState(String(initial?.episode_total??initial?.chapter_total??""));
  const [volumes,setVolumes]=useState(String(initial?.volume_total??""));
  const [aliases,setAliases]=useState(initial?.aliases?.join(", ")??"");
  const [genres,setGenres]=useState(initial?.genres?.join(", ")??"");
  const [format,setFormat]=useState(initial?.format??"");
  const [synopsis,setSynopsis]=useState(initial?.synopsis??"");
  const [rating,setContentRating]=useState<Title["content_rating"]>(initial?.content_rating??null);
  const [release,setRelease]=useState<Title["release_status"]>(initial?.release_status??"unknown");
  const [startDate,setStartDate]=useState(initial?.start_date??"");
  const [endDate,setEndDate]=useState(initial?.end_date??"");
  const [status, setStatus] = useState<EntryStatus>("planned");
  const [addToLibrary, setAddToLibrary] = useState(true);
  const [draftId] = useState(() => crypto.randomUUID());
  const [error, setError] = useState("");
  return (
    <Dialog title={initial?"Edit manual title":"Add a title manually"} onClose={()=>onClose()}>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          const clean = title.trim();
          const total = count === "" ? null : Number(count);
          if (
            !clean ||
            clean.length > 300 ||
            (total !== null &&
              (!Number.isInteger(total) || total < 0 || total > 2000))
          ) {
            setError(
              "Enter a title and a whole number between 0 and 2000, or leave total unknown.",
            );
            return;
          }
          const item: Title = {
            title_id: initial?.title_id??draftId,
            display_title: clean,
            medium: type === "anime" ? "anime" : "reading",
            reading_type: type === "anime" ? null : type,
            episode_total: type === "anime" ? total : null,
            chapter_total: type === "anime" ? null : total,
            volume_total: type==="anime"||!volumes?null:Number(volumes),
            metadata_state: "manual", content_rating:rating,
            release_status: release, start_date:startDate||null,end_date:endDate||null,
            revision: initial?.revision??1,
            cover_url: null,
            genres: genres.split(",").map(item=>item.trim()).filter(Boolean), aliases: aliases.split(",").map(item=>item.trim()).filter(Boolean), format:format||null, synopsis:synopsis||null,
          };
          if (!(initial?await editTitle(item):await add(item,status,addToLibrary))) return;
          onClose(true);
        }}
      >
        <p className="muted">
          {initial?"Update your private catalogue metadata.":"Create a private manual catalogue title. You can also add it to your library."}
        </p>
        <div className="field">
          <label htmlFor="manual-title">Title</label>
          <input
            id="manual-title"
            required
            maxLength={300}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="manual-type">Media type</label>
          <select
            id="manual-type" disabled={!!initial}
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
            min={0}
            max={2000}
            step={1}
            value={count}
            placeholder="Unknown"
            onChange={(event) => setCount(event.target.value)}
          />
        </div>
        {type!=="anime"&&<label className="field">Volume total (optional)<input type="number" min={0} max={2000} value={volumes} onChange={e=>setVolumes(e.target.value)}/></label>}
        <label className="field">Alternative titles (comma separated)<input value={aliases} onChange={e=>setAliases(e.target.value)}/></label>
        <label className="field">Genres (comma separated)<input value={genres} onChange={e=>setGenres(e.target.value)}/></label>
        <label className="field">Format<input value={format} maxLength={50} onChange={e=>setFormat(e.target.value)}/></label>
        <label className="field">Release status<select aria-label="Release status" value={release} onChange={e=>setRelease(e.target.value as Title["release_status"])}>{statuses.slice(1).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>
        <label className="field">Start date<input type="date" value={startDate} onChange={e=>setStartDate(e.target.value)}/></label>
        <label className="field">End date<input type="date" value={endDate} onChange={e=>setEndDate(e.target.value)}/></label>
        <label className="field">Content rating (manual)<select aria-label="Content rating (manual)" value={rating??""} onChange={e=>setContentRating((e.target.value||null) as Title["content_rating"])}><option value="">Unknown</option><option value="general">General content</option><option value="mature">Mature content</option></select></label>
        <label className="field">Synopsis<textarea value={synopsis} maxLength={5000} onChange={e=>setSynopsis(e.target.value)}/></label>
        {!initial && <label className="settings-row">Add to my library<input type="checkbox" checked={addToLibrary} onChange={e=>setAddToLibrary(e.target.checked)}/></label>}
        {!initial && addToLibrary && <div className="field">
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
        </div>}
        {error && (
          <p className="danger" role="alert">
            {error}
          </p>
        )}
        <div className="actions">
          <button className="btn" type="button" onClick={()=>onClose()}>
            Cancel
          </button>
          <button className="btn primary" type="submit" disabled={pending}>
            {initial?"Save metadata":addToLibrary?"Add to library":"Create catalogue title"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}
export default function Discover() {
  const { data, add, catalogueCapabilities,profile } = useWorkspace();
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
  const titles = (data?.titles ?? []).filter(item=>contentVisible(item,profile?.preferences?.mature_filter));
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
        label="Format"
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
        subtitle={catalogueCapabilities.automaticDiscovery ? "Search anime, manga, manhwa and manhua." : "Search your private catalogue or add a title manually. Kitsu approval is pending."}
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
            message="The local catalogue could not be loaded."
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
                  {featured.synopsis?<SpoilerContent label="synopsis"><p>{featured.synopsis}</p></SpoilerContent>:<p>Manual catalogue title. Synopsis and release date may be unknown.</p>}
                  <div className="actions">
                    <ButtonLink href={`/title/${featured.title_id}`} primary>
                      View details
                    </ButtonLink>
                  </div>
                </div>
              </section>
            )}
            <section>
              <SectionHeading title={`Your catalogue · ${matches.length}`} />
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
                            In library
                          </span>
                        ) : (
                          <button
                            className="btn"
                            type="button"
                            onClick={() => add(title)}
                          >
                            Add to library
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
                  Try a different title or create a manual title.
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
            {catalogueCapabilities.automaticDiscovery && submitted.trim().length >= 2 && submitted.trim().length <= 120 && (
              <CandidateResults key={submitted + "|" + type} query={submitted} mediaType={type as MediaKind | ""} />
            )}
          </>
        )}
      </PreviewBoundary>
      {manual && data && (
        <ManualDialog
          onClose={(saved) => {
            setManual(false);
            if (!saved && params.get("manual") === "1")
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
