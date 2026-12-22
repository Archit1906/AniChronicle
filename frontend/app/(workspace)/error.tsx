"use client";
import { ErrorState } from "../../components/ui";
export default function Error({ reset }: { reset: () => void }) {
  return (
    <ErrorState
      title="Workspace unavailable"
      message="Could not load this page. Try again."
      retry={reset}
    />
  );
}
