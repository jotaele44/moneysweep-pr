import React, { useEffect, useId, useRef, useState } from "react";
import {
  Activity, FileText, Trophy, Users, Landmark, Share2, MapPin, Vote, Database, KeyRound, Building2, Settings, X,
} from "lucide-react";
import { SIDEBAR_OPACITY } from "@/lib/useGlassSidebar";
import brandMark from "@/assets/icon-64.png?inline";

// Every destination is a Dashboard tab, reached through ?tab=. The Radix tabs stay
// the source of truth; this panel only drives the same query parameter.
const OFFLINE = import.meta.env.VITE_OFFLINE === "1";
export const NAV_GROUPS = [
  {
    id: "money",
    label: "Public money",
    items: [
      { tab: "contracts", label: "Contracts", icon: FileText },
      { tab: "leaderboards", label: "Top Entities", icon: Trophy },
      { tab: "entities", label: "Entities", icon: Users },
      { tab: "activity", label: "Activity", icon: Activity },
    ],
  },
  {
    id: "analysis",
    label: "Analysis",
    items: [
      { tab: "government-changes", label: "Gov Changes", icon: Landmark },
      { tab: "graph", label: "Relationships", icon: Share2 },
      { tab: "municipios", label: "Municipios", icon: MapPin },
      { tab: "campaign-finance", label: "Campaign Finance", icon: Vote },
      { tab: "ownership", label: "Ownership", icon: Building2 },
    ],
  },
  ...(OFFLINE ? [] : [{
    id: "setup",
    label: "Data & access",
    items: [
      { tab: "data-sources", label: "Data Sources", icon: Database },
      { tab: "api-keys", label: "API Keys", icon: KeyRound },
    ],
  }]),
];
// The first three entries are drawn large, like the reference sidebar.
const PRIMARY_COUNT = 3;

// The settings pill: a small popover with the sidebar opacity slider.
function SettingsPill({ sidebar }) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const rootRef = useRef(null);
  const buttonRef = useRef(null);
  const percent = Math.round(sidebar.opacity * 100);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (event) => {
      if (event.key !== "Escape") return;
      event.stopPropagation();
      setOpen(false);
      buttonRef.current?.focus();
    };
    const onPointer = (event) => { if (!rootRef.current?.contains(event.target)) setOpen(false); };
    document.addEventListener("keydown", onKey, true);
    document.addEventListener("pointerdown", onPointer);
    return () => {
      document.removeEventListener("keydown", onKey, true);
      document.removeEventListener("pointerdown", onPointer);
    };
  }, [open]);

  return (
    <div className="relative" ref={rootRef}>
      {open && (
        <div
          id={panelId}
          role="group"
          aria-label="Sidebar settings"
          className="absolute bottom-[calc(100%+0.6rem)] right-0 grid w-64 gap-2 rounded-2xl border border-border bg-popover/95 p-4 text-sm text-foreground shadow-2xl backdrop-blur-xl"
        >
          <div className="flex items-baseline justify-between">
            <label htmlFor={`${panelId}-opacity`} className="font-semibold">Sidebar opacity</label>
            <output htmlFor={`${panelId}-opacity`} className="tabular-nums text-muted-foreground">{percent}%</output>
          </div>
          <input
            id={`${panelId}-opacity`}
            type="range"
            min={SIDEBAR_OPACITY.min * 100}
            max={SIDEBAR_OPACITY.max * 100}
            step={1}
            value={percent}
            aria-valuetext={`${percent}%`}
            onChange={(event) => sidebar.setOpacity(Number(event.target.value) / 100)}
            className="h-11 w-full accent-primary"
          />
          <button
            type="button"
            onClick={sidebar.resetOpacity}
            className="min-h-11 justify-self-start rounded-full border border-border px-4 hover:bg-secondary"
          >
            Reset
          </button>
        </div>
      )}
      <div className="glass-pill">
        <button
          type="button"
          ref={buttonRef}
          aria-label="Sidebar settings"
          aria-expanded={open}
          aria-controls={open ? panelId : undefined}
          onClick={() => setOpen((value) => !value)}
        >
          <Settings className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}

export default function GlassSidebar({ sidebar, id, tab, onSelect }) {
  let index = 0;
  return (
    <aside
      id={id}
      className="glass-sidebar"
      aria-label="Navigation"
      aria-hidden={sidebar.open ? undefined : true}
      inert={!sidebar.open}
      data-open={sidebar.open ? "true" : "false"}
      data-instant={sidebar.instant ? "true" : undefined}
      style={{ "--fd-sidebar-opacity": sidebar.opacity }}
      {...sidebar.swipe}
    >
      <div className="flex shrink-0 items-center gap-2.5 px-4 py-4">
        <img src={brandMark} alt="" aria-hidden="true" className="h-9 w-9 rounded-lg" />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-bold tracking-tight text-foreground">MoneySweep PR</p>
          <p className="truncate font-mono text-[10px] text-muted-foreground">public-money console</p>
        </div>
        {sidebar.mobile && (
          <button
            type="button"
            ref={sidebar.closeRef}
            onClick={() => sidebar.setOpen(false)}
            aria-label="Close navigation"
            aria-controls={id}
            className="flex h-11 w-11 items-center justify-center rounded-full hover:bg-secondary"
          >
            <X className="h-6 w-6" aria-hidden="true" />
          </button>
        )}
      </div>

      <div className="glass-sidebar__scroll">
        <nav aria-label="Dashboard sections" className="space-y-3 px-2 py-1">
          {NAV_GROUPS.map((group) => (
            <section key={group.id}>
              <h2 className="px-3 pb-1 pt-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">{group.label}</h2>
              <ul>
                {group.items.map((item) => {
                  const active = item.tab === tab;
                  const Icon = item.icon;
                  const position = index++;
                  const primary = position < PRIMARY_COUNT;
                  return (
                    <li key={item.tab} className="glass-row py-0.5" style={{ "--row-index": position }}>
                      <button
                        type="button"
                        onClick={() => { onSelect(item.tab); sidebar.closeOnMobile(); }}
                        aria-current={active ? "page" : undefined}
                        className={`flex min-h-11 w-full items-center gap-3 rounded-xl px-3 py-2 text-left font-semibold transition ${primary ? "text-xl" : "text-sm"} ${
                          active
                            ? "bg-primary/15 text-primary ring-1 ring-primary/25"
                            : "text-foreground/85 hover:bg-secondary hover:text-foreground"
                        }`}
                      >
                        <Icon className={`shrink-0 ${primary ? "h-6 w-6" : "h-4 w-4"}`} aria-hidden="true" />
                        <span className="truncate">{item.label}</span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))}
        </nav>
      </div>

      <div className="glass-sidebar__dock">
        <SettingsPill sidebar={sidebar} />
      </div>
    </aside>
  );
}
