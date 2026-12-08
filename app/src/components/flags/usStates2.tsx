import type { ReactNode } from "react";

/** The points of a star: `points` tips of radius `r` about (cx, cy), the first one pointing up, the notches at `inner` × r. */
function star(cx: number, cy: number, r: number, points = 5, inner = 0.4): string {
  return Array.from({ length: points * 2 }, (_, i) => {
    const rad = i % 2 ? r * inner : r;
    const a = (-90 + (i * 180) / points) * (Math.PI / 180);
    return `${(cx + Math.cos(a) * rad).toFixed(1)},${(cy + Math.sin(a) * rad).toFixed(1)}`;
  }).join(" ");
}

/** A point on a circle: `deg` clockwise from three o'clock. */
function onCircle(cx: number, cy: number, r: number, deg: number): [number, number] {
  const a = (deg * Math.PI) / 180;
  return [cx + Math.cos(a) * r, cy + Math.sin(a) * r];
}

/**
 * Indiana: a gold torch on blue inside a ring of thirteen gold stars, five more in a half circle
 * under it and a larger one above the flame, with rays between.
 */
function indiana() {
  const gold = "#E8B321";
  const outer = Array.from({ length: 13 }, (_, i) => onCircle(150, 102, 80, -90 + (i + 0.5) * (360 / 13)));
  const inner = [30, 60, 90, 120, 150].map((a) => onCircle(150, 100, 52, a));
  const rays = [-162, -138, -114, -66, -42, -18];
  return (
    <>
      <rect width="300" height="200" fill="#00296B" />
      <g fill={gold}>
        {outer.map(([x, y]) => (
          <polygon key={`${x.toFixed(0)},${y.toFixed(0)}`} points={star(x, y, 10)} />
        ))}
        {inner.map(([x, y]) => (
          <polygon key={`${x.toFixed(0)},${y.toFixed(0)}`} points={star(x, y, 9)} />
        ))}
        <polygon points={star(150, 48, 13)} />
        {/* the torch: flame, cup, handle */}
        <path d="M150 62 q16 16 9 30 h-18 q-7 -14 9 -30 z" />
        <path d="M134 94 h32 l-5 11 h-22 z" />
        <path d="M143 107 h14 l-3 36 h-8 z" />
      </g>
      <g stroke={gold} strokeWidth="3" strokeLinecap="round">
        {rays.map((a) => {
          const [x1, y1] = onCircle(150, 84, 24, a);
          const [x2, y2] = onCircle(150, 84, 56, a);
          return <path key={a} d={`M${x1.toFixed(1)} ${y1.toFixed(1)} L${x2.toFixed(1)} ${y2.toFixed(1)}`} />;
        })}
      </g>
    </>
  );
}

/**
 * Iowa: blue, white and red upright bands, the white twice as wide; on it a brown eagle with a
 * white head carrying a blue streamer, and the state's name in red below.
 */
function iowa() {
  const red = "#C8102E";
  const blue = "#1B3D8F";
  return (
    <>
      <rect width="300" height="200" fill="#fff" />
      <rect width="75" height="200" fill={blue} />
      <rect x="225" width="75" height="200" fill={red} />
      {/* the eagle: wings, body, tail, head */}
      <path d="M150 70 q-22 -34 -58 -32 q10 8 12 20 q6 14 30 22 z M150 70 q22 -34 58 -32 q-10 8 -12 20 q-6 14 -30 22 z" fill="#5A3A1E" />
      <ellipse cx="150" cy="80" rx="13" ry="19" fill="#5A3A1E" />
      <path d="M142 94 h16 l7 16 q-15 7 -30 0 z" fill="#fff" stroke="#5A3A1E" strokeWidth="2" />
      <circle cx="150" cy="58" r="9" fill="#fff" stroke="#5A3A1E" strokeWidth="2" />
      <path d="M150 58 l14 3 l-12 5 z" fill="#E8B321" />
      {/* the streamer */}
      <path d="M84 70 q16 -22 34 -6 q16 14 32 2 q16 -12 32 2 q18 16 34 -6" fill="none" stroke={blue} strokeWidth="9" strokeLinecap="round" />
      {/* IOWA */}
      <g fill="none" stroke={red} strokeWidth="8" strokeLinecap="round" strokeLinejoin="round">
        <path d="M98 130 v36" />
        <ellipse cx="124" cy="148" rx="11" ry="18" />
        <path d="M146 130 l7 36 l7 -28 l7 28 l7 -36" />
        <path d="M184 166 l10 -36 l10 36 M188 154 h12" />
      </g>
    </>
  );
}

