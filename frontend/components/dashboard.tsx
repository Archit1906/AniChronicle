"use client";
import Link from "next/link";
import { useState } from "react";
import { displayOccurrence, HistoricalDateFields, useHistoricalDate } from "./advanced-tracking";
import { BookOpen, Monitor, Check, Bookmark, ArrowRight } from "lucide-react";
import { useWorkspace, PreviewBoundary } from "./workspace-state";
import {
  AddTitleLink,
  ButtonLink,
  Cover,
  Dialog,
  EmptyState,
  PageHeading,
  ProgressDisplay,
  SectionHeading,
} from "./ui";
import {
  kindLabel,
  type Activity,
  type PreviewEntry,
} from "../lib/workspace-model";

export function QuickLog({ entry }: { entry: PreviewEntry }) {
  const { next, pending } = useWorkspace();
  const nextUnit = entry.progress?.resume_unit;
  if (entry.status !== "active")
    return (
      <ButtonLink href={`/title/${entry.title.title_id}`}>Details</ButtonLink>
    );
  return nextUnit ? (
    <button
      className="btn primary"
      type="button"
      disabled={pending} onClick={() => next(entry.entry_id)}
    >
      Log {nextUnit.unit_kind} {nextUnit.display_label}
    </button>
  ) : (
    <ButtonLink href={`/title/${entry.title.title_id}`} primary>
      Edit progress
    </ButtonLink>
  );
}
function Continue({ entry }: { entry: PreviewEntry }) {
  return (
    <article className="continue">
      <Link href={`/title/${entry.title.title_id}`} prefetch={false}>
        <Cover title={entry.title} thumb />
      </Link>
      <div className="entry-info">
        <h3>
          <Link href={`/title/${entry.title.title_id}`} prefetch={false}>
            {entry.title.display_title}
          </Link>
        </h3>
        <p className="muted">
          {kindLabel(entry.title)}
          {entry.progress?.last_completed_label &&
            ` · Last ${entry.progress.unit_kind} ${entry.progress.last_completed_label}`}
        </p>
        <ProgressDisplay progress={entry.progress} />
      </div>
      <QuickLog entry={entry} />
    </article>
  );
}
function EventCorrection({event,onClose}:{event:Activity;onClose:()=>void}){
  const {progressCommand,pending}=useWorkspace();
  const date=useHistoricalDate({time_precision:event.time_precision,occurred_at:event.occurred_at,occurred_on:event.occurred_on,personal_note:event.personal_note});
  const [review,setReview]=useState<ReturnType<typeof date.fields>>(null);
  const [error,setError]=useState("");
  return <Dialog title="Correct historical date" onClose={onClose}>
    <p>{event.title.display_title} · {event.unit_kind} {event.unit_label}</p>
    <form onSubmit={async e=>{e.preventDefault();if(!review){const fields=date.fields();if(!fields){setError("Enter a valid date or timestamp.");return;}setReview(fields);return;}
      if(await progressCommand(event.entry_id,event.session_id,{action:"correct_event",event_id:event.event_id,...review},event.session_revision??undefined))onClose();}}>
      <HistoricalDateFields state={date} disabled={!!review||pending}/>
      {error&&<p role="alert">{error}</p>}{review&&<div className="notice">Record the revised date and note while retaining the earlier event.</div>}
      <div className="actions"><button type="button" className="btn" onClick={review?()=>setReview(null):onClose}>{review?"Review again":"Cancel"}</button><button type="submit" className="btn primary" disabled={pending}>{review?"Confirm date correction":"Review date correction"}</button></div>
    </form>
  </Dialog>;
}
export function ActivityRows({ events, detailed=false }: { events: Activity[];detailed?:boolean }) {
  const { undo, pending, profile, progressCommand } = useWorkspace();
  const [confirmation, setConfirmation] = useState<Activity | null>(null);
  const [correction,setCorrection]=useState<Activity|null>(null);
  const [reverseBatch,setReverseBatch]=useState<Activity|null>(null);
  const formatter = new Intl.DateTimeFormat("en-CA", { timeZone: profile?.time_zone ?? "UTC", year:"numeric", month:"2-digit", day:"2-digit" });
  const localDate = (instant: string) => {
    const parts = Object.fromEntries(formatter.formatToParts(new Date(instant)).map(part => [part.type,part.value]));
    return parts.year+"-"+parts.month+"-"+parts.day;
  };
  return (
    <>
      <div className="list-box">
        {events.map(event => (
          <div className="activity-row" key={event.event_id}>
            <span className="activity-date">
              {event.time_precision === "unknown" ? "Date unknown" : event.occurred_on ??
                (event.occurred_at ? localDate(event.occurred_at) : "Date unknown")}
            </span>
            <div>
              <h3><Link href={`/title/${event.title.title_id}`} prefetch={false}>{event.title.display_title}</Link></h3>
              <div className="activity-sub">
                {event.action === "complete" ? "Completed" : event.action === "clear" || event.action === "correct" ? "Corrected" : event.action === "undo" ? "Undone" : event.action}
                {" · "}{event.unit_kind && event.unit_kind+" "}{event.unit_label}
              </div>
              {detailed&&<p className="meta">Pass {event.session_number??"unknown"} · {displayOccurrence(event.time_precision,event.occurred_at,event.occurred_on,profile?.time_zone??"UTC")} · {event.effective?"Effective":"Historical"}</p>}
              {event.personal_note&&detailed&&<p className="meta">{event.personal_note}</p>}
              {(event.time_precision === "unknown"||detailed) && <div className="meta">Recorded {detailed?displayOccurrence("instant",event.recorded_at,null,profile?.time_zone??"UTC"):localDate(event.recorded_at)}</div>}
            </div>
            <div className="actions">
              {event.undo_eligible && <button type="button" className="btn" disabled={pending} onClick={()=>setConfirmation(event)}>Undo event</button>}
              {detailed&&event.correction_eligible&&<button type="button" className="btn" disabled={pending} onClick={()=>setCorrection(event)}>Correct date</button>}
              {detailed&&event.undo_eligible&&event.operation_id&&<button type="button" className="btn" disabled={pending} onClick={()=>setReverseBatch(event)}>Reverse operation</button>}
            </div>
          </div>
        ))}
      </div>
      {correction&&<EventCorrection event={correction} onClose={()=>setCorrection(null)}/>}
      {reverseBatch&&<Dialog title="Reverse entire operation?" onClose={()=>setReverseBatch(null)}>
        <p>Reverse every event in this operation together. If any unit has a newer change, the operation will be rejected without changing history.</p>
        <div className="actions"><button className="btn" onClick={()=>setReverseBatch(null)}>Cancel</button><button className="btn primary" disabled={pending} onClick={async()=>{if(await progressCommand(reverseBatch.entry_id,reverseBatch.session_id,{action:"undo_operation",target_operation_id:reverseBatch.operation_id},reverseBatch.session_revision??undefined))setReverseBatch(null);}}>Confirm operation reversal</button></div>
      </Dialog>}
      {confirmation && <Dialog title="Undo progress event?" onClose={()=>setConfirmation(null)}>
        <p>Undo the logged change for {confirmation.title.display_title} · {confirmation.unit_kind} {confirmation.unit_label}. The original history will be retained.</p>
        <div className="actions">
          <button className="btn" onClick={()=>setConfirmation(null)}>Cancel</button>
          <button className="btn primary" disabled={pending} onClick={async()=>{if(await undo(confirmation.session_id,confirmation.event_id))setConfirmation(null);}}>Confirm undo</button>
        </div>
      </Dialog>}
    </>
  );
}
export default function Dashboard() {
  const { data } = useWorkspace();
  const entries = data?.entries ?? [];
  const continueEntries = data?.dashboard?.continue_items.map(item=>entries.find(entry=>entry.entry_id===item.entry_id)).filter((entry):entry is PreviewEntry=>!!entry) ?? entries;
  const watching = continueEntries.filter(
    (entry) => entry.status === "active" && entry.title.medium === "anime",
  );
  const reading = continueEntries.filter(
    (entry) => entry.status === "active" && entry.title.medium === "reading",
  );
  const metrics = [
    {
      label: "Watching",
      value: data?.dashboard?.watching ?? watching.length,
      href: "/library/anime?status=active",
      Icon: Monitor,
    },
    {
      label: "Reading",
      value: data?.dashboard?.reading ?? reading.length,
      href: "/library/reading?status=active",
      Icon: BookOpen,
    },
    {
      label: "Completed titles",
      value: data?.dashboard?.completed ?? entries.filter((e) => e.status === "completed").length,
      href: "/library/all?status=completed",
      Icon: Check,
    },
    {
      label: "Planned",
      value: data?.dashboard?.planned ?? entries.filter((e) => e.status === "planned").length,
      href: "/library/all?status=planned",
      Icon: Bookmark,
    },
  ];
  return (
    <>
      <PageHeading title="Dashboard" action={data && <AddTitleLink />} />
      <PreviewBoundary>
        {!data ? (
          <EmptyState
            title="Library services are unavailable"
            action={<ButtonLink href="/account">Your account</ButtonLink>}
          >
            Your workspace could not be loaded. Try again.
          </EmptyState>
        ) : !entries.length ? (
          <EmptyState
            title="Your library is empty"
            action={
              <>
                <AddTitleLink />
                <ButtonLink href="/discover?manual=1">Add manually</ButtonLink>
              </>
            }
          >
            Add a title to start tracking episodes and chapters.
          </EmptyState>
        ) : (
          <>
            <div className="stats">
              {metrics.map(({ label, value, href, Icon }) => (
                <Link href={href} prefetch={false} key={label} className="stat">
                  <div>
                    {label}
                    <strong>{value}</strong>
                    {label === "Completed titles" && <span className="meta">{data.dashboard?.historical_completed_titles ?? 0} ever completed · {data.dashboard?.completed_sessions ?? 0} completed sessions</span>}
                  </div>
                  <Icon className="stat-icon" size={22} />
                </Link>
              ))}
            </div>
            <div className="split">
              <section>
                <SectionHeading
                  title="Continue watching"
                  href="/library/anime?status=active"
                />
                {watching.length ? (
                  <div className="list-box">
                    {watching.slice(0, 3).map((entry) => (
                      <Continue entry={entry} key={entry.entry_id} />
                    ))}
                  </div>
                ) : (
                  <EmptyState title="No active anime">
                    Add an anime or start watching a planned title.
                  </EmptyState>
                )}
              </section>
              <section>
                <SectionHeading
                  title="Continue reading"
                  href="/library/reading?status=active"
                />
                {reading.length ? (
                  <div className="list-box">
                    {reading.slice(0, 3).map((entry) => (
                      <Continue entry={entry} key={entry.entry_id} />
                    ))}
                  </div>
                ) : (
                  <EmptyState title="Nothing in progress">
                    Add a reading title to get started.
                  </EmptyState>
                )}
              </section>
            </div>
            <div className="split">
              <section>
                <SectionHeading
                  title="Recent activity"
                  href="/activity"
                  label="View activity"
                />
                {data.activity.length ? (
                  <ActivityRows events={(data.dashboard?.recent_activity ?? data.activity).slice(0, 4)} />
                ) : (
                  <EmptyState title="No recent activity">
                    Log a unit to see it here.
                  </EmptyState>
                )}
              </section>
              <section>
                <SectionHeading title="Upcoming releases" />
                <div className="state-panel">
                  <h3>Release dates unavailable</h3>
                  <p>
                    No reliable release schedule is available in the manual-tracking
                    preview.
                  </p>
                  <Link className="text-link" href="/calendar" prefetch={false}>
                    Calendar availability <ArrowRight size={15} />
                  </Link>
                </div>
              </section>
            </div>
            <Link className="text-link" href="/statistics" prefetch={false}>
              View statistics <ArrowRight size={15} />
            </Link>
          </>
        )}
      </PreviewBoundary>
    </>
  );
}
