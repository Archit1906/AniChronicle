"use client";
import Dashboard from "./dashboard";
import ActivityTimeline from "./activity-timeline";
import Discover from "./discover";
import Library from "./library";
import TitleDetail from "./title-detail";
import Settings from "./settings";
import Collections, {CollectionDetail} from "./collections";
import FranchiseDetail from "./franchise";
import Calendar from "./calendar";
import { useWorkspace, PreviewBoundary } from "./workspace-state";
import { ButtonLink, EmptyState, PageHeading } from "./ui";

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
        {path === "activity" ? <ActivityTimeline/> : path === "statistics" && data ? (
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
  if (path === "collections") return <Collections/>;
  if (path === "collections/favorites") return <Library key={path} reading={false} mixed favoriteOnly/>;
  if (path.startsWith("collections/")) return <PreviewBoundary><CollectionDetail key={path} id={path.slice(12)}/></PreviewBoundary>;
  if (path.startsWith("franchise/")) return <PreviewBoundary><FranchiseDetail key={path} id={path.slice(10)}/></PreviewBoundary>;
  if (path === "calendar") return <PreviewBoundary><Calendar/></PreviewBoundary>;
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
