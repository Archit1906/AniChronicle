"use client";
import Link from "next/link";
import { useState } from "react";
import { useWorkspace, PreviewBoundary } from "./workspace-state";
import { ActivityRows, QuickLog } from "./dashboard";
import { ManualDialog } from "./discover";
import {
  ButtonLink,
  Cover,
  Dialog,
  EmptyState,
  PageHeading,
  ProgressDisplay,
  StatusLabel,
  StatusTabs,
} from "./ui";
import {
  currentSession,
  communityRatingLabel,
  kindLabel,
  mainKind,
  progressFor,
  statusLabel,
  totalFor,
  type EntryStatus,
  type PreviewEntry,
  type UnitKind,
} from "../lib/workspace-model";

function ProgressEditor({
  entry,
  onClose,
}: {
  entry: PreviewEntry;
  onClose: () => void;
}) {
  const { log, pending } = useWorkspace();
  const defaultKind = mainKind(entry.title);
  const closed = ["completed", "abandoned"].includes(currentSession(entry).status ?? "");
  const [unitKind, setKind] = useState<UnitKind>(defaultKind);
  const [mode, setMode] = useState<"single" | "range" | "correct">(closed ? "correct" : "single");
  const [label, setLabel] = useState("");
  const [extra, setExtra] = useState(false);
  const [precision, setPrecision] = useState("unknown");
  const [date, setDate] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState("");
  const units = currentSession(entry).units.filter(item => item.unit_kind === unitKind);
  const total = totalFor(entry.title, unitKind);
  const known = total !== null;
  const canonical = units.filter(item => !item.is_extra && (
    !known || entry.title.metadata_state !== "manual" ||
    (/^[0-9]+(?:\.0+)?$/.test(item.display_label) && Number(item.display_label) >= 1 && Number(item.display_label) <= total)
  ));
  const options = mode === "correct"
    ? units.filter(item => item.state === "completed")
    : mode === "single" && extra ? units.filter(item => item.is_extra) : canonical;
  const selecting = mode !== "single" || (known && !extra);
  const selection = options.find(item => selecting ? item.unit_id === label : item.display_label === label);
  const affected = mode === "range" && selection
    ? canonical.filter(item => (item.order_key < selection.order_key ||
        (item.order_key === selection.order_key && item.unit_id <= selection.unit_id)) && item.state !== "completed").length
    : 1;
  function reset() {
    setLabel("");
    setConfirm(false);
    setError("");
  }
  return (
    <Dialog title="Edit progress" onClose={onClose}>
      <p className="muted">
        {entry.title.display_title} · {currentSession(entry).number ? "Pass "+currentSession(entry).number : "No session"}
      </p>
      <div className="field">
        <label htmlFor="unit-kind">Unit type</label>
        <select
          id="unit-kind"
          value={unitKind}
          onChange={(event) => {
            setKind(event.target.value as UnitKind);
            reset();
          }}
        >
          {entry.title.medium === "anime" ? (
            <option value="episode">Episode</option>
          ) : (
            <>
              <option value="chapter">Chapter</option>
              <option value="volume">Volume</option>
            </>
          )}
        </select>
      </div>
      <StatusTabs
        options={[
          ["single", "One unit"],
          ["range", "Through a unit"],
          ["correct", "Correct"],
        ]}
        value={mode}
        onChange={(value) => {
          setMode(value as typeof mode);
          reset();
        }}
      />
      <p className="notice">
        {mode === "single"
          ? "Logs one explicit unit; earlier units remain unchanged."
          : mode === "range"
            ? "Completes known ordered units through the selected label."
            : "Clears only the explicitly selected completed unit; history is retained."}
      </p>
      {mode === "single" && <label className="settings-row">Log an extra or special unit<input type="checkbox" checked={extra} onChange={e=>{setExtra(e.target.checked);reset();}}/></label>}
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          if (
            !label.trim() ||
            label.length > 60 ||
            (!selection && selecting) ||
            (closed && mode !== "correct") ||
            (mode === "range" && (affected < 1 || affected > 100)) ||
            (precision === "date" && !date)
          ) {
            setError(closed && mode !== "correct" ? "Start an open session before logging more units." : mode === "range" && affected > 100 ? "Choose a range of at most 100 uncompleted units." : "Choose a valid unit and date, with at least one unit to change.");
            return;
          }
          if (!confirm) {
            setConfirm(true);
            return;
          }
          if (!await log(
            entry.entry_id,
            unitKind,
            selection?.display_label ?? label.trim(),
            precision === "date" ? date : precision === "instant" ? new Date().toISOString() : null,
            mode, extra, selection?.unit_id,
          )) return;
          onClose();
        }}
      >
        <div className="field">
          <label htmlFor="unit-label">
            {unitKind[0].toUpperCase() + unitKind.slice(1)} label
          </label>
          {selecting ? (
            <select
              id="unit-label"
              value={label}
              onChange={(event) => {
                setLabel(event.target.value);
                setConfirm(false);
              }}
            >
              <option value="">Select a unit</option>
              {options.map((item) => (
                <option key={item.unit_id} value={item.unit_id}>
                  {item.display_label} · {item.state ?? "unlogged"}
                </option>
              ))}
            </select>
          ) : (
            <>
              <input
                id="unit-label"
                list="unit-labels"
                value={label}
                onChange={(event) => {
                  setLabel(event.target.value);
                  setConfirm(false);
                }}
                placeholder="e.g. 12.5, Prologue"
                maxLength={60}
              />
              <datalist id="unit-labels">
                {options.map((item) => (
                  <option key={item.unit_id} value={item.display_label} />
                ))}
              </datalist>
            </>
          )}
        </div>
        <div className="field">
          <label htmlFor="time-precision">Activity date</label>
          <select
            id="time-precision"
            value={precision}
            onChange={(event) => {
              setPrecision(event.target.value);
              setConfirm(false);
            }}
          >
            <option value="unknown">Date unknown</option>
            <option value="instant">Now</option>
            <option value="date">Known calendar date</option>
          </select>
          {precision === "date" && (
            <input
              aria-label="Activity calendar date"
              type="date"
              value={date}
              onChange={(event) => {
                setDate(event.target.value);
                setConfirm(false);
              }}
            />
          )}
        </div>
        {confirm && (
          <div className="notice" role="status">
            Preview:{" "}
            {mode === "correct"
              ? "Remove completion from"
              : mode === "range"
                ? `Complete ${affected} ordered units through`
                : "Log"}{" "}
            {unitKind} {selection?.display_label ?? label}{extra && mode === "single" ? " (extra)" : ""}. Date: {precision === "date" ? date : precision === "instant" ? "now" : "unknown"}.
            Confirm to save this change to your account.
          </div>
        )}
        {error && (
          <p className="danger" role="alert">
            {error}
          </p>
        )}
        <div className="actions">
          <button type="button" className="btn" onClick={onClose}>
            Cancel
          </button>
          <button className="btn primary" type="submit" disabled={pending}>
            {confirm ? "Confirm change" : "Review change"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}
