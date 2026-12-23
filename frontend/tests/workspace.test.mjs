import { test } from "node:test";
import assert from "node:assert/strict";
import {
  addPreviewUnit,
  communityRatingLabel,
  createPreviewEntry,
  currentSession,
  orderedUnits,
  progressFor,
  searchTitles,
  startPreviewSession,
  updateUnit,
  validRating,
} from "../lib/workspace-model.ts";

const reading = {
  title_id: "r",
  display_title: "Violet Observatory",
  medium: "reading",
  reading_type: "manhwa",
  metadata_state: "fixture",
  revision: 1,
  chapter_total: null,
  volume_total: null,
  release_status: "ongoing",
};
const anime = {
  title_id: "a",
  display_title: "Lantern Orbit",
  medium: "anime",
  metadata_state: "fixture",
  revision: 1,
  episode_total: 3,
  release_status: "completed",
};

test("unknown totals, chapter zero, fractional and volume units remain distinct", () => {
  let entry = createPreviewEntry(reading, "active", "entry", "session");
  entry = addPreviewUnit(entry, "0", "chapter", "zero");
  entry = addPreviewUnit(entry, "12.5", "chapter", "fraction");
  entry = addPreviewUnit(entry, "1", "volume", "volume");
  assert.equal(progressFor(entry).completed_canonical, 2);
  assert.equal(progressFor(entry).percentage, null);
  assert.equal(progressFor(entry, "volume").completed_canonical, 1);
  assert.equal(progressFor(entry, "volume").percentage, null);
  assert.deepEqual(
    currentSession(entry).units.map((item) => item.display_label),
    ["0", "12.5", "1"],
  );
  assert.equal(addPreviewUnit(entry, "12.5", "chapter", "dup"), entry);
  assert.equal(
    progressFor(updateUnit(entry, "fraction", "unlogged")).completed_canonical,
    1,
  );
});

test("known ordered episodes reject out-of-range and retain earlier passes", () => {
  const units = orderedUnits(anime, (n) => "episode-" + n);
  let entry = createPreviewEntry(anime, "active", "entry", "session", units);
  entry = addPreviewUnit(entry, "2", "episode", "duplicate-id");
  assert.equal(progressFor(entry).completed_canonical, 1);
  assert.equal(progressFor(entry).resume_unit.display_label, "1");
  assert.equal(addPreviewUnit(entry, "4", "episode", "out-of-range"), entry);
  entry = addPreviewUnit(entry, "1", "episode", "duplicate1");
  const restarted = startPreviewSession(entry, "new-session");
  assert.equal(
    restarted.sessions[0].units.filter((item) => item.state === "completed")
      .length,
    2,
  );
  assert.equal(progressFor(restarted).completed_canonical, 0);
  assert.equal(restarted.sessions.length, 2);
});

test("title search supports aliases, medium filters and honest unknown dates", () => {
  assert.deepEqual(
    searchTitles(
      [reading, anime],
      "Observatory of Violet",
      "manhwa",
      "",
      "",
      "unknown",
      { r: ["Observatory of Violet"] },
    ),
    [reading],
  );
  assert.deepEqual(
    searchTitles([reading, anime], "", "anime", "completed", "", ""),
    [anime],
  );
  assert.deepEqual(searchTitles([reading, anime], "", "", "", "", "2026"), []);
  assert.equal(validRating(null), true);
  assert.equal(validRating(0), true);
  assert.equal(validRating(8.5), true);
  assert.equal(validRating(8.3), false);
});


test("community ratings retain the source scale and missing scores", () => {
  assert.equal(communityRatingLabel({value:82.25,scale:100}), "Community rating: 82.25 / 100");
  assert.equal(communityRatingLabel(null), null);
  assert.equal(communityRatingLabel({value:101,scale:100}), null);
});

test("content visibility never treats an unknown rating as general content", async () => {
  const {contentVisible}=await import("../lib/workspace-model.ts");
  assert.equal(contentVisible({content_rating:null},"known_general_only"),false);
  assert.equal(contentVisible({content_rating:"mature"},"hide_mature"),false);
  assert.equal(contentVisible({content_rating:"general"},"known_general_only"),true);
  assert.equal(contentVisible({content_rating:null},"show"),true);
});
