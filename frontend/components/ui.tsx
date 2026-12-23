"use client";
import Link from "next/link";
import { FavoriteToggle } from "./organization-controls";
import { useEffect, useRef, type ReactNode } from "react";
import {
  BookOpen,
  Monitor,
  Search,
  X,
  AlertCircle,
  Plus,
  Check,
  Bookmark,
  Pause,
  CircleStop,
  Play,
  ArrowRight,
} from "lucide-react";
import {
  kindLabel,
  communityRatingLabel,
  statusLabel,
  progressFor,
  type Title,
  type Entry,
  type PreviewEntry,
  type Progress,
} from "../lib/workspace-model";

export function Brand() {
  return (
    <Link className="wordmark" href="/">
      <span className="mark">
        <BookOpen size={21} aria-hidden="true" />
      </span>
      AniChronicles
    </Link>
  );
}
export function ButtonLink({
  href,
  children,
  primary = false,
  className = "",
}: {
  href: string;
  children: ReactNode;
  primary?: boolean;
  className?: string;
}) {
  return (
    <Link
      className={`btn ${primary ? "primary" : ""} ${className}`}
      href={href}
      prefetch={false}
    >
      {children}
    </Link>
  );
}
export function PageHeading({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
}) {
  return (
    <div className="page-title">
      <div>
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}
export function SectionHeading({
  title,
  href,
  label,
}: {
  title: string;
  href?: string;
  label?: string;
}) {
  return (
    <div className="section-title">
      <h2>{title}</h2>
      {href && (
        <Link href={href} prefetch={false}>
          {label ?? "View all"} <ArrowRight size={15} />
        </Link>
      )}
    </div>
  );
}
export function Cover({
  title,
  thumb = false,
}: {
  title: Pick<Title, "medium" | "display_title">;
  thumb?: boolean;
}) {
  const Icon = title.medium === "anime" ? Monitor : BookOpen;
  return (
    <div
      className={`cover ${thumb ? "thumb" : ""}`}
      role="img"
      aria-label={`Cover unavailable for ${title.display_title}`}
    >
      <span className="cover-symbol">
        <Icon size={thumb ? 17 : 25} aria-hidden="true" />
      </span>
      {!thumb && (
        <>
          <span className="cover-name">{title.display_title}</span>
          <span className="cover-caption">Cover unavailable</span>
        </>
      )}
    </div>
  );
}
export function StatusLabel({ entry }: { entry: Entry }) {
  const Icon = {
    active: Play,
    completed: Check,
    planned: Bookmark,
    on_hold: Pause,
    dropped: CircleStop,
  }[entry.status];
  return (
    <span className={`status ${entry.status}`}>
      <Icon size={14} aria-hidden="true" />
      {statusLabel(entry)}
    </span>
  );
}
export function ProgressDisplay({
  progress,
}: {
  progress: Progress | null | undefined;
}) {
  if (!progress) return <p className="muted">Progress unavailable</p>;
  const noun =
    progress.unit_kind === "episode"
      ? "episodes"
      : progress.unit_kind === "chapter"
        ? "chapters"
        : "volumes";
  return (
    <div className="progress-display">
      {progress.percentage !== null && (
        <div
          className="progress"
          role="progressbar"
          aria-label={`${noun} completed`}
          aria-valuenow={Math.round(progress.percentage)}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <span style={{ width: `${progress.percentage}%` }} />
        </div>
      )}
      <span className="progress-note">
        {progress.completed_canonical}
        {progress.expected_total === null
          ? ` ${noun} completed · Total unknown`
          : ` of ${progress.expected_total} ${noun}`}
      </span>
      {progress.completed_extras > 0 && (
        <span className="muted"> · {progress.completed_extras} extra</span>
      )}
      {progress.metadata_mismatch && (
        <span className="notice">Metadata mismatch</span>
      )}
    </div>
  );
}
export function SearchField({
  value,
  onChange,
  onSubmit,
  placeholder = "Search titles",
}: {
  value: string;
  onChange: (value: string) => void;
  onSubmit?: () => void;
  placeholder?: string;
}) {
  return (
    <form
      className="searchbar"
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit?.();
      }}
    >
      <Search size={20} aria-hidden="true" />
      <input
        aria-label={placeholder}
        placeholder={placeholder}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
      {value && (
        <button
          className="bare"
          type="button"
          aria-label="Clear search"
          onClick={() => {
            onChange("");
          }}
        >
          <X size={18} />
        </button>
      )}
    </form>
  );
}
export function SelectField({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: readonly (readonly [string, string])[];
}) {
  return (
    <select
      className="select"
      aria-label={label}
      title={label}
      value={value}
      onChange={(event) => onChange(event.target.value)}
    >
      {options.map(([v, text]) => (
        <option key={v} value={v}>
          {text}
        </option>
      ))}
    </select>
  );
}
export function StatusTabs({
  value,
  onChange,
  options,
}: {
  value: string;
  onChange: (value: string) => void;
  options: readonly (readonly [string, string])[];
}) {
  return (
    <div className="tabs" role="group" aria-label="Filter options">
      {options.map(([v, label]) => (
        <button
          key={v}
          type="button"
          aria-pressed={value === v}
          className={`tab ${value === v ? "selected" : ""}`}
          onClick={() => onChange(v)}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
export function EmptyState({
  title,
  children,
  action,
}: {
  title: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <section className="state-panel">
      <BookOpen size={26} className="accent" aria-hidden="true" />
      <h2>{title}</h2>
      <p>{children}</p>
      {action && <div className="actions">{action}</div>}
    </section>
  );
}
export function ErrorState({
  title = "Something went wrong",
  message,
  retry,
}: {
  title?: string;
  message: string;
  retry?: () => void;
}) {
  return (
    <section className="state-panel" role="alert">
      <AlertCircle size={25} className="danger" aria-hidden="true" />
      <h2>{title}</h2>
      <p>{message}</p>
      {retry && (
        <button className="btn" type="button" onClick={retry}>
          Retry
        </button>
      )}
    </section>
  );
}
export function Skeleton() {
  return (
    <div className="skeleton-grid" aria-label="Loading" role="status">
      {Array.from({ length: 4 }, (_, n) => (
        <div key={n} className="skeleton-card">
          <div className="skeleton poster" />
          <div className="skeleton line" />
        </div>
      ))}
    </div>
  );
}
export function Dialog({
  title,
  children,
  onClose,
}: {
  title: string;
  children: ReactNode;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const opener = useRef<HTMLElement | null>(null);
  useEffect(() => {
    const node = ref.current;
    opener.current =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
    node?.showModal();
    return () => {
      node?.close();
      opener.current?.focus();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby="dialog-title"
      className="dialog"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <div className="section-title">
        <h2 id="dialog-title">{title}</h2>
        <button
          className="icon-btn"
          type="button"
          title="Close"
          aria-label="Close dialog"
          onClick={onClose}
        >
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function Poster({
  title,
  entry,
  action,
}: {
  title: Title;
  entry?: PreviewEntry;
  action?: ReactNode;
}) {
  const volumes =
    entry && title.medium === "reading" ? progressFor(entry, "volume") : null;
  return (
    <article className="poster-card">
      <Link
        href={`/title/${title.title_id}`}
        prefetch={false}
        aria-label={`Open ${title.display_title}`}
      >
        <Cover title={title} />
      </Link>
      <h3>
        <Link href={`/title/${title.title_id}`} prefetch={false}>
          {title.display_title}
        </Link>
      </h3>
      <div className="meta">
        {kindLabel(title)} ·{" "}
        {title.release_status === "completed"
          ? "Completed"
          : title.release_status === "ongoing"
            ? "Ongoing"
            : title.release_status === "upcoming"
              ? "Upcoming"
              : "Release status unknown"}
      </div>
      {title.source_attribution && <p className="meta">Source: {title.source_attribution}</p>}
      {communityRatingLabel(title.community_rating) && <p className="meta">{communityRatingLabel(title.community_rating)}</p>}
      {entry && (
        <>
          <StatusLabel entry={entry} />
          <ProgressDisplay progress={entry.progress} />
          {volumes &&
            (volumes.completed_canonical > 0 ||
              volumes.expected_total !== null) && (
              <ProgressDisplay progress={volumes} />
            )}
          {entry.rating !== null && (
            <p className="meta">Personal rating: {entry.rating} / 10</p>
          )}
        </>
      )}
      {entry&&<FavoriteToggle entry={entry}/>}
      {action}
    </article>
  );
}
export function AddTitleLink() {
  return (
    <ButtonLink primary href="/discover">
      <Plus size={18} aria-hidden="true" /> Add title
    </ButtonLink>
  );
}
