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
import { BulkActions, FavoriteToggle, SelectionCheckbox } from "./organization-controls";
import { kind, kindLabel, contentVisible, type PreviewEntry } from "../lib/workspace-model";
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
  favoriteOnly = false,
}: {
  reading: boolean;
  mixed?: boolean;
  favoriteOnly?: boolean;
}) {
  const { data, remove, profile } = useWorkspace();
  const params = useSearchParams();
  const router = useRouter();
  const [status, setStatus] = useState(params.get("status") ?? "");
  const [query, setQuery] = useState(params.get("q") ?? "");
  const [type, setType] = useState(params.get("type") ?? "");
  const [tag,setTag]=useState(params.get("tag")??"");
  const [favorite,setFavorite]=useState(params.get("favorite")==="true"||favoriteOnly);
  const [selected,setSelected]=useState<string[]>([]);
  const [selectMode,setSelectMode]=useState(false);
  const [page,setPage]=useState(0);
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
    setPage(0);
    const next = new URLSearchParams(location.search);
    if (value) next.set(key, value);
    else next.delete(key);
    router.replace(
      `${favoriteOnly?"/collections/favorites":mixed ? "/library/all" : reading ? "/library/reading" : "/library/anime"}${next.size ? "?" + next.toString() : ""}`,
      { scroll: false },
    );
  }
  const source =
    data?.entries.filter(
      (entry) =>
        (mixed || entry.title.medium === (reading ? "reading" : "anime")) && (!favoriteOnly||entry.favorite) && contentVisible(entry.title,profile?.preferences?.mature_filter),
    ) ?? [];
  const entries = source
    .filter(
      (e) =>
        (!status || e.status === status) &&
        (!type || kind(e.title) === type) &&
        (!genre || e.title.genres?.includes(genre)) && (!tag||e.tag_ids?.includes(tag)) && (!favorite||e.favorite) &&
        [e.title.display_title,...(e.title.aliases??[])].some(value=>value.toLowerCase().includes(query.trim().toLowerCase())),
    )
    .sort((a, b) =>
      sort === "rating"
        ? (b.rating ?? -1) - (a.rating ?? -1) ||
          a.title.display_title.localeCompare(b.title.display_title)
        : sort === "recent"
          ? (b.updated_at??"").localeCompare(a.updated_at??"")
          : sort === "progress"
            ? (b.progress?.percentage ?? -1) - (a.progress?.percentage ?? -1)
            : a.title.display_title.localeCompare(b.title.display_title),
    );
  const pageSize=50;
  const pageIndex=Math.min(page,Math.max(0,Math.ceil(entries.length/pageSize)-1));
  const visible=entries.slice(pageIndex*pageSize,(pageIndex+1)*pageSize);
  const selectedEntries=(data?.entries??[]).filter(item=>selected.includes(item.entry_id));
  function toggleSelection(entry:PreviewEntry){
    setSelected(previous=>previous.includes(entry.entry_id)?previous.filter(id=>id!==entry.entry_id):previous.length<100?[...previous,entry.entry_id]:previous);
  }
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
      <SelectField label="Tag" value={tag} onChange={v=>updateParam("tag",v,setTag)} options={[["","All tags"],...(data?.tags??[]).map(item=>[item.tag_id,item.name] as const)]}/>
      {!favoriteOnly&&<label className="settings-row">Favorites only<input type="checkbox" checked={favorite} onChange={e=>{setFavorite(e.target.checked);setPage(0);}}/></label>}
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
          favoriteOnly ? "Favorites" : mixed ? "My Library" : reading ? "My Manga & Comics" : "My Anime"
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
            <div className="actions">
              <button className="btn" type="button" onClick={()=>{setSelectMode(!selectMode);setSelected([]);}}>{selectMode?"Cancel selection":"Select titles"}</button>
              {selectMode&&<button className="btn" type="button" disabled={new Set([...selected,...visible.map(item=>item.entry_id)]).size>100} onClick={()=>setSelected(old=>[...new Set([...old,...visible.map(item=>item.entry_id)])])}>Select all visible</button>}
            </div>
            {selectMode&&selectedEntries.length>0&&<BulkActions entries={selectedEntries} onDone={()=>setSelected([])}/>}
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
                {visible.map((entry) => (
                  <div key={entry.entry_id} className="selectable-card">
                    {selectMode&&<SelectionCheckbox entry={entry} checked={selected.includes(entry.entry_id)} onChange={()=>toggleSelection(entry)} disabled={selected.length>=100&&!selected.includes(entry.entry_id)}/>}
                  <Poster
                    key={entry.entry_id}
                    title={entry.title}
                    entry={entry}
                    action={<QuickLog entry={entry} />}
                  /></div>
                ))}
              </div>
            ) : (
              <div className="list-box">
                {visible.map((entry) => (
                  <article className="list-row" key={entry.entry_id}>
                    {selectMode&&<SelectionCheckbox entry={entry} checked={selected.includes(entry.entry_id)} onChange={()=>toggleSelection(entry)} disabled={selected.length>=100&&!selected.includes(entry.entry_id)}/>}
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
                      <FavoriteToggle entry={entry}/>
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
            {entries.length>pageSize&&<div className="actions"><button className="btn" disabled={pageIndex===0} onClick={()=>setPage(pageIndex-1)}>Previous titles</button><span>{pageIndex*pageSize+1}–{Math.min((pageIndex+1)*pageSize,entries.length)} of {entries.length}</span><button className="btn" disabled={(pageIndex+1)*pageSize>=entries.length} onClick={()=>setPage(pageIndex+1)}>Next titles</button></div>}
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