/**
 * Kansas: the state seal on dark blue (a gold sun rising over hills, a river and a green field,
 * ringed in gold), a sunflower on a gold and blue bar above it, and the state's name in gold below.
 */
function kansas(id: string) {
  const gold = "#F2C230";
  const petals = Array.from({ length: 12 }, (_, i) => i * 30);
  return (
    <>
      <rect width="300" height="200" fill="#002569" />
      <clipPath id={`${id}ks`}>
        <circle cx="150" cy="110" r="44" />
      </clipPath>
      <g clipPath={`url(#${id}ks)`}>
        <rect x="100" y="60" width="100" height="100" fill="#BFE3F5" />
        <circle cx="166" cy="104" r="17" fill={gold} />
        <path d="M100 108 q22 -16 44 -2 q26 -14 56 0 v52 h-100 z" fill="#4E6FA8" />
        <path d="M100 118 h100 v12 h-100 z" fill="#2E6FB5" />
        <path d="M100 128 q50 -8 100 0 v32 h-100 z" fill="#3C7A3A" />
      </g>
      <circle cx="150" cy="110" r="44" fill="none" stroke={gold} strokeWidth="5" />
      {/* the sunflower on its bar */}
      <path d="M126 54 h48" stroke={gold} strokeWidth="7" />
      <path d="M126 54 h48" stroke="#7FB2E5" strokeWidth="7" strokeDasharray="8 8" />
      {petals.map((a) => {
        const [x, y] = onCircle(150, 32, 13, a);
        return <ellipse key={a} cx={x} cy={y} rx="8" ry="4.5" fill={gold} transform={`rotate(${a} ${x.toFixed(2)} ${y.toFixed(2)})`} />;
      })}
      <circle cx="150" cy="32" r="9" fill="#5A3A1E" />
      {/* KANSAS */}
      <g fill="none" stroke={gold} strokeWidth="5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M90 168 v22 M104 168 l-13 11 l13 11" />
        <path d="M112 190 l8 -22 l8 22 M115 183 h10" />
        <path d="M136 190 v-22 l14 22 v-22" />
        <path d="M172 171 q-7 -6 -12 -1 q-4 7 5 9 q10 2 6 9 q-6 5 -13 -1" />
        <path d="M180 190 l8 -22 l8 22 M183 183 h10" />
        <path d="M216 171 q-7 -6 -12 -1 q-4 7 5 9 q10 2 6 9 q-6 5 -13 -1" />
      </g>
    </>
  );
}

/**
 * Kentucky: the state seal on navy blue: two men shaking hands, one in buckskin and one in a
 * dark coat, in a white-ringed disc, with the commonwealth's name as a broken gold line arched
 * above and sprays of goldenrod below.
 */
function kentucky() {
  const gold = "#F2C230";
  return (
    <>
      <rect width="300" height="200" fill="#0A2463" />
      <circle cx="150" cy="98" r="46" fill="#2D5FB0" stroke="#fff" strokeWidth="4" />
      {/* the frontiersman, in buckskin */}
      <circle cx="134" cy="72" r="8" fill="#E8C9A0" />
      <path d="M124 82 h20 l3 30 h-7 l-2 22 h-9 l-2 -22 h-6 z" fill="#C99A5B" />
      {/* the statesman, in a dark coat */}
      <circle cx="166" cy="72" r="8" fill="#E8C9A0" />
      <path d="M156 82 h20 l3 30 h-6 l-2 22 h-9 l-2 -22 h-7 z" fill="#1A1A1A" />
      <path d="M163 82 h6 l-3 12 z" fill="#fff" />
      {/* their hands */}
      <path d="M140 96 h20" stroke="#E8C9A0" strokeWidth="7" strokeLinecap="round" />
      {/* the name above, goldenrod below */}
      <path d="M92 76 A62 62 0 0 1 208 76" fill="none" stroke={gold} strokeWidth="7" strokeDasharray="5 4" />
      <path d="M90 120 A62 62 0 0 0 210 120" fill="none" stroke="#3C7A3A" strokeWidth="4" />
      <path d="M88 122 A66 66 0 0 0 212 122" fill="none" stroke={gold} strokeWidth="10" strokeDasharray="9 7" strokeLinecap="round" />
    </>
  );
}

/**
 * Louisiana: a white pelican on blue, wings raised over her nest, feeding three chicks from her
 * breast (three red drops), and a white ribbon below.
 */
