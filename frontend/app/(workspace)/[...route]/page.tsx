import { notFound } from "next/navigation";
import WorkspaceScreen from "../../../components/workspace-screen";
export const dynamic = "force-dynamic";
export default async function WorkspacePage({
  params,
}: {
  params: Promise<{ route: string[] }>;
}) {
  const { route } = await params;
  const path = route.join("/");
  const permitted = [
    "dashboard",
    "discover",
    "library/anime",
    "library/reading",
    "library/all",
    "settings",
    "onboarding",
    "calendar",
    "collections",
    "activity",
    "statistics",
    "recommendations",
  ];
  if (
    !permitted.includes(path) &&
    !(
      route.length === 2 &&
      route[0] === "title" &&
      /^[0-9a-f-]{36}$/i.test(route[1])
    )
  )
    notFound();
  return <WorkspaceScreen path={path} />;
}
