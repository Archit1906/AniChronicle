"use client";
import Link from "next/link";
import { BookOpen, Monitor, Check, Bookmark, ArrowRight } from "lucide-react";
import { useWorkspace, PreviewBoundary } from "./workspace-state";
import {
  AddTitleLink,
  ButtonLink,
  Cover,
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
  const {undo,pending,data}=useWorkspace();
  return (
    <div className="list-box">
      {events.map((event) => (
        <div className="activity-row" key={event.event_id}>
          <span className="activity-date">
            {event.time_precision === "unknown"
              ? "Date unknown"
              : (event.occurred_on ??
                event.occurred_at?.slice(0, 10) ??
                "Date unknown")}
          </span>
          <div>
            <h3>
              <Link href={`/title/${event.title.title_id}`} prefetch={false}>
                {event.title.display_title}
              </Link>
            </h3>
            <div className="activity-sub">
              {event.action === "complete"
                ? "Completed"
                : event.action === "correct"
                  ? "Corrected"
                  : event.action}{" "}
              · {event.unit_label}
            </div>
          </div>
          {data?.entries.some(entry=>entry.sessions.some(session=>session.id===event.session_id)) && data.activity.find(item=>item.session_id===event.session_id)?.event_id===event.event_id && event.action!=="undo" && <button type="button" className="btn" disabled={pending} onClick={()=>void undo(event.session_id,event.event_id)}>Undo latest event</button>}
        </div>
      ))}
    </div>
  );
}
export default function Dashboard() {
  const { data } = useWorkspace();
  const entries = data?.entries ?? [];
  const watching = entries.filter(
    (entry) => entry.status === "active" && entry.title.medium === "anime",
  );
  const reading = entries.filter(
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
      label: "Completed",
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
            Your real account is available. Catalogue and tracking services will
            be connected in Phase 5.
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
                  <ActivityRows events={data.activity.slice(0, 4)} />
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
