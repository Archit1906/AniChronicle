"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ThemeSwitcher } from "./theme";
import { ButtonLink, PageHeading, SelectField, StatusTabs } from "./ui";
import ProfileFoundation from "../app/account/profile";
import { useWorkspace } from "./workspace-state";
const sections = [
  ["account", "Account"],
  ["appearance", "Appearance"],
  ["preferences", "Preferences"],
  ["privacy", "Privacy"],
  ["sync", "Synchronization"],
  ["data", "Data management"],
] as const;
function localRead(key: string, defaultValue: string) {
  try {
    return typeof window === "undefined"
      ? defaultValue
      : (localStorage.getItem("ani-pref-" + key) ?? defaultValue);
  } catch {
    return defaultValue;
  }
}
function saveLocal(key: string, value: string) {
  try {
    localStorage.setItem("ani-pref-" + key, value);
  } catch {
    /* local storage unavailable */
  }
}
export default function Settings({
  onboarding = false,
}: {
  onboarding?: boolean;
}) {
  const { data, setScenario } = useWorkspace();
  const router = useRouter();
  const [section, setSection] = useState(
    onboarding ? "preferences" : "appearance",
  );
  const [language, setLanguage] = useState("default");
  const [zone, setZone] = useState("device");
  const [motion, setMotion] = useState("system");
  const [spoiler, setSpoiler] = useState("system");
  useEffect(() => {
    const load = () => {
      setLanguage(localRead("language", "default"));
      setZone(localRead("zone", "device"));
      setMotion(localRead("motion", "system"));
      setSpoiler(localRead("spoiler", "system"));
    };
    load();
  }, []);
  const [name, setName] = useState("");
  const [genre, setGenre] = useState("");
  const [media, setMedia] = useState<string[]>([]);
  const pref = (
    key: string,
    value: string,
    update: (value: string) => void,
  ) => {
    update(value);
    saveLocal(key, value);
    if (key === "motion") document.documentElement.dataset.motion = value;
  };
  if (onboarding)
    return (
      <>
        <PageHeading
          title="Welcome to AniChronicles"
          subtitle="Optional preferences. You can skip this step."
        />
        <section className="detail-card dialog-demo">
          <h2>Set up your library</h2>
          <div className="field">
            <label htmlFor="name">Display name (preview only)</label>
            <input
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={80}
            />
          </div>
          <p className="meta">
            Account profile editing is not connected. These optional fields are
            not saved to the server.
          </p>
          <div className="field">
            <label>Theme</label>
            <ThemeSwitcher />
          </div>
          <div className="field">
            <label htmlFor="zone">Time zone</label>
            <select
              id="zone"
              value={zone}
              onChange={(e) => pref("zone", e.target.value, setZone)}
            >
              <option value="device">Device time zone</option>
              <option value="UTC">UTC</option>
              <option value="Asia/Kolkata">Asia/Kolkata</option>
              <option value="Asia/Tokyo">Asia/Tokyo</option>
            </select>
          </div>
          <h3>Preferred media types</h3>
          <div className="segments">
            {["Anime", "Manga", "Manhwa", "Manhua"].map((value) => (
              <button
                type="button"
                key={value}
                className={`btn ${media.includes(value) ? "selected" : ""}`}
                aria-pressed={media.includes(value)}
                onClick={() =>
                  setMedia((list) =>
                    list.includes(value)
                      ? list.filter((v) => v !== value)
                      : [...list, value],
                  )
                }
              >
                {value}
              </button>
            ))}
          </div>
          <div className="field">
            <label htmlFor="genres">Favorite genres (optional)</label>
            <input
              id="genres"
              value={genre}
              onChange={(e) => setGenre(e.target.value)}
              placeholder="Your preferred genres"
            />
          </div>
          <div className="actions">
            {data ? (
              <>
                <button className="btn" type="button" onClick={() => { setScenario("empty"); router.push("/dashboard"); }}>
                  Start with an empty library
                </button>
                <button className="btn primary" type="button" onClick={() => { setScenario("empty"); router.push("/discover"); }}>
                  Add first title
                </button>
              </>
            ) : <ButtonLink href="/dashboard">Skip to dashboard</ButtonLink>}
          </div>
        </section>
      </>
    );
  return (
    <>
      <PageHeading
        title="Settings"
        subtitle="Manage appearance and local preferences."
      />
      <StatusTabs
        value={section}
        onChange={(value) => {
          setSection(value);
          setLanguage(localRead("language", "default"));
          setZone(localRead("zone", "device"));
          setMotion(localRead("motion", "system"));
          setSpoiler(localRead("spoiler", "system"));
        }}
        options={sections}
      />
      <section className="detail-card">
        {section === "account" ? (
          <>
            <h2>Account information</h2>
            <ProfileFoundation />
            <div className="actions">
              <ButtonLink href="/account">Account page</ButtonLink>
              <form action="/auth/logout" method="post">
                <button className="btn" type="submit">
                  Sign out
                </button>
              </form>
            </div>
          </>
        ) : section === "appearance" ? (
          <>
            <h2>Appearance</h2>
            <div className="settings-row">
              <div>
                <h3>Theme</h3>
                <p>Choose how AniChronicles looks on this device.</p>
              </div>
              <ThemeSwitcher />
            </div>
            <div className="settings-row">
              <div>
                <h3>Reduced motion</h3>
                <p>Follow your device setting or reduce visual transitions.</p>
              </div>
              <SelectField
                label="Reduced motion"
                value={motion}
                onChange={(v) => pref("motion", v, setMotion)}
                options={[
                  ["system", "System"],
                  ["reduce", "Reduce motion"],
                ]}
              />
            </div>
          </>
        ) : section === "preferences" ? (
          <>
            <h2>Preferences</h2>
            <p className="meta">
              These preferences are saved on this browser only.
            </p>
            <div className="settings-row">
              <div>
                <h3>Time zone</h3>
                <p>Future connected reports will use an account preference.</p>
              </div>
              <SelectField
                label="Time zone"
                value={zone}
                onChange={(v) => pref("zone", v, setZone)}
                options={[
                  ["device", "Device time zone"],
                  ["UTC", "UTC"],
                  ["Asia/Kolkata", "Asia/Kolkata"],
                  ["Asia/Tokyo", "Asia/Tokyo"],
                ]}
              />
            </div>
            <div className="settings-row">
              <div>
                <h3>Title language</h3>
                <p>Future catalogue display preference.</p>
              </div>
              <SelectField
                label="Title language"
                value={language}
                onChange={(v) => pref("language", v, setLanguage)}
                options={[
                  ["default", "Source default"],
                  ["english", "English"],
                  ["japanese", "Japanese"],
                ]}
              />
            </div>
            <div className="settings-row">
              <div>
                <h3>Spoiler preference</h3>
                <p>Future connected spoiler filtering.</p>
              </div>
              <SelectField
                label="Spoiler preference"
                value={spoiler}
                onChange={(v) => pref("spoiler", v, setSpoiler)}
                options={[
                  ["system", "Default"],
                  ["hide", "Hide spoilers"],
                  ["show", "Show all"],
                ]}
              />
            </div>
          </>
        ) : section === "privacy" ? (
          <>
            <h2>Privacy</h2>
            <p>
              Your private profile uses verified authentication. Public profiles
              and sharing are unavailable. Account deletion and AI consent
              require future backend services.
            </p>
          </>
        ) : section === "sync" ? (
          <>
            <h2>Synchronization</h2>
            <p>
              Cloud synchronization is not enabled. Fixture edits only live in
              this development session; no queued or synced changes are
              presented.
            </p>
          </>
        ) : (
          <>
            <h2>Data management</h2>
            <p>
              Import, export and deletion require authenticated backend services
              in later phases.
            </p>
          </>
        )}
      </section>
    </>
  );
}
