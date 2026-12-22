import Link from "next/link";
export default function NotFound() {
  return (
    <main className="page">
      <h1>Page unavailable</h1>
      <p>This page could not be found.</p>
      <Link className="btn" href="/">
        Return home
      </Link>
    </main>
  );
}
