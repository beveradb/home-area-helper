import type { ReactNode } from "react";

/**
 * National flags for countries that are one region, drawn in the 300 x 200 frame `Flag.tsx` gives
 * (3:2; a flag of another shape is cropped or centred as flag sets usually do). At the 21 to 36 px
 * a flag is shown, a coat of arms is a blur: Spain's is left as a small gold block where it sits.
 */

const bands = (colours: string[], vertical: boolean) => (
  <>
    {colours.map((c, i) =>
      vertical ? (
        <rect key={i} x={(300 / colours.length) * i} width={300 / colours.length + 0.5} height="200" fill={c} />
      ) : (
        <rect key={i} y={(200 / colours.length) * i} width="300" height={200 / colours.length + 0.5} fill={c} />
      ),
    )}
  </>
);

/** A Nordic cross: the field, the cross, and (Norway) a second cross inside it. */
const cross = (field: string, outer: string, inner?: string) => (
  <>
    <rect width="300" height="200" fill={field} />
    <rect x="82" width="50" height="200" fill={outer} />
    <rect y="75" width="300" height="50" fill={outer} />
    {inner && (
      <>
        <rect x="94.5" width="25" height="200" fill={inner} />
        <rect y="87.5" width="300" height="25" fill={inner} />
      </>
    )}
  </>
);

const star = (cx: number, cy: number, r: number, points: number, fill: string, key?: string) => {
  const pts = Array.from({ length: points * 2 }, (_, i) => {
    const rad = i % 2 ? r * (points === 5 ? 0.4 : 0.48) : r;
    const a = (-90 + (i * 180) / points) * (Math.PI / 180);
    return `${(cx + Math.cos(a) * rad).toFixed(1)},${(cy + Math.sin(a) * rad).toFixed(1)}`;
  }).join(" ");
  return <polygon key={key} points={pts} fill={fill} />;
};

/** The Union Flag in the canton (the top hoist quarter), for Australia and New Zealand. */
function canton(id: string) {
  return (
    <g>
      <clipPath id={`${id}c`}>
        <rect width="150" height="100" />
      </clipPath>
      <g clipPath={`url(#${id}c)`}>
        <rect width="150" height="100" fill="#012169" />
        <path d="M0,0 L150,100 M150,0 L0,100" stroke="#fff" strokeWidth="20" />
        <path d="M0,0 L150,100 M150,0 L0,100" stroke="#C8102E" strokeWidth="8" />
        <path d="M75,0 v100 M0,50 h150" stroke="#fff" strokeWidth="32" />
        <path d="M75,0 v100 M0,50 h150" stroke="#C8102E" strokeWidth="18" />
      </g>
    </g>
  );
}

/** Australia: the Union Flag, the seven-pointed Commonwealth Star under it, the Southern Cross in the fly. */
function australia(id: string) {
  return (
    <>
      <rect width="300" height="200" fill="#012169" />
      {canton(id)}
      {star(75, 150, 30, 7, "#fff")}
      {star(225, 168, 14, 7, "#fff")}
      {star(188, 92, 14, 7, "#fff")}
      {star(225, 36, 14, 7, "#fff")}
      {star(258, 76, 14, 7, "#fff")}
      {star(240, 110, 8, 5, "#fff")}
    </>
  );
}

/** New Zealand: the Union Flag and four red stars edged white. */
function newZealand(id: string) {
  const at: [number, number, number][] = [[225, 34, 14], [196, 86, 14], [252, 76, 12], [225, 158, 16]];
  return (
    <>
      <rect width="300" height="200" fill="#012169" />
      {canton(id)}
      {at.map(([x, y, r]) => star(x, y, r + 5, 5, "#fff", `w${x}`))}
      {at.map(([x, y, r]) => star(x, y, r, 5, "#C8102E", `r${x}`))}
    </>
  );
}

/** Canada: red, white, red (1:2:1 on the real 1:2 flag, here cropped to 3:2), with the maple leaf. */
function canada() {
  return (
    <>
      <rect width="300" height="200" fill="#fff" />
      <rect width="62" height="200" fill="#D80621" />
      <rect x="238" width="62" height="200" fill="#D80621" />
      <path
        fill="#D80621"
        d="M150 28 l-13 25 q-3 4 -8 2 l-13 -7 l8 42 q1 8 -6 3 l-19 -21 l-4 11 q-1 3 -5 2 l-21 -4 l7 24 q1 5 -3 7 l-6 3 l37 30 q4 4 2 8 l-4 11 l37 -5 q4 0 4 4 l-2 35 h8 l-2 -35 q0 -4 4 -4 l37 5 l-4 -11 q-2 -4 2 -8 l37 -30 l-6 -3 q-4 -2 -3 -7 l7 -24 l-21 4 q-4 1 -5 -2 l-4 -11 l-19 21 q-7 5 -6 -3 l8 -42 l-13 7 q-5 2 -8 -2 z"
      />
    </>
  );
}

/** Switzerland: a white cross on red (the square flag centred in the frame). */
const switzerland = () => (
  <>
    <rect width="300" height="200" fill="#DA291C" />
    <rect x="131" y="45" width="38" height="110" fill="#fff" />
    <rect x="95" y="81" width="110" height="38" fill="#fff" />
  </>
);

