"use client";
import Link from "next/link";
import { useState } from "react";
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
export function ActivityRows({ events }: { events: Activity[] }) {
  const { undo, pending, profile } = useWorkspace();
  const [confirmation, setConfirmation] = useState<Activity | null>(null);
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
              {event.time_precision === "unknown" && <div className="meta">Recorded {localDate(event.recorded_at)}</div>}
            </div>
            {event.undo_eligible && <button type="button" className="btn" disabled={pending} onClick={()=>setConfirmation(event)}>Undo event</button>}
          </div>
        ))}
      </div>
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
                    {label === "Completed titles" && <span className="meta">{data.dashboard?.completed_sessions ?? 0} completed sessions</span>}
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
