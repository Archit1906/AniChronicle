export default function Loading() {
  return (
    <div className="skeleton-grid" role="status" aria-label="Loading workspace">
      {[0, 1, 2, 3].map((n) => (
        <div className="skeleton-card" key={n}>
          <div className="skeleton poster" />
          <div className="skeleton line" />
        </div>
      ))}
    </div>
  );
}
