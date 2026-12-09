import { useCallback, useEffect, useMemo, useRef, useState } from "react";

// Glass sidebar state (thehub-pr docs/FEDERATION_GUI_STANDARD.md section 4.1).
// Below 768px the panel is a full-screen overlay that always starts closed; from
// 768px it is a floating panel, open by default. The desktop choice and the
// opacity are remembered under fd-sidebar:moneysweep-pr.
export const SIDEBAR_KEY = "fd-sidebar:moneysweep-pr";
export const SIDEBAR_OPACITY = Object.freeze({ min: 0.35, max: 1, initial: 0.72 });
const MOBILE_QUERY = "(max-width: 767.98px)";

export function clampOpacity(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return SIDEBAR_OPACITY.initial;
  return Math.min(SIDEBAR_OPACITY.max, Math.max(SIDEBAR_OPACITY.min, Math.round(number * 100) / 100));
}

function readSaved() {
  try {
    const parsed = JSON.parse(window.localStorage.getItem(SIDEBAR_KEY) || "null");
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

// Without matchMedia (a test DOM) the safe reading is "small screen": closed overlay.
const queryList = () => (typeof window.matchMedia === "function" ? window.matchMedia(MOBILE_QUERY) : null);

function useMobile() {
  const [mobile, setMobile] = useState(() => queryList()?.matches ?? true);
  useEffect(() => {
    const list = queryList();
    if (!list) return undefined;
    const update = () => setMobile(list.matches);
    update();
    list.addEventListener("change", update);
    return () => list.removeEventListener("change", update);
  }, []);
  return mobile;
}

export function useGlassSidebar() {
  const mobile = useMobile();
  const [saved] = useState(readSaved);
  const [desktopOpen, setDesktopOpen] = useState(typeof saved.desktopOpen === "boolean" ? saved.desktopOpen : true);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [opacity, setOpacityState] = useState(() => clampOpacity(saved.opacity ?? SIDEBAR_OPACITY.initial));
  const [lastMobile, setLastMobile] = useState(mobile);
  const [instant, setInstant] = useState(false);
  // Crossing the breakpoint swaps the layout at once; only a person's toggle animates.
  if (lastMobile !== mobile) {
    setLastMobile(mobile);
    setInstant(true);
    setMobileOpen(false);
  }
  useEffect(() => {
    if (!instant) return undefined;
    const timer = setTimeout(() => setInstant(false), 450);
    return () => clearTimeout(timer);
  }, [instant]);
  useEffect(() => {
    try {
      window.localStorage.setItem(SIDEBAR_KEY, JSON.stringify({ desktopOpen, opacity }));
    } catch {
      // Private mode or a full quota: the preference is simply not remembered.
    }
  }, [desktopOpen, opacity]);

  const open = mobile ? mobileOpen : desktopOpen;
  const setOpen = useCallback(
    (next) => (mobile ? setMobileOpen : setDesktopOpen)((value) => (typeof next === "function" ? next(value) : Boolean(next))),
    [mobile],
  );
  const toggle = useCallback(() => setOpen((value) => !value), [setOpen]);
  const closeOnMobile = useCallback(() => { if (mobile) setMobileOpen(false); }, [mobile]);
  const setOpacity = useCallback((value) => setOpacityState(clampOpacity(value)), []);
  const resetOpacity = useCallback(() => setOpacityState(SIDEBAR_OPACITY.initial), []);

  const toggleRef = useRef(null);
  const closeRef = useRef(null);
  const wasOpen = useRef(false);

  // Ctrl/Cmd+Backslash shows and hides the panel; Esc closes the overlay.
  useEffect(() => {
    const onKey = (event) => {
      if (event.key === "\\" && (event.ctrlKey || event.metaKey) && !event.altKey) {
        event.preventDefault();
        toggle();
      } else if (event.key === "Escape" && mobile && open) {
        setMobileOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggle, mobile, open]);

  // Focus moves into the overlay when it opens and back to the toggle when it closes.
  useEffect(() => {
    if (mobile && open) closeRef.current?.focus();
    if (mobile && !open && wasOpen.current) toggleRef.current?.focus();
    wasOpen.current = open;
  }, [open, mobile]);

  const swipeStart = useRef(null);
  const swipe = useMemo(() => ({
    // A drag that starts on the opacity slider (or another field) adjusts it; it never dismisses.
    onTouchStart: (event) => {
      swipeStart.current = event.target.closest?.('input, select, textarea, [role="slider"]') ? null : event.touches[0].clientX;
    },
    onTouchEnd: (event) => {
      if (mobile && swipeStart.current !== null && swipeStart.current - event.changedTouches[0].clientX >= 60) setMobileOpen(false);
      swipeStart.current = null;
    },
  }), [mobile]);

  return { mobile, instant, open, setOpen, toggle, closeOnMobile, swipe, toggleRef, closeRef, opacity, setOpacity, resetOpacity };
}