function louisiana() {
  const gold = "#E8B321";
  return (
    <>
      <rect width="300" height="200" fill="#134A9E" />
      {/* the nest */}
      <ellipse cx="150" cy="140" rx="50" ry="13" fill="#B8862B" />
      {/* wings, body */}
      <path d="M140 108 q-50 -8 -62 -66 q34 4 70 36 z M160 108 q50 -8 62 -66 q-34 4 -70 36 z" fill="#fff" />
      <ellipse cx="150" cy="106" rx="22" ry="28" fill="#fff" />
      {/* chicks */}
      <circle cx="122" cy="126" r="9" fill="#fff" />
      <circle cx="150" cy="132" r="9" fill="#fff" />
      <circle cx="178" cy="126" r="9" fill="#fff" />
      <path d="M124 118 l6 -9 l2 10 z M148 124 l2 -11 l4 11 z M176 118 l-6 -9 l-2 10 z" fill={gold} />
      {/* her head bent to her breast */}
      <path d="M150 44 q16 0 16 14 q0 10 -8 14 q-10 -2 -18 -8 q-4 -20 10 -20 z" fill="#fff" />
      <path d="M146 62 q-4 20 4 40 q6 -20 4 -40 z" fill={gold} />
      <circle cx="150" cy="104" r="3.5" fill="#C8102E" />
      <circle cx="143" cy="111" r="3.5" fill="#C8102E" />
      <circle cx="157" cy="111" r="3.5" fill="#C8102E" />
      {/* the ribbon */}
      <path d="M82 164 q68 26 136 0" fill="none" stroke={gold} strokeWidth="20" strokeLinecap="round" />
      <path d="M82 164 q68 26 136 0" fill="none" stroke="#fff" strokeWidth="14" strokeLinecap="round" />
    </>
  );
}

/**
 * Maine: the state's arms on blue: a shield with a pine tree and a moose resting under it, a
 * farmer and a seaman either side, the North Star over a red ribbon above and a pale blue ribbon
 * below.
 */
function maine(id: string) {
  const gold = "#F2C230";
  const shield = "M121 66 h58 v44 q0 26 -29 38 q-29 -12 -29 -38 z";
  return (
    <>
      <rect width="300" height="200" fill="#0A337F" />
      <clipPath id={`${id}me`}>
        <path d={shield} />
      </clipPath>
      <g clipPath={`url(#${id}me)`}>
        <rect x="115" y="60" width="70" height="92" fill="#E3F1FA" />
        <path d="M115 120 h70 v32 h-70 z" fill="#2E6FB5" />
        <path d="M115 126 q35 -10 70 0 v26 h-70 z" fill="#5A8A3A" />
        {/* the pine and the moose */}
        <path d="M147 100 h6 v28 h-6 z" fill="#5A3A1E" />
        <path d="M150 68 l17 22 h-9 l13 18 h-42 l13 -18 h-9 z" fill="#1F5C2E" />
        <ellipse cx="150" cy="128" rx="15" ry="7" fill="#6B4226" />
        <circle cx="133" cy="123" r="6" fill="#6B4226" />
      </g>
      <path d={shield} fill="none" stroke={gold} strokeWidth="4" />
      {/* the farmer and the seaman */}
      <circle cx="100" cy="74" r="8" fill="#E8C9A0" />
      <path d="M90 84 h20 l3 40 h-26 z" fill="#E8E2D0" />
      <path d="M87 124 h26 l1 38 h-28 z" fill="#8A6A3C" />
      <circle cx="200" cy="74" r="8" fill="#E8C9A0" />
      <path d="M190 84 h20 l3 40 h-26 z" fill="#7FB2E5" />
      <path d="M187 124 h26 l1 38 h-28 z" fill="#C9D3E0" />
      {/* the North Star and its ribbon */}
      <polygon points={star(150, 28, 15)} fill={gold} />
      <path d="M124 54 q26 -10 52 0" fill="none" stroke="#C8102E" strokeWidth="10" strokeLinecap="round" />
      {/* the ribbon below */}
      <path d="M88 170 q62 20 124 0" fill="none" stroke="#7FB2E5" strokeWidth="14" strokeLinecap="round" />
    </>
  );
}

/**
 * Maryland: quartered. First and fourth, the Calvert arms: six upright stripes of gold and black
 * with a diagonal band across them where the two swap. Second and third, the Crossland arms:
 * quartered white and red, with a trefoil-ended cross in the opposite colour.
 */
