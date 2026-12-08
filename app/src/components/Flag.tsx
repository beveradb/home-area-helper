import { type ReactNode, useId } from "react";
import { COUNTRY_FLAGS } from "./flags/countries";
import { US_STATE_FLAGS } from "./flags/usStates";

/**
 * A region's flag, drawn here (no flag CDN: nothing loads from a third party). Always 3:2,
 * always beside the region's name, so it helps the eye find the region without being the only
 * thing that says which one it is: hidden from assistive technology.
 */
export function Flag({ region, width = 24 }: { region: string; width?: number }) {
  const id = useId().replace(/:/g, "");
  const draw = FLAGS[region];
  if (!draw) return null;
  return (
    <svg className="flag" width={width} height={Math.round((width * 2) / 3)} viewBox="0 0 300 200" aria-hidden="true" focusable="false" preserveAspectRatio="xMidYMid slice">
      {draw(id)}
    </svg>
  );
}

/** Union Flag (Great Britain): the 1:2 flag centred in a 3:2 frame, as flag sets usually crop it. */
function unionFlag(id: string) {
  return (
    <g transform="translate(-50 0) scale(6.6667)">
      <clipPath id={`${id}s`}>
        <path d="M0,0 v30 h60 v-30 z" />
      </clipPath>
      <clipPath id={`${id}t`}>
        <path d="M30,15 h30 v15 z v15 h-30 z h-30 v-15 z v-15 h30 z" />
      </clipPath>
      <g clipPath={`url(#${id}s)`}>
        <path d="M0,0 v30 h60 v-30 z" fill="#012169" />
        <path d="M0,0 L60,30 M60,0 L0,30" stroke="#fff" strokeWidth="6" />
        <path d="M0,0 L60,30 M60,0 L0,30" clipPath={`url(#${id}t)`} stroke="#C8102E" strokeWidth="4" />
        <path d="M30,0 v30 M0,15 h60" stroke="#fff" strokeWidth="10" />
        <path d="M30,0 v30 M0,15 h60" stroke="#C8102E" strokeWidth="6" />
      </g>
    </g>
  );
}

/**
 * The United States: thirteen stripes and a blue canton. At the size a flag is shown (36 px) the
 * fifty stars are a field of dots: nine rows, alternately six and five.
 */
function unitedStates() {
  const h = 200 / 13;
  const stars: [number, number][] = [];
  for (let r = 0; r < 9; r++) for (let c = 0; c < (r % 2 ? 5 : 6); c++) stars.push([10 + (r % 2 ? 10 : 0) + c * 20, 7.5 + r * 10.8]);
  return (
    <>
      <rect width="300" height="200" fill="#fff" />
      {Array.from({ length: 7 }, (_, i) => (
        <rect key={i} y={i * 2 * h} width="300" height={h} fill="#B31942" />
      ))}
      <rect width="120" height={h * 7} fill="#0A3161" />
      {stars.map(([x, y]) => (
        <circle key={`${x},${y}`} cx={x} cy={y} r="3.4" fill="#fff" />
      ))}
    </>
  );
}

/**
 * New York: the state's arms on dark blue, as far as 36 px can carry them: a shield of sky, a gold
 * sun and green hills over the river, Liberty and Justice standing either side in buff, and the
 * eagle on its globe above.
 */
function newYork(id: string) {
  return (
    <>
      <rect width="300" height="200" fill="#002D72" />
      <clipPath id={`${id}sh`}>
        <path d="M118 62 h64 v52 q0 28 -32 40 q-32 -12 -32 -40 z" />
      </clipPath>
      <g clipPath={`url(#${id}sh)`}>
        <rect x="110" y="55" width="80" height="110" fill="#7FB2E5" />
        <circle cx="150" cy="104" r="16" fill="#F2C230" />
        <path d="M110 116 q20 -18 40 -6 q20 -14 40 4 v51 h-80 z" fill="#3C7A3A" />
        <path d="M110 134 h80 v31 h-80 z" fill="#2E6FB5" />
      </g>
      <path d="M118 62 h64 v52 q0 28 -32 40 q-32 -12 -32 -40 z" fill="none" stroke="#F2C230" strokeWidth="4" />
      {/* Liberty and Justice */}
      <path d="M92 72 q8 -10 16 0 l4 88 h-24 z" fill="#E8C9A0" />
      <path d="M192 72 q8 -10 16 0 l4 88 h-24 z" fill="#E8C9A0" />
      {/* the eagle on its globe */}
      <circle cx="150" cy="52" r="9" fill="#7FB2E5" />
      <path d="M120 38 q30 -22 60 0 q-15 -4 -30 6 q-15 -10 -30 -6 z" fill="#5A3A1E" />
    </>
  );
}

/**
 * California: the bear flag, as far as 36 px can carry it: a white field with a red star at the
 * hoist, a brown grizzly walking on a patch of green, and a red band along the foot.
 */
