import { redirect } from "next/navigation";
import { serverAuth, verifiedIdentity } from "../../lib/auth/server";
import { Shell } from "../../components/shell";

export const dynamic = "force-dynamic";
export default async function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  let subject: string | null = null;
  try {
    const client = await serverAuth();
    subject = client && (await verifiedIdentity(client));
  } catch {
    subject = null;
  }
  if (!subject) redirect("/login");
  return (
    <Shell key={subject}>
      {children}
    </Shell>
  );
}