function maryland(id: string) {
  const gold = "#EAAA00";
  const red = "#A6192E";
  const black = "#111";
  // six stripes across a 150 × 100 quarter, starting with `first`
  const paly = (first: string, second: string) =>
    Array.from({ length: 6 }, (_, i) => <rect key={i} x={i * 25} width="25.5" height="100" fill={i % 2 ? second : first} />);
  const calvert = (
    <>
      {paly(gold, black)}
      <g clipPath={`url(#${id}bend)`}>{paly(black, gold)}</g>
    </>
  );
  const quarters = (a: string, b: string) => (
    <>
      <rect width="150" height="100" fill={a} />
      <rect x="75" width="75" height="50" fill={b} />
      <rect y="50" width="75" height="50" fill={b} />
    </>
  );
  const crossland = (
    <>
      {quarters("#fff", red)}
      <g clipPath={`url(#${id}cross)`}>{quarters(red, "#fff")}</g>
    </>
  );
  // one arm of the cross, ending in three lobes: drawn pointing right from the centre of the quarter, then turned
  const arm = (len: number, turn: number) => {
    const t = `rotate(${turn} 75 50)`;
    return (
      <>
        <rect x="75" y="42" width={len - 8} height="16" transform={t} />
        <circle cx={75 + len - 8} cy="50" r="10" transform={t} />
        <circle cx={75 + len - 20} cy="38" r="10" transform={t} />
        <circle cx={75 + len - 20} cy="62" r="10" transform={t} />
      </>
    );
  };
  return (
    <>
      <clipPath id={`${id}bend`}>
        <path d="M0 0 h42 l108 72 v28 h-42 l-108 -72 z" />
      </clipPath>
      <clipPath id={`${id}cross`}>
        {arm(64, 0)}
        {arm(64, 180)}
        {arm(44, 90)}
        {arm(44, -90)}
      </clipPath>
      {calvert}
      <g transform="translate(150 0)">{crossland}</g>
      <g transform="translate(0 100)">{crossland}</g>
      <g transform="translate(150 100)">{calvert}</g>
    </>
  );
}

/**
 * Massachusetts: on white, a blue shield with a gold figure holding a bow and a white star by
 * his head; a gold arm with a sword above it and a blue ribbon around the foot.
 */
function massachusetts() {
  const blue = "#0D2E7A";
  const gold = "#E8B321";
  return (
    <>
      <rect width="300" height="200" fill="#fff" />
      <path d="M110 52 q40 10 80 0 v50 q0 38 -40 56 q-40 -18 -40 -56 z" fill={blue} />
      {/* the figure, his bow and arrow */}
      <circle cx="152" cy="74" r="8" fill={gold} />
      <path d="M142 84 h20 l2 28 h-5 l-2 30 h-10 l-2 -30 h-5 z" fill={gold} />
      <path d="M134 86 q-12 24 0 48" fill="none" stroke={gold} strokeWidth="4" strokeLinecap="round" />
      <path d="M142 90 l-8 20" stroke={gold} strokeWidth="5" strokeLinecap="round" />
      <path d="M162 90 l8 16 M171 104 v26" stroke={gold} strokeWidth="4" strokeLinecap="round" />
      <polygon points={star(128, 70, 10)} fill="#fff" />
      {/* the arm and sword on its bar */}
      <path d="M130 42 h40" stroke={blue} strokeWidth="7" />
      <path d="M130 42 h40" stroke={gold} strokeWidth="7" strokeDasharray="7 7" />
      <path d="M168 36 q-4 -18 -22 -16" fill="none" stroke={gold} strokeWidth="9" strokeLinecap="round" />
      <path d="M150 22 L98 12 M140 12 l-3 16" fill="none" stroke={gold} strokeWidth="4" strokeLinecap="round" />
      {/* the ribbon */}
      <path d="M94 116 q-2 46 56 58 q58 -12 56 -58" fill="none" stroke={blue} strokeWidth="11" strokeLinecap="round" />
    </>
  );
}

/**
 * Michigan: the state's arms on dark blue: a pale blue shield with a gold sun rising over a lake,
 * an elk and a moose rearing either side, an eagle above under a red ribbon, and a white ribbon
 * below.
 */
