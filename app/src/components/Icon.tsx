/** One small authored icon set: 24 px grid, 2 px round strokes. */
export const PATHS: Record<string, string> = {
  search: "M11 4a7 7 0 1 1 0 14a7 7 0 0 1 0-14zM20 20l-4-4",
  areas: "M12 21s-6.5-5.6-6.5-10.5a6.5 6.5 0 0 1 13 0C18.500 15.400 12 21 12 21zM12 8.200a2.300 2.300 0 1 0 0 4.600a2.300 2.300 0 0 0 0-4.600z",
  saved: "M6.500 4h11v16.500l-5.500-4l-5.500 4z",
  info: "M12 3a9 9 0 1 1 0 18a9 9 0 0 1 0-18zM12 11v6M12 7.500v.010",
  close: "M6 6l12 12M18 6L6 18",
  check: "M5 12.500l4.500 4.500L19 7.500",
  next: "M9 5l7 7l-7 7",
  back: "M15 5l-7 7l7 7",
  down: "M6 9l6 6l6-6",
  plus: "M12 5v14M5 12h14",
  minus: "M5 12h14",
  layers: "M12 4l9 5l-9 5l-9-5zM4 14l8 4.500l8-4.500",
  edit: "M4 20h4L19 9l-4-4L4 16zM13.500 6.500l4 4",
  bin: "M5 7h14M10 7V4.500h4V7M7 7l1 13h8l1-13",
  out: "M14 5h5v5M19 5l-8 8M11 6H6v12h12v-5",
  walk: "M13 5.500a1.500 1.500 0 1 0 0-3a1.500 1.500 0 0 0 0 3zM9 21l2.500-6l-2-2.500l1-5l4 1l2 3.500h2.500M7 12l1.500-4.500l2-.500M12.500 15l2.500 2.500V21",
  cycle: "M6 20a3.500 3.500 0 1 0 0-7a3.500 3.500 0 0 0 0 7zM18 20a3.500 3.500 0 1 0 0-7a3.500 3.500 0 0 0 0 7zM6 16.500l4-7h5l3 7M10 9.500l2.500 7M13.500 6h2.500l.800 3.500",
  drive: "M4 16v-3.500l2-5h12l2 5V16M4 16h16M4 16v2.500M20 16v2.500M7 13.500h.010M17 13.500h.010M6 12.500h12",
  bus: "M6.500 3.500h11a2 2 0 0 1 2 2V17h-15V5.500a2 2 0 0 1 2-2zM4.500 11h15M7.500 17v2.500M16.500 17v2.500M8 14h.010M16 14h.010M9 6.500h6",
  coach: "M3 7h14.500l3.500 4.500V17H3zM3 12h18M7 17v2M17 17v2M8 7v5M13 7v5",
  train: "M7.500 3.500h9a2.500 2.500 0 0 1 2.500 2.500v8.500a2.500 2.500 0 0 1-2.500 2.500h-9A2.500 2.500 0 0 1 5 14.500V6a2.500 2.500 0 0 1 2.500-2.500zM5 10.500h14M8.500 14h.010M15.500 14h.010M8 17l-2.500 3.500M16 17l2.500 3.500",
  transit: "M6 20.500a2 2 0 1 0 0-4a2 2 0 0 0 0 4zM18 7.500a2 2 0 1 0 0-4a2 2 0 0 0 0 4zM8 18.500h7.500a3.500 3.500 0 0 0 0-7h-7a3.500 3.500 0 0 1 0-7H16",
  list: "M9 6.500h11M9 12h11M9 17.500h11M4.500 6.500v.010M4.500 12v.010M4.500 17.500v.010",
  sliders: "M4 7h9M17 7h3M4 17h3M11 17h9M15 4.500v5M9 14.500v5",
  restart: "M4.500 12a7.500 7.500 0 1 0 2.200-5.300L4.500 9M4.500 4.500V9H9",
  link: "M10 14a4 4 0 0 0 5.700 0l3-3a4 4 0 0 0-5.700-5.700l-1 1M14 10a4 4 0 0 0-5.700 0l-3 3a4 4 0 0 0 5.700 5.700l1-1",
};

export function Icon({ name, size = 22 }: { name: keyof typeof PATHS | string; size?: number }) {
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d={PATHS[name]} />
    </svg>
  );
}
