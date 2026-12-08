import type { ReactNode } from "react";

const star = (cx: number, cy: number, r: number) =>
  Array.from({ length: 10 }, (_, i) => {
    const d = i % 2 ? r * 0.4 : r;
    const a = (-90 + i * 36) * (Math.PI / 180);
    return `${(cx + Math.cos(a) * d).toFixed(1)},${(cy + Math.sin(a) * d).toFixed(1)}`;
  }).join(" ");

/** Alaska: the Big Dipper and the North Star, gold on dark blue. */
function alaska() {
  const dipper: [number, number][] = [[52, 62], [86, 88], [112, 114], [136, 146], [128, 178], [176, 184], [190, 150]];
  return (
    <>
      <rect width="300" height="200" fill="#0F204B" />
      {dipper.map(([x, y]) => (
        <polygon key={`${x},${y}`} points={star(x, y, 11)} fill="#FFB612" />
      ))}
      <polygon points={star(252, 36, 17)} fill="#FFB612" />
    </>
  );
}

/**
 * Hawaii: eight stripes, white, red and blue from the top, with the Union Flag in the canton (its
 * crosses as far as 36 px can carry them).
 */
function hawaii(id: string) {
  const colours = ["#fff", "#C8102E", "#012169", "#fff", "#C8102E", "#012169", "#fff", "#C8102E"];
  return (
    <>
      {colours.map((c, i) => (
        <rect key={i} y={i * 25} width="300" height="25" fill={c} />
      ))}
      <clipPath id={`${id}hi`}>
        <rect width="150" height="100" />
      </clipPath>
      <g clipPath={`url(#${id}hi)`}>
        <rect width="150" height="100" fill="#012169" />
        <path d="M0,0 L150,100 M150,0 L0,100" stroke="#fff" strokeWidth="20" />
        <path d="M0,0 L150,100 M150,0 L0,100" stroke="#C8102E" strokeWidth="8" />
        <path d="M75,0 V100 M0,50 H150" stroke="#fff" strokeWidth="32" />
        <path d="M75,0 V100 M0,50 H150" stroke="#C8102E" strokeWidth="18" />
      </g>
    </>
  );
}

export const US_FLAGS_5: Record<string, (id: string) => ReactNode> = { "us-ak": alaska, "us-hi": hawaii };