function michigan(id: string) {
  const gold = "#F2C230";
  const brown = "#8A5A2B";
  const shield = "M122 70 h56 v40 q0 26 -28 38 q-28 -12 -28 -38 z";
  return (
    <>
      <rect width="300" height="200" fill="#0B2E6F" />
      <clipPath id={`${id}mi`}>
        <path d={shield} />
      </clipPath>
      <g clipPath={`url(#${id}mi)`}>
        <rect x="116" y="64" width="68" height="90" fill="#8CC6F0" />
        <circle cx="150" cy="112" r="15" fill={gold} />
        <path d="M116 112 h68 v42 h-68 z" fill="#2E6FB5" />
        <path d="M150 124 q16 -12 34 -6 v36 h-34 z" fill="#3C7A3A" />
      </g>
      <path d={shield} fill="none" stroke={gold} strokeWidth="4" />
      {/* the elk (thin antlers) and the moose (broad ones), rearing */}
      <g fill={brown}>
        <path d="M118 158 h-22 q-14 -34 4 -70 q-2 -12 10 -14 l8 6 l-2 12 q-4 6 -2 16 z" />
        <path d="M182 158 h22 q14 -34 -4 -70 q2 -12 -10 -14 l-8 6 l2 12 q4 6 2 16 z" />
        <ellipse cx="196" cy="62" rx="14" ry="7" transform="rotate(-20 196 62)" />
      </g>
      <path d="M108 76 q-8 -12 -4 -28 M104 66 l-11 -7 M103 56 l9 -8" fill="none" stroke="#D9B77E" strokeWidth="4" strokeLinecap="round" />
      {/* the eagle and the red ribbon */}
      <path d="M150 62 q-14 -22 -36 -18 q10 6 12 14 q8 6 24 8 z M150 62 q14 -22 36 -18 q-10 6 -12 14 q-8 6 -24 8 z" fill="#5A3A1E" />
      <circle cx="150" cy="48" r="7" fill="#fff" />
      <path d="M104 24 q46 -18 92 0" fill="none" stroke="#C8102E" strokeWidth="11" strokeLinecap="round" />
      {/* the ribbon below */}
      <path d="M86 172 q64 20 128 0" fill="none" stroke="#fff" strokeWidth="13" strokeLinecap="round" />
    </>
  );
}

/**
 * Minnesota (2024): a dark blue shape at the hoist, notched like the state's outline, with a
 * white eight-pointed star; the fly light blue.
 */
function minnesota() {
  return (
    <>
      <rect width="300" height="200" fill="#52C9E8" />
      <path d="M0 0 h132 l-44 100 l44 100 h-132 z" fill="#002D5D" />
      <polygon points={star(48, 100, 34, 8, 0.54)} fill="#fff" />
    </>
  );
}

/**
 * Mississippi (2021): a white magnolia on a blue band, ringed by twenty white stars with a gold
 * one at the top; a gold stripe and a red bar either side.
 */
function mississippi() {
  const gold = "#E8B321";
  const blue = "#001F5B";
  const ring = Array.from({ length: 20 }, (_, i) => (i < 10 ? -90 + (i + 1) * 14 : -90 - (i - 9) * 14));
  return (
    <>
      <rect width="300" height="200" fill="#C8102E" />
      <rect x="54" width="192" height="200" fill={gold} />
      <rect x="64" width="172" height="200" fill={blue} />
      {ring.map((a) => {
        const [x, y] = onCircle(150, 100, 74, a);
        return <polygon key={a} points={star(x, y, 7)} fill="#fff" />;
      })}
      <polygon points={star(150, 26, 10)} fill={gold} />
      {/* the magnolia: six outer petals, three inner, a gold heart */}
      <g fill="#fff" stroke={blue} strokeWidth="2">
        {[0, 60, 120, 180, 240, 300].map((a) => (
          <ellipse key={a} cx="150" cy="72" rx="17" ry="28" transform={`rotate(${a} 150 100)`} />
        ))}
        {[30, 150, 270].map((a) => (
          <ellipse key={a} cx="150" cy="84" rx="12" ry="17" transform={`rotate(${a} 150 100)`} />
        ))}
      </g>
      <circle cx="150" cy="100" r="8" fill={gold} />
    </>
  );
}

export const US_FLAGS_2: Record<string, (id: string) => ReactNode> = {
  "us-in": indiana,
  "us-ia": iowa,
  "us-ks": kansas,
  "us-ky": kentucky,
  "us-la": louisiana,
  "us-me": maine,
  "us-md": maryland,
  "us-ma": massachusetts,
  "us-mi": michigan,
  "us-mn": minnesota,
  "us-ms": mississippi,
};