/** Spain: red, gold (twice as deep), red; the arms as a small block toward the hoist. */
const spain = () => (
  <>
    <rect width="300" height="200" fill="#AA151B" />
    <rect y="50" width="300" height="100" fill="#F1BF00" />
    <rect x="78" y="78" width="30" height="44" rx="6" fill="#AA151B" />
  </>
);

/** Portugal: green at the hoist (two fifths), red, and the gold sphere on the line between them. */
const portugal = () => (
  <>
    <rect width="300" height="200" fill="#DA291C" />
    <rect width="120" height="200" fill="#046A38" />
    <circle cx="120" cy="100" r="30" fill="#FFE900" />
    <circle cx="120" cy="100" r="17" fill="#DA291C" />
    <circle cx="120" cy="100" r="9" fill="#fff" />
  </>
);

/** Czechia: white over red, with a blue triangle at the hoist reaching the middle. */
const czechia = () => (
  <>
    <rect width="300" height="100" fill="#fff" />
    <rect y="100" width="300" height="100" fill="#D7141A" />
    <polygon points="0,0 150,100 0,200" fill="#11457E" />
  </>
);

/** Hong Kong: a white five-petalled bauhinia on red, each petal curled the same way, with a red star in it. */
const hongKong = () => (
  <>
    <rect width="300" height="200" fill="#DE2910" />
    {[0, 72, 144, 216, 288].map((a) => (
      <g key={a} transform={`rotate(${a} 150 100)`}>
        <path d="M150 100 C128 86 126 52 146 34 C160 22 178 30 172 48 C166 64 150 70 150 100 Z" fill="#fff" />
        {star(152, 56, 7, 5, "#DE2910")}
      </g>
    ))}
  </>
);

/** Chile: white over red, a blue square at the hoist with a white star. */
const chile = () => (
  <>
    {bands(["#fff", "#D52B1E"], false)}
    <rect width="100" height="100" fill="#0039A6" />
    {star(50, 50, 30, 5, "#fff")}
  </>
);

/** Singapore: red over white, with a white crescent moon and five white stars in a ring in the red half's hoist. */
const singapore = () => (
  <>
    <rect width="300" height="100" fill="#EF3340" />
    <rect y="100" width="300" height="100" fill="#fff" />
    <circle cx="70" cy="50" r="36" fill="#fff" />
    <circle cx="84" cy="50" r="34" fill="#EF3340" />
    {[0, 72, 144, 216, 288].map((a) => {
      const r = (a - 90) * (Math.PI / 180);
      return star(98 + Math.cos(r) * 17, 52 + Math.sin(r) * 17, 7.5, 5, "#fff", String(a));
    })}
  </>
);

/**
 * Mexico: green, white and red, with the arms in the middle: at a flag's size the eagle on its cactus
 * is a brown shape over a green wreath (without it, the flag is Italy's).
 */
const mexico = () => (
  <>
    {bands(["#006847", "#fff", "#CE1126"], true)}
    <path d="M128 118 Q150 138 172 118" fill="none" stroke="#2E7D32" strokeWidth="6" strokeLinecap="round" />
    <ellipse cx="150" cy="98" rx="16" ry="20" fill="#8C5A2B" />
    <ellipse cx="143" cy="80" rx="7" ry="6" fill="#8C5A2B" />
  </>
);

/** Green, a yellow rhombus, a blue globe crossed by a white band (its stars and motto are too small to show). */
const brazil = () => (
  <>
    <rect width="300" height="200" fill="#009C3B" />
    <polygon points="150,17 283,100 150,183 17,100" fill="#FFDF00" />
    <circle cx="150" cy="100" r="52" fill="#002776" />
    <path d="M99 92 Q150 78 200 112 L198 122 Q150 90 101 104 Z" fill="#fff" />
  </>
);

export const COUNTRY_FLAGS: Record<string, (id: string) => ReactNode> = {
  ie: () => bands(["#169B62", "#fff", "#FF883E"], true),
  fr: () => bands(["#0055A4", "#fff", "#EF4135"], true),
  be: () => bands(["#000", "#FDDA24", "#EF3340"], true),
  it: () => bands(["#009246", "#fff", "#CE2B37"], true),
  de: () => bands(["#000", "#DD0000", "#FFCE00"], false),
  at: () => bands(["#C8102E", "#fff", "#C8102E"], false),
  es: spain,
  pt: portugal,
  ch: switzerland,
  no: () => cross("#BA0C2F", "#fff", "#00205B"),
  se: () => cross("#006AA7", "#FECC02"),
  dk: () => cross("#C8102E", "#fff"),
  fi: () => cross("#fff", "#002F6C"),
  isl: () => cross("#02529C", "#fff", "#DC1E35"),
  lu: () => bands(["#EA141D", "#fff", "#51ADDA"], false),
  ee: () => bands(["#0072CE", "#000", "#fff"], false),
  pl: () => bands(["#fff", "#DC143C"], false),
  cz: czechia,
  au: australia,
  nz: newZealand,
  ca: canada,
  hk: hongKong,
  mx: mexico,
  br: brazil,
  cl: chile,
  sg: singapore,
};