function california() {
  const star = Array.from({ length: 10 }, (_, i) => {
    const r = i % 2 ? 7.6 : 19;
    const a = (-90 + i * 36) * (Math.PI / 180);
    return `${(40 + Math.cos(a) * r).toFixed(1)},${(40 + Math.sin(a) * r).toFixed(1)}`;
  }).join(" ");
  return (
    <>
      <rect width="300" height="200" fill="#fff" />
      <rect y="166" width="300" height="34" fill="#B22234" />
      <polygon points={star} fill="#B22234" />
      <path d="M92 142 q58 -10 116 0 v6 h-116 z" fill="#5A8A3A" />
      {/* the bear: body, head to the left, legs */}
      <ellipse cx="156" cy="112" rx="48" ry="24" fill="#6B4226" />
      <ellipse cx="104" cy="104" rx="18" ry="14" fill="#6B4226" />
      <path d="M90 104 l-8 5 l10 2 z" fill="#6B4226" />
      <path d="M118 126 h11 v18 h-11 z M140 128 h10 v16 h-10 z M170 128 h10 v16 h-10 z M190 124 h11 v20 h-11 z" fill="#6B4226" />
    </>
  );
}

/** South Carolina: a white crescent and palmetto on indigo blue. */
function southCarolina() {
  const blue = "#0B2C5F";
  // the palmetto's fronds: out from the top of the trunk, the outer ones drooping
  const fronds = [-150, -122, -100, -80, -58, -30, 180, 0, 148, 32];
  return (
    <>
      <rect width="300" height="200" fill={blue} />
      <circle cx="62" cy="50" r="24" fill="#fff" />
      <circle cx="70" cy="42" r="21" fill={blue} />
      <path d="M142 182 Q146 140 147 96 L153 96 Q154 140 158 182 Z" fill="#fff" />
      {fronds.map((a) => {
        const r = (a * Math.PI) / 180;
        const cx = 150 + Math.cos(r) * 30;
        const cy = 92 + Math.sin(r) * 22;
        return <ellipse key={a} cx={cx} cy={cy} rx="32" ry="7" fill="#fff" transform={`rotate(${a} ${cx} ${cy})`} />;
      })}
    </>
  );
}

/**
 * North Carolina: a blue bar at the hoist with a white star between a gold N and C and a gold
 * scroll above and below; the fly red over white.
 */
function northCarolina() {
  const gold = "#F2C230";
  // a five-pointed star: outer radius 21, centred in the bar
  const star = Array.from({ length: 10 }, (_, i) => {
    const r = i % 2 ? 8.4 : 21;
    const a = (-90 + i * 36) * (Math.PI / 180);
    return `${(50 + Math.cos(a) * r).toFixed(1)},${(101 + Math.sin(a) * r).toFixed(1)}`;
  }).join(" ");
  return (
    <>
      <rect width="300" height="100" fill="#BB133E" />
      <rect y="100" width="300" height="100" fill="#fff" />
      <rect width="100" height="200" fill="#0A2A66" />
      <polygon points={star} fill="#fff" />
      <g fill="none" stroke={gold} strokeWidth="6" strokeLinecap="round" strokeLinejoin="round">
        <path d="M10 112 V90 L24 112 V90" />
        <path d="M90 94 A11 11 0 1 0 90 108" />
        <path d="M20 60 Q50 38 80 60" strokeWidth="8" />
        <path d="M20 142 Q50 164 80 142" strokeWidth="8" />
      </g>
    </>
  );
}

/** Texas: a blue bar at the hoist with a white star; the fly white over red. Already 2:3. */
function texas() {
  // a five-pointed star, outer radius 37, centred in the bar (its points touch a circle a third of the bar's height)
  const star = Array.from({ length: 10 }, (_, i) => {
    const r = i % 2 ? 14.1 : 37;
    const a = (-90 + i * 36) * (Math.PI / 180);
    return `${(50 + Math.cos(a) * r).toFixed(1)},${(103 + Math.sin(a) * r).toFixed(1)}`;
  }).join(" ");
  return (
    <>
      <rect width="300" height="100" fill="#fff" />
      <rect y="100" width="300" height="100" fill="#BF0A30" />
      <rect width="100" height="200" fill="#002868" />
      <polygon points={star} fill="#fff" />
    </>
  );
}

/** The Netherlands: red, white and blue, in three equal bands. */
function netherlands() {
  return (
    <g>
      <rect width="300" height="200" fill="#21468B" />
      <rect width="300" height="133.33" fill="#fff" />
      <rect width="300" height="66.67" fill="#AE1C28" />
    </g>
  );
}

const FLAGS: Record<string, (id: string) => ReactNode> = {
  // countries that are one region: ./flags/countries.tsx
  ...COUNTRY_FLAGS,
  gb: unionFlag,
  // Northern Ireland has no flag of its own in official use: the Union Flag, as on its public buildings
  nir: unionFlag,
  // a Canadian province's row carries the country's flag until its own is drawn
  "ca-on": COUNTRY_FLAGS.ca,
  nl: netherlands,
  us: unitedStates,
  "us-sc": southCarolina,
  "us-nc": northCarolina,
  "us-tx": texas,
  "us-ny": newYork,
  "us-ca": california,
  ...US_STATE_FLAGS,
};
