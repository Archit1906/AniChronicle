"use client";
import Dashboard, { ActivityRows } from "./dashboard";
import Discover from "./discover";
import Library from "./library";
import TitleDetail from "./title-detail";
import Settings from "./settings";
import { useWorkspace, PreviewBoundary } from "./workspace-state";
import { ButtonLink, EmptyState, PageHeading, Poster } from "./ui";

function Supporting({ path }: { path: string }) {
  const { data } = useWorkspace();
  const names: Record<string, string> = {
    calendar: "Calendar",
    collections: "Collections",
    activity: "Activity",
    statistics: "Statistics",
    recommendations: "Recommendations",
  };
  return (
    <>
      <PageHeading title={names[path] ?? "Workspace"} />
      <PreviewBoundary>
        {path === "activity" && data?.activity.length ? (
          <ActivityRows events={data.activity} />
        ) : path === "activity" ? (<EmptyState title="No recorded activity">Log a unit to begin your history.</EmptyState>) : path === "collections" && data ? (
          <>
            <p className="notice">
              Collection editing is a future
              service.
            </p>
            <div className="section-title">
              <h2>Favorites</h2>
            </div>
            {data.entries.some((e) => e.favorite) ? (
              <div className="grid">
                {data.entries
                  .filter((e) => e.favorite)
                  .map((e) => (
                    <Poster title={e.title} key={e.entry_id} entry={e} />
                  ))}
              </div>
            ) : (
              <EmptyState title="No favorites in your library">
                Collection management is planned for a later phase.
              </EmptyState>
            )}
          </>
        ) : path === "statistics" && data ? (
          <>
            <p className="notice">
              Current library counts only. Complete historical analytics are not
              enabled.
            </p>
            <div className="stats">
              {[
                ["Titles", data.entries.length],
                [
                  "Completed titles",
                  data.entries.filter((e) => e.status === "completed").length,
                ],
              ].map(([label, value]) => (
                <div className="stat" key={label}>
                  <div>
                    {label}
                    <strong>{value}</strong>
                  </div>
                </div>
              ))}
            </div>
            <EmptyState title="Detailed analytics unavailable">
              Verified history, time coverage and server aggregates are required
              for statistics.
            </EmptyState>
          </>
        ) : (
          <EmptyState
            title={`${names[path] ?? "Feature"} unavailable`}
            action={
              <ButtonLink href="/dashboard">Return to dashboard</ButtonLink>
            }
          >
            {path === "calendar"
              ? "No approved release schedule is available."
              : path === "recommendations"
                ? "Approved discovery candidates and recommendation services are pending."
                : "This service will be implemented in a later phase."}
          </EmptyState>
        )}
      </PreviewBoundary>
    </>
  );
}
export default function WorkspaceScreen({ path }: { path: string }) {
  if (path === "dashboard") return <Dashboard />;
  if (path === "discover") return <Discover />;
  if (
    path === "library/anime" ||
    path === "library/reading" ||
    path === "library/all"
  )
    return (
      <Library
        key={path}
        reading={path.endsWith("reading")}
        mixed={path.endsWith("all")}
      />
    );
  if (path.startsWith("title/"))
    return <TitleDetail key={path} id={path.slice(6)} />;
  if (path === "settings" || path === "onboarding")
    return <Settings onboarding={path === "onboarding"} />;
  return <Supporting path={path} />;
}
