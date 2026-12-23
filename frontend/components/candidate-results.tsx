"use client";

import { useEffect, useRef, useState } from "react";
import { coreApi } from "../lib/api-client";
import type { components } from "../lib/contracts/foundation.generated";
import { communityRatingLabel, kindLabel, contentVisible, type MediaKind } from "../lib/workspace-model";
import { Cover, Dialog, EmptyState, ErrorState, SectionHeading, Skeleton } from "./ui";
import { useWorkspace } from "./workspace-state";
import { SpoilerContent } from "./spoiler";

type Candidate = components["schemas"]["CatalogueCandidate"];
type Page = components["schemas"]["CandidatePage"];

function candidateKey(candidate: Candidate) {
  const { provider, source_type, source_id } = candidate.source;
  return [provider, source_type, source_id].join(":");
}

function totalLabel(candidate: Candidate) {
  const anime = candidate.medium === "anime";
  const total = anime ? candidate.episode_total : candidate.chapter_total;
  const reported = anime ? candidate.reported_episode_count : candidate.reported_chapter_count;
  const unit = anime ? "episodes" : "chapters";
  return total !== null
    ? total + " " + unit
    : reported !== null
      ? reported + " reported " + unit + " · final total unknown"
      : "Total unknown";
}

function CandidateMetadata({ candidate }: { candidate: Candidate }) {
  const rating = communityRatingLabel(candidate.community_rating);
  return (
    <>
      <p className="meta">{kindLabel(candidate)} · {totalLabel(candidate)}</p>
      <p className="meta">Source: {candidate.source.attribution}</p>
      {rating && <p className="meta">{rating}</p>}
    </>
  );
}

export function CandidateResults({ query, mediaType }: { query: string; mediaType: MediaKind | "" }) {
  const { catalogueCapabilities, pending, addCandidate, profile } = useWorkspace();
  const [page, setPage] = useState<Page | null>(null);
  const [error, setError] = useState(false);
  const [loading, setLoading] = useState(true);
  const [detail, setDetail] = useState<Candidate | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState(false);
  const searchAbort = useRef<AbortController | null>(null);
  const detailAbort = useRef<AbortController | null>(null);

  function load(offset: number) {
    searchAbort.current?.abort();
    const controller = new AbortController();
    searchAbort.current = controller;
    setLoading(true);
    setError(false);
    void coreApi.candidates(
      { query, media_type: mediaType || undefined, offset, limit: 10 },
      controller.signal
    ).then(result => {
      if (controller.signal.aborted) return;
      setPage(previous => {
        if (!previous || !offset) return result;
        const seen = new Set(previous.items.map(candidateKey));
        return { ...result, items: [...previous.items, ...result.items.filter(item => !seen.has(candidateKey(item)))] };
      });
    }).catch(() => {
      if (!controller.signal.aborted) setError(true);
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
  }

  useEffect(() => {
    const timer = setTimeout(() => load(0), 0);
    return () => {
      clearTimeout(timer);
      searchAbort.current?.abort();
      detailAbort.current?.abort();
    };
    // The parent keys this component by the submitted query and media type.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function openDetail(candidate: Candidate) {
    detailAbort.current?.abort();
    const controller = new AbortController();
    detailAbort.current = controller;
    setDetail(candidate);
    setDetailLoading(true);
    setDetailError(false);
    void coreApi.candidate(candidate.source, controller.signal).then(result => {
      if (!controller.signal.aborted && candidateKey(result) === candidateKey(candidate)) setDetail(result);
    }).catch(() => {
      if (!controller.signal.aborted) setDetailError(true);
    }).finally(() => {
      if (!controller.signal.aborted) setDetailLoading(false);
    });
  }

  function closeDetail() {
    detailAbort.current?.abort();
    setDetail(null);
  }

  function addButton(candidate: Candidate) {
    return (
      <button
        className="btn primary"
        type="button"
        disabled={pending || !catalogueCapabilities.candidateImport}
        onClick={async () => { if (await addCandidate(candidate.source)) closeDetail(); }}
      >
        Add to library
      </button>
    );
  }

  return (
    <section>
      <SectionHeading title="External catalogue results" />
      {!catalogueCapabilities.candidateImport && (
        <p className="notice">Library import is unavailable. Your personal library remains available.</p>
      )}
      {loading && !page ? <Skeleton /> : null}
      {error && (
        <ErrorState title="External catalogue unavailable" message="You can still search your own catalogue and add titles manually." retry={() => load(0)} />
      )}
      {!!page?.items.length && (
        <div className="grid">
          {page.items.filter(candidate=>contentVisible(candidate,profile?.preferences?.mature_filter)).map(candidate => (
            <article className="poster-card" key={candidateKey(candidate)}>
              <Cover title={candidate} />
              <h3>{candidate.display_title}</h3>
              <CandidateMetadata candidate={candidate} />
              <button className="btn" type="button" onClick={() => openDetail(candidate)}>View details</button>
              {addButton(candidate)}
            </article>
          ))}
        </div>
      )}
      {page && !page.items.length && !loading && !error && (
        <EmptyState title="No external results">Try a different search or add a title manually.</EmptyState>
      )}
      {page && page.next_offset !== null && (
        <button className="btn" type="button" disabled={loading} onClick={() => load(page.next_offset!)}>Load more results</button>
      )}
      {detail && (
        <Dialog title={detail.display_title} onClose={closeDetail}>
          <Cover title={detail} />
          <CandidateMetadata candidate={detail} />
          {detailLoading && <p role="status">Loading title details…</p>}
          {detailError && <ErrorState title="Could not load details" message="The displayed search result remains available." retry={() => openDetail(detail)} />}
          {detail.synopsis?<SpoilerContent label="synopsis"><p>{detail.synopsis}</p></SpoilerContent>:<p>Synopsis unavailable.</p>}
          {detail.aliases.length > 0 && <p>Alternative titles: {detail.aliases.join(", ")}</p>}
          {detail.format && <p>Format: {detail.format}</p>}
          <p>Release status: {detail.release_status}</p>
          {detail.start_date && <p>Started: {detail.start_date}</p>}
          {detail.end_date && <p>Ended: {detail.end_date}</p>}
          {detail.episode_duration_minutes !== null && <p>Episode duration: {detail.episode_duration_minutes} minutes</p>}
          {detail.medium === "reading" && <p>Volumes: {detail.volume_total ?? "Total unknown"}</p>}
          {!!detail.genres?.length && <p>Genres: {detail.genres.join(", ")}</p>}
          {!!detail.categories?.length && <p>Categories: {detail.categories.join(", ")}</p>}
          <div className="actions">{addButton(detail)}<button className="btn" onClick={closeDetail}>Close</button></div>
        </Dialog>
      )}
    </section>
  );
}