function EntryEditor({
  entry,
  onClose,
}: {
  entry: PreviewEntry;
  onClose: () => void;
}) {
  const { edit, pending } = useWorkspace();
  const [status, setStatus] = useState<EntryStatus>(entry.status);
  const [rating, setRating] = useState(
    entry.rating === null ? "" : String(entry.rating),
  );
  const [confirm, setConfirm] = useState(false);
  const [favorite,setFavorite]=useState(entry.favorite);
  const [started,setStarted]=useState(entry.started_on??"");
  const [finished,setFinished]=useState(entry.finished_on??"");
  return (
    <Dialog title="Edit library entry" onClose={onClose}>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          if (
            status === "completed" &&
            entry.status !== "completed" &&
            !confirm
          ) {
            setConfirm(true);
            return;
          }
          if (!await edit(entry.entry_id, {
            status,
            rating: rating === "" ? null : Number(rating), favorite, started_on:started||null,finished_on:finished||null,
          })) return;
          onClose();
        }}
      >
        <div className="field">
          <label htmlFor="entry-status">Status</label>
          <select
            id="entry-status"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value as EntryStatus);
              setConfirm(false);
            }}
          >
            {(
              ["planned", "active", "completed", "on_hold", "dropped"] as const
            ).map((value) => (
              <option key={value} value={value}>
                {statusLabel({ ...entry, status: value })}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="rating">Personal rating (optional)</label>
          <select
            id="rating"
            value={rating}
            onChange={(e) => setRating(e.target.value)}
          >
            <option value="">Not rated</option>
            {Array.from({ length: 21 }, (_, n) => (
              <option key={n} value={n / 2}>
                {n / 2} / 10
              </option>
            ))}
          </select>
        </div>
        <label className="settings-row">Favorite<input type="checkbox" checked={favorite} onChange={event=>setFavorite(event.target.checked)}/></label>
        <label className="field">Started on<input type="date" value={started} onChange={e=>setStarted(e.target.value)}/></label>
        <label className="field">Finished on<input type="date" value={finished} onChange={e=>setFinished(e.target.value)}/></label>
        {confirm && (
          <div className="notice" role="status">
            Mark this title completed? Unlogged units will remain unlogged and
            earlier history is retained.
          </div>
        )}
        <div className="actions">
          <button className="btn" type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="btn primary" type="submit" disabled={pending}>
            {confirm ? "Confirm completion" : "Save changes"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}
export default function TitleDetail({ id }: { id: string }) {
  const { data, add, edit, remove, startPass, pending } = useWorkspace();
  const [tab, setTab] = useState("overview");
  const [metadataEditor,setMetadataEditor]=useState(false);
  const [editor, setEditor] = useState(false);
  const [entryEditor, setEntryEditor] = useState(false);
  const [newPass, setNewPass] = useState(false);
  const [removeConfirm, setRemoveConfirm] = useState(false);
  const [unitKind, setUnitKind] = useState<UnitKind | null>(null);
  const [notes, setNotes] = useState<string | null>(null);
  const [notesRevision, setNotesRevision] = useState<number | null>(null);
  const title = data?.titles.find((item) => item.title_id === id);
  const entry = data?.entries.find((item) => item.title.title_id === id);
  if (!data) return <PreviewBoundary><></></PreviewBoundary>;
  if (!title)
    return (
      <>
        <PageHeading title="Title unavailable" />
        <EmptyState
          title="This title could not be found"
          action={<ButtonLink href="/discover">Back to Discover</ButtonLink>}
        >
          The title is unavailable to this account.
        </EmptyState>
      </>
    );
  const kind = unitKind ?? mainKind(title);
  const progress = entry && progressFor(entry, kind);
  return (
    <PreviewBoundary>
      <Link
        className="small"
        href={title.medium === "anime" ? "/library/anime" : "/library/reading"}
        prefetch={false}
      >
        ← {title.medium === "anime" ? "My Anime" : "My Manga & Comics"}
      </Link>
      <section className="detail-head">
        <Cover title={title} />
        <div className="info">
          <h1>{title.display_title}</h1>
          {data?.aliases[id]?.length ? (
            <p className="meta">Also known as: {data.aliases[id].join(", ")}</p>
          ) : null}
          <p className="meta">
            {kindLabel(title)} · {data?.formats[id] ?? "Format unknown"} ·{" "}
            {title.release_status ?? "unknown"} ·{" "}
            {title.start_date?.slice(0, 4) ?? "Year unknown"}
          </p>
          {entry && <StatusLabel entry={entry} />}
          <p className="meta">
            Personal rating:{" "}
            {entry?.rating == null ? "Not rated" : `${entry.rating} / 10`} ·
            Source rating unavailable
          </p>
          <div className="actions">
            {entry ? (
              <>
                {entry.status === "completed" ? (
                  <button
                    className="btn primary"
                    onClick={() => setNewPass(true)}
                  >
                    Start {title.medium === "anime" ? "rewatch" : "reread"}
                  </button>
                ) : entry.status === "active" && entry.progress?.resume_unit ? (
                  <QuickLog entry={entry} />
                ) : null}
                <button className="btn" onClick={() => setEditor(true)}>
                  Edit progress
                </button>
                <button className="btn" onClick={() => setEntryEditor(true)}>
                  Status and rating
                </button>
              </>
            ) : (
              <button className="btn primary" onClick={() => add(title)}>
                Add to library
              </button>
            )}
          </div>
        </div>
      </section>
      <StatusTabs
        value={tab}
        onChange={setTab}
        options={[
          ["overview", "Overview"],
          ["progress", "Progress"],
          ["history", "History"],
          ["notes", "Notes"],
        ]}
      />
      <div className="details-body">
        <div className="detail-card">
          {tab === "overview" ? (
            <>
              <h2>Overview</h2>
              {title.metadata_state==="manual"&&<button className="btn" onClick={()=>setMetadataEditor(true)}>Edit metadata</button>}
              <p>
                {title.synopsis ??
                  "Synopsis unavailable."}
              </p>
              <dl className="facts">
                <div>
                  <dt>Media type</dt>
                  <dd>{kindLabel(title)}</dd>
                </div>
                <div>
                  <dt>Format</dt>
                  <dd>{data?.formats[id] || "Unknown"}</dd>
                </div>
                <div>
                  <dt>Release status</dt>
                  <dd>{title.release_status ?? "Unknown"}</dd>
                </div>
                <div>
                  <dt>{title.medium === "anime" ? "Episodes" : "Chapters"}</dt>
                  <dd>{totalFor(title, mainKind(title)) ?? "Total unknown"}</dd>
                </div>
                {title.medium === "reading" && (
                  <div>
                    <dt>Volumes</dt>
                    <dd>{title.volume_total ?? "Total unknown"}</dd>
                  </div>
                )}
                <div>
                  <dt>Source</dt>
                  <dd>{title.source_attribution ?? (title.metadata_state === "manual" ? "Manual catalogue" : "Source unavailable")}</dd>
                </div>
              </dl>
              {communityRatingLabel(title.community_rating) && <p>{communityRatingLabel(title.community_rating)}</p>}
              {title.genres?.length ? <p>{title.genres.join(", ")}</p> : null}
              <hr />
              <h2>Progress</h2>
              {entry ? (
                <>
                  <ProgressDisplay progress={entry.progress} />
                  {entry.progress?.completion_suggested &&
                    entry.status !== "completed" && (
                      <div className="notice">
                        Known total reached. Review and confirm completion using
                        Status and rating.
                      </div>
                    )}
                  <div className="actions">
                    <button className="btn" onClick={() => setTab("progress")}>
                      View logged units
                    </button>
                  </div>
                </>
              ) : (
                <p>Add this title to your library.</p>
              )}
            </>
          ) : tab === "progress" ? (
            <>
              <h2>Progress</h2>
              {entry ? (
                <>
                  {title.medium === "reading" && (
                    <StatusTabs
                      options={[
                        ["chapter", "Chapters"],
                        ["volume", "Volumes"],
                      ]}
                      value={kind}
                      onChange={(value) => setUnitKind(value as UnitKind)}
                    />
                  )}
                  <ProgressDisplay progress={progress} />
                  <div className="actions">
                    <button
                      className="btn primary"
                      onClick={() => setEditor(true)}
                    >
                      Edit progress
                    </button>
                  </div>
                  <div className="unit-checklist">
                    {currentSession(entry).units.filter(
                      (item) => item.unit_kind === kind,
                    ).length ? (
                      currentSession(entry)
                        .units.filter((item) => item.unit_kind === kind)
                        .map((item) => (
                          <div key={item.unit_id} className="unit-row">
                            <span>
                              {kind[0].toUpperCase() + kind.slice(1)}{" "}
                              {item.display_label}
                              {item.is_extra ? " · Extra" : ""}
                            </span>
                            <span
                              className={
                                item.state === "completed"
                                  ? "status completed"
                                  : "muted"
                              }
                            >
                              {item.state === "completed"
                                ? "✓ Completed"
                                : item.state === "skipped"
                                  ? "Skipped"
                                  : "Unlogged"}
                            </span>
                          </div>
                        ))
                    ) : (
                      <p>
                        No unit catalogue yet. Enter an explicit unit label in
                        the progress editor.
                      </p>
                    )}
                  </div>
                </>
              ) : (
                <p>Add this title first.</p>
              )}
            </>
          ) : tab === "history" ? (
            <>
              <h2>History</h2>
              {entry && entry.sessions.length > 1 && (
                <div>
                  {entry.sessions.map((session) => (
                    <div key={session.id} className="unit-row">
                      <span>Pass {session.number}</span>
                      <span>
                        {
                          session.units.filter(
                            (item) => item.state === "completed",
                          ).length
                        }{" "}
                        units completed
                      </span>
                    </div>
                  ))}
                </div>
              )}
              {data?.activity.some((event) => event.title.title_id === id) ? (
                <ActivityRows
                  events={data.activity.filter(
                    (event) => event.title.title_id === id,
                  )}
                />
              ) : (
                <p>No recorded activity.</p>
              )}
            </>
          ) : (
            <>
              <h2>Private notes</h2>
              {entry ? (
                <>
                  <p>
                    Private notes saved to your account.
                  </p>
                  <label className="field">
                    Notes
                    <textarea
                      maxLength={3000}
                      value={notes ?? entry.private_notes ?? ""}
                      onChange={(event) => { if (notesRevision === null) setNotesRevision(entry.revision); setNotes(event.target.value); }}
                    />
                  </label>
                  {notesRevision !== null && notesRevision !== entry.revision && <div className="notice" role="status">This entry changed. Copy any draft text you need, then load current notes before editing again. <button className="btn" onClick={()=>{setNotes(null);setNotesRevision(null);}}>Load current notes</button></div>}
                  <button
                    className="btn primary"
                    disabled={pending || (notesRevision !== null && notesRevision !== entry.revision)}
                    onClick={async () => {
                      if (!await edit(entry.entry_id, {
                        private_notes: notes ?? entry.private_notes ?? null,
                      }, notesRevision ?? entry.revision)) return;
                      setNotes(null); setNotesRevision(null);
                    }}
                  >
                    Save notes
                  </button>
                </>
              ) : (
                <p>Add this title before adding notes.</p>
              )}
            </>
          )}
        </div>
        <aside className="detail-card">
          <h2>My progress</h2>
          {entry ? (
            <>
              <p className="meta">
                {currentSession(entry).number ? "Pass "+currentSession(entry).number : "No session"} · {statusLabel(entry)}
              </p>
              <ProgressDisplay progress={entry.progress} />
              <hr />
              <dl className="facts">
                <div>
                  <dt>Status</dt>
                  <dd>{statusLabel(entry)}</dd>
                </div>
                <div>
                  <dt>Rating</dt>
                  <dd>
                    {entry.rating === null ? "Not rated" : `${entry.rating}/10`}
                  </dd>
                </div>
                <div>
                  <dt>Resume</dt>
                  <dd>
                    {entry.progress?.resume_unit?.display_label ??
                      "Next unit unknown"}
                  </dd>
                </div>
                {title.medium === "reading" && (
                  <div>
                    <dt>Volumes</dt>
                    <dd>
                      {progressFor(entry, "volume").completed_canonical} read
                    </dd>
                  </div>
                )}
              </dl>
              <hr />
              <div className="actions">
                <button className="btn" onClick={() => setEntryEditor(true)}>
                  Edit entry
                </button>
                <button
                  className="btn danger"
                  onClick={() => setRemoveConfirm(true)}
                >
                  Remove library entry
                </button>
              </div>
            </>
          ) : (
            <p>Not in your library.</p>
          )}
        </aside>
      </div>
      {entry && editor && (
        <ProgressEditor key={entry.revision + ":" + currentSession(entry).revision} entry={entry} onClose={() => setEditor(false)} />
      )}
      {entry && entryEditor && (
        <EntryEditor key={entry.revision} entry={entry} onClose={() => setEntryEditor(false)} />
      )}
      {entry && newPass && (
        <Dialog
          title="Start another session?"
          onClose={() => setNewPass(false)}
        >
          <p>
            The new pass begins with zero logged units. All previous sessions,
            ratings and notes are preserved in your account.
          </p>
          <div className="actions">
            <button className="btn" onClick={() => setNewPass(false)}>
              Cancel
            </button>
            <button
              className="btn primary"
              disabled={pending}
              onClick={async () => {
                if (!await startPass(entry.entry_id)) return;
                setNewPass(false);
              }}
            >
              Start session
            </button>
          </div>
        </Dialog>
      )}
      {entry && removeConfirm && (
        <Dialog
          title="Remove library title?"
          onClose={() => setRemoveConfirm(false)}
        >
          <p>
            This removes the title from your library. Its history is retained.
          </p>
          <div className="actions">
            <button className="btn" onClick={() => setRemoveConfirm(false)}>
              Cancel
            </button>
            <button
              className="btn danger"
              onClick={() => remove(entry.entry_id)}
            >
              Remove
            </button>
          </div>
        </Dialog>
      )}
      {metadataEditor&&<ManualDialog key={title.revision} initial={title} onClose={()=>setMetadataEditor(false)}/>}
    </PreviewBoundary>
  );
}
