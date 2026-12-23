"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Search, Menu, MoreHorizontal, UserRound, X } from "lucide-react";
import { Brand } from "./ui";
import { ThemeSwitcher } from "./theme";
import WorkspaceState, { PreviewBanner, useWorkspace } from "./workspace-state";
import type { CatalogueCapabilities } from "../lib/status";

const primary = [
  ["/dashboard", "Dashboard"],
  ["/discover", "Discover"],
  ["/library/anime", "My Anime"],
  ["/library/reading", "My Manga"],
  ["/calendar", "Calendar"],
  ["/collections", "Collections"],
] as const;
const more = [
  ["/activity", "Activity"],
  ["/statistics", "Statistics"],
  ["/recommendations", "Recommendations"],
  ["/settings", "Settings"],
] as const;
const active = (path: string, href: string) =>
  path === href || path.startsWith(href + "/");
function AccountThemeSwitcher({compact=false}:{compact?:boolean}) {
  const {saveProfile,pending,profile}=useWorkspace();
  return <ThemeSwitcher compact={compact} disabled={pending||!profile} onChange={theme=>{void saveProfile({theme});}}/>;
}
export function Shell({
  children,
  catalogueCapabilities,
}: {
  children: ReactNode;
  catalogueCapabilities: CatalogueCapabilities;
}) {
  const path = usePathname();
  const [mobile, setMobile] = useState(false);
  const mobileButton = useRef<HTMLButtonElement>(null);
  const moreMenu = useRef<HTMLDetailsElement>(null);
  const accountMenu = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    const close = () => {
      moreMenu.current?.removeAttribute("open");
      accountMenu.current?.removeAttribute("open");
    };
    close();
  }, [path]);
  function closeMobile() {
    setMobile(false);
    mobileButton.current?.focus();
  }
  return (
    <WorkspaceState catalogueCapabilities={catalogueCapabilities}>
      <div className="viewport">
        <a href="#main-content" className="skip">
          Skip to content
        </a>
        <header className="app-header">
          <div className="nav-inner">
            <Brand />
            <nav aria-label="Primary navigation" className="nav-links">
              {primary.map(([href, label], index) => (
                <Link
                  key={href}
                  href={href}
                  prefetch={false}
                  aria-current={active(path, href) ? "page" : undefined}
                  className={`nav-link ${index > 3 ? "secondary" : ""} ${active(path, href) ? "active" : ""}`}
                >
                  {label}
                </Link>
              ))}
            </nav>
            <div className="nav-tools">
              <Link
                className="icon-btn"
                href="/discover"
                aria-label="Search"
                title="Search"
                prefetch={false}
              >
                <Search size={21} />
              </Link>
              <div className="desktop-only">
                <AccountThemeSwitcher compact />
              </div>
              <details className="menu desktop-only" ref={moreMenu}>
                <summary
                  className="icon-btn"
                  aria-label="More destinations"
                  title="More"
                >
                  <MoreHorizontal size={23} />
                </summary>
                <div className="menu-panel">
                  {[...primary.slice(4), ...more].map(([href, label]) => (
                    <Link
                      className="menu-option"
                      aria-current={active(path, href) ? "page" : undefined}
                      href={href}
                      key={href}
                      prefetch={false}
                    >
                      {label}
                    </Link>
                  ))}
                </div>
              </details>
              <details className="menu desktop-only" ref={accountMenu}>
                <summary
                  className="icon-btn account"
                  aria-label="Private account menu"
                  title="Account"
                >
                  <UserRound size={20} />
                </summary>
                <div className="menu-panel">
                  <Link
                    className="menu-option"
                    href="/account"
                    prefetch={false}
                  >
                    Your account
                  </Link>
                  <Link
                    className="menu-option"
                    href="/settings"
                    prefetch={false}
                  >
                    Settings
                  </Link>
                  <form action="/auth/logout" method="post">
                    <button type="submit" className="menu-option">
                      Sign out
                    </button>
                  </form>
                </div>
              </details>
              <button
                className="icon-btn menu-control"
                type="button"
                ref={mobileButton}
                aria-expanded={mobile}
                aria-controls="mobile-nav"
                aria-label={mobile ? "Close menu" : "Open menu"}
                onClick={() => setMobile((value) => !value)}
              >
                {mobile ? <X size={22} /> : <Menu size={22} />}
              </button>
            </div>
          </div>
          {mobile && (
            <nav
              id="mobile-nav"
              className="mobile-panel"
              aria-label="Mobile navigation"
              onKeyDown={(event) => {
                if (event.key === "Escape") closeMobile();
              }}
            >
              {[...primary, ...more, ["/account", "Your account"]].map(
                ([href, label]) => (
                  <Link
                    key={href}
                    href={href}
                    prefetch={false}
                    aria-current={active(path, href) ? "page" : undefined}
                    onClick={closeMobile}
                  >
                    {label}
                  </Link>
                ),
              )}
              <AccountThemeSwitcher />
              <form method="post" action="/auth/logout">
                <button className="btn" type="submit">
                  Sign out
                </button>
              </form>
            </nav>
          )}
        </header>
        <PreviewBanner />
        <main id="main-content" className="page" tabIndex={-1}>
          {children}
        </main>
      </div>
    </WorkspaceState>
  );
}
