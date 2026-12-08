import type { ReactNode } from "react";

/** A five-pointed star as polygon points: centre, outer radius, and the angle of its first point (-90 is straight up). */
function star(cx: number, cy: number, r: number, angle = -90) {
  return Array.from({ length: 10 }, (_, i) => {
    const d = i % 2 ? r * 0.382 : r;
    const a = (angle + i * 36) * (Math.PI / 180);
    return `${(cx + Math.cos(a) * d).toFixed(1)},${(cy + Math.sin(a) * d).toFixed(1)}`;
  }).join(" ");
}

/**
 * Pennsylvania: the state's arms on blue, as far as 36 px can carry them: a shield banded blue
 * (the ship), gold (the plough) and green (the wheat), a black horse rearing either side, the
 * eagle above and a red scroll below.
 */
function pennsylvania(id: string) {
  const shield = "M120 58 h60 v46 q0 28 -30 40 q-30 -12 -30 -40 z";
  const black = "#16161A";
  // one horse, rearing towards the shield; drawn on the left and mirrored for the right
  const horse = (
    <g transform="translate(-8 0)">
      <path d="M80 168 L78 138 Q70 120 84 104 Q92 92 100 78 Q104 58 116 48 L120 54 L130 64 L126 70 L116 68 Q114 78 114 86 L126 82 L128 88 L114 96 L124 104 L121 110 L108 106 Q106 124 100 136 L104 168 H96 L92 144 L88 168 Z" fill={black} />
      <path d="M78 128 Q64 138 68 160" fill="none" stroke={black} strokeWidth="6" strokeLinecap="round" />
    </g>
  );
  return (
    <>
      <rect width="300" height="200" fill="#0A2D6E" />
      {horse}
      <g transform="translate(300 0) scale(-1 1)">{horse}</g>
      <clipPath id={`${id}sh`}>
        <path d={shield} />
      </clipPath>
      <g clipPath={`url(#${id}sh)`}>
        <rect x="120" y="58" width="60" height="30" fill="#5B9BD5" />
        <rect x="120" y="88" width="60" height="22" fill="#F2C230" />
        <rect x="120" y="110" width="60" height="40" fill="#2E7D32" />
        {/* the ship, the plough, the three sheaves */}
        <path d="M150 62 l12 18 h-24 z" fill="#fff" />
        <path d="M134 82 h32 l-5 6 h-22 z" fill="#3B2A1A" />
        <path d="M134 102 h22 l8 -8" fill="none" stroke="#6B4226" strokeWidth="4" />
        <circle cx="136" cy="120" r="5" fill="#F2C230" />
        <circle cx="150" cy="124" r="5" fill="#F2C230" />
        <circle cx="164" cy="120" r="5" fill="#F2C230" />
      </g>
      <path d={shield} fill="none" stroke="#F2C230" strokeWidth="4" />
      {/* the eagle */}
      <path d="M126 50 q24 -26 48 0 q-12 -5 -24 6 q-12 -11 -24 -6 z" fill="#3B2A1A" />
      <circle cx="150" cy="38" r="6" fill="#fff" />
      {/* the cornstalk and olive branch, and the scroll */}
      <path d="M112 150 q22 12 38 2 q16 10 38 -2" fill="none" stroke="#4C9A46" strokeWidth="5" strokeLinecap="round" />
      <path d="M96 170 q54 20 108 0" fill="none" stroke="#C8102E" strokeWidth="11" strokeLinecap="round" />
    </>
  );
}

/** Rhode Island: a gold anchor on white inside a ring of thirteen gold stars, with a blue ribbon below it. */
function rhodeIsland() {
  const gold = "#E0A526";
  return (
    <>
      <rect width="300" height="200" fill="#fff" />
      {Array.from({ length: 13 }, (_, i) => {
        const a = (-90 + (i * 360) / 13) * (Math.PI / 180);
        return <polygon key={i} points={star(150 + Math.cos(a) * 84, 100 + Math.sin(a) * 84, 10)} fill={gold} />;
      })}
      <g fill="none" stroke={gold} strokeWidth="9" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="150" cy="46" r="7" strokeWidth="6" />
        <path d="M150 54 V132" />
        <path d="M130 68 H170" />
        <path d="M114 100 Q118 132 150 132 Q182 132 186 100" />
      </g>
      <path d="M114 86 l-12 20 h24 z M186 86 l-12 20 h24 z" fill={gold} />
      <path d="M112 150 q38 14 76 0" fill="none" stroke="#1B3A8C" strokeWidth="15" strokeLinecap="round" />
    </>
  );
}

/**
 * South Dakota: the state seal in blue and white inside a gold sunburst, on sky blue. The seal is
 * its hills, river and sky; the gold lettering around the sun is too small to draw.
 */
function southDakota(id: string) {
  const navy = "#1B3F8B";
  const rays = Array.from({ length: 72 }, (_, i) => {
    const r = i % 2 ? 56 : 76;
    const a = (i * 5 * Math.PI) / 180;
    return `${(150 + Math.cos(a) * r).toFixed(1)},${(100 + Math.sin(a) * r).toFixed(1)}`;
  }).join(" ");
  return (
    <>
      <rect width="300" height="200" fill="#1E9BD7" />
      <polygon points={rays} fill="#FFD100" />
      <circle cx="150" cy="100" r="54" fill="#fff" />
      <clipPath id={`${id}sl`}>
        <circle cx="150" cy="100" r="40" />
      </clipPath>
      <g clipPath={`url(#${id}sl)`}>
        <rect x="110" y="60" width="80" height="80" fill="#CFE3F7" />
        <path d="M110 96 q16 -22 34 -6 q18 -20 46 4 v46 h-80 z" fill={navy} />
        <path d="M110 118 q40 -14 80 6 v16 h-80 z" fill="#7FB2E5" />
      </g>
      <circle cx="150" cy="100" r="44" fill="none" stroke={navy} strokeWidth="7" />
    </>
  );
}

/**
 * Tennessee: three white stars in a blue disc ringed with white, on red; a blue bar at the fly
 * with a thin white stripe inside it.
 */
function tennessee() {
  const blue = "#002D65";
  // the stars sit around the middle of the disc, each with one point towards it; the highest is nearest the hoist
  const stars = [-108, 12, 132].map((deg) => {
    const a = (deg * Math.PI) / 180;
    return <polygon key={deg} points={star(138 + Math.cos(a) * 25, 100 + Math.sin(a) * 25, 20, deg + 180)} fill="#fff" />;
  });
  return (
    <>
      <rect width="300" height="200" fill="#CC0000" />
      <rect x="275" width="25" height="200" fill="#fff" />
      <rect x="280" width="20" height="200" fill={blue} />
      <circle cx="138" cy="100" r="58" fill="#fff" />
      <circle cx="138" cy="100" r="52" fill={blue} />
      {stars}
    </>
  );
}

/**
 * Utah (the 2024 flag): a blue sky over white mountains with five peaks, over red rock; in the
 * middle a blue hexagon edged in gold, holding a gold beehive with a white star beneath it.
 */
function utah() {
  const blue = "#071D49";
  const gold = "#FFB81C";
  return (
    <>
      <rect width="300" height="200" fill="#fff" />
      <path d="M0 0 H300 V92 L262 64 L240 80 L205 42 L182 62 L150 20 L118 62 L95 42 L60 80 L38 64 L0 92 Z" fill={blue} />
      <path d="M0 136 H66 L108 164 H192 L234 136 H300 V200 H0 Z" fill="#AA0200" />
      <path d="M150 46 L198 73 V127 L150 154 L102 127 V73 Z" fill={blue} stroke={gold} strokeWidth="8" strokeLinejoin="miter" />
      {/* the beehive: a dome in bands, with its door */}
      <path d="M127 116 v-14 q0 -30 23 -30 q23 0 23 30 v14 z" fill={gold} />
      <path d="M131 86 h38 M128 96 h44 M127 106 h46" stroke={blue} strokeWidth="3" />
      <path d="M145 116 v-6 q5 -6 10 0 v6 z" fill={blue} />
      <polygon points={star(150, 132, 11)} fill="#fff" />
    </>
  );
}

/**
 * Vermont: the state's arms on blue, as far as 36 px can carry them: a shield with a tall pine
 * against a yellow sky and green hills, a stag's head above, pine boughs curving up either side
 * and a red scroll below.
 */
function vermont(id: string) {
  const shield = "M116 56 q34 -10 68 0 v48 q0 28 -34 42 q-34 -14 -34 -42 z";
  const pine = "#1F5E2E";
  return (
    <>
      <rect width="300" height="200" fill="#0B4A8F" />
      {/* the pine boughs */}
      <path d="M150 158 Q92 158 84 78 M150 158 Q208 158 216 78" fill="none" stroke="#2F8A3E" strokeWidth="13" strokeLinecap="round" />
      <clipPath id={`${id}sh`}>
        <path d={shield} />
      </clipPath>
      <g clipPath={`url(#${id}sh)`}>
        <rect x="110" y="40" width="80" height="110" fill="#F7D35B" />
        <path d="M110 100 q18 -22 36 -6 q20 -20 44 2 v54 h-80 z" fill="#4F8F6A" />
        <path d="M110 118 h80 v32 h-80 z" fill="#5FA83C" />
        {/* the cow and the sheaves */}
        <ellipse cx="170" cy="122" rx="9" ry="5" fill="#9A4A2A" />
        <path d="M126 112 v12 M134 116 v12" stroke="#F2C230" strokeWidth="5" strokeLinecap="round" />
        {/* the pine */}
        <path d="M147 100 h6 v36 h-6 z" fill="#5A3A1E" />
        <path d="M150 58 l14 22 h-8 l12 20 h-36 l12 -20 h-8 z" fill={pine} />
      </g>
      <path d={shield} fill="none" stroke="#C9A227" strokeWidth="4" />
      {/* the stag's head and antlers */}
      <path d="M143 34 h14 l-3 18 h-8 z" fill="#8A5A2B" />
      <path d="M145 34 Q134 30 132 16 M139 27 L130 24 M155 34 Q166 30 168 16 M161 27 L170 24" fill="none" stroke="#8A5A2B" strokeWidth="4" strokeLinecap="round" />
      <path d="M100 174 q50 18 100 0" fill="none" stroke="#C8102E" strokeWidth="11" strokeLinecap="round" />
    </>
  );
}

/**
 * Virginia: the round seal on deep blue: a white disc edged with a wreath of green leaves and red
 * flowers, and on it Virtus in blue, spear in hand, standing over the fallen tyrant.
 */
function virginia() {
  return (
    <>
      <rect width="300" height="200" fill="#00297B" />
      <circle cx="150" cy="100" r="78" fill="#fff" />
      <circle cx="150" cy="100" r="68" fill="none" stroke="#3C8A3A" strokeWidth="12" />
      {Array.from({ length: 12 }, (_, i) => {
        const a = (i * 30 * Math.PI) / 180;
        return <circle key={i} cx={150 + Math.cos(a) * 68} cy={100 + Math.sin(a) * 68} r="6" fill="#C8102E" />;
      })}
      {/* the tyrant, lying */}
      <path d="M116 132 q34 -16 68 0 q-34 12 -68 0 z" fill="#7A2E8E" />
      <circle cx="188" cy="130" r="7" fill="#E8B896" />
      {/* Virtus: spear, tunic, head and helmet */}
      <path d="M128 52 V128" stroke="#6B4226" strokeWidth="4" strokeLinecap="round" />
      <path d="M142 74 h18 l6 30 l-4 22 h-10 l-2 -16 l-2 16 h-10 l-2 -22 z" fill="#2E6FB5" />
      <path d="M142 80 L130 92" stroke="#E8B896" strokeWidth="6" strokeLinecap="round" />
      <circle cx="151" cy="64" r="9" fill="#E8B896" />
      <path d="M141 62 q10 -18 20 0 z" fill="#C9A227" />
    </>
  );
}

/**
 * Washington: the state seal on green: a gold ring around a blue ground, with the bust of George
 * Washington (dark coat, white stock, grey hair).
 */
function washington(id: string) {
  return (
    <>
      <rect width="300" height="200" fill="#00854A" />
      <circle cx="150" cy="100" r="72" fill="#FFD100" />
      <circle cx="150" cy="100" r="72" fill="none" stroke="#1A1A1A" strokeWidth="2" />
      <circle cx="150" cy="100" r="52" fill="#4FB3E8" stroke="#1A1A1A" strokeWidth="2" />
      <clipPath id={`${id}sl`}>
        <circle cx="150" cy="100" r="51" />
      </clipPath>
      <g clipPath={`url(#${id}sl)`}>
        {/* shoulders, stock, hair, face */}
        <path d="M100 160 q4 -40 36 -46 h28 q32 6 36 46 z" fill="#2A2A30" />
        <path d="M141 112 h18 l-9 22 z" fill="#fff" />
        <path d="M128 90 q-4 -30 22 -30 q26 0 22 30 q4 14 -6 18 h-32 q-10 -4 -6 -18 z" fill="#E4E4E4" />
        <path d="M136 86 q0 -16 14 -16 q14 0 14 16 q0 24 -14 28 q-14 -4 -14 -28 z" fill="#E8B896" />
      </g>
    </>
  );
}

/**
 * West Virginia: white with a blue border; in the middle the state's arms: a boulder with a
 * farmer and a miner either side, a red scroll above, and a wreath of rhododendron (green leaves,
 * pink flowers) below.
 */
function westVirginia() {
  return (
    <>
      <rect width="300" height="200" fill="#002868" />
      <rect x="15" y="15" width="270" height="170" fill="#fff" />
      {/* the wreath and its flowers */}
      <path d="M92 112 Q98 166 150 166 Q202 166 208 112" fill="none" stroke="#2F8A3E" strokeWidth="13" strokeLinecap="round" />
      {[
        [95, 126],
        [108, 150],
        [134, 164],
        [166, 164],
        [192, 150],
        [205, 126],
      ].map(([x, y]) => (
        <circle key={`${x},${y}`} cx={x} cy={y} r="6" fill="#E46A9A" />
      ))}
      {/* the ground, the boulder, the farmer and the miner */}
      <path d="M108 136 q42 -10 84 0 v8 h-84 z" fill="#4C9A46" />
      <path d="M134 138 v-44 q2 -14 16 -14 q14 0 16 14 v44 z" fill="#B9A988" />
      <path d="M138 96 h24 v20 h-24 z" fill="#8A7A5C" />
      <path d="M114 138 l2 -36 q7 -8 14 0 l2 36 z" fill="#7A4A2A" />
      <circle cx="123" cy="90" r="8" fill="#E8B896" />
      <path d="M168 138 l2 -36 q7 -8 14 0 l2 36 z" fill="#3A4A6A" />
      <circle cx="177" cy="90" r="8" fill="#E8B896" />
      {/* the scrolls */}
      <path d="M98 60 q52 -30 104 0" fill="none" stroke="#C8102E" strokeWidth="12" strokeLinecap="round" />
      <path d="M118 176 q32 8 64 0" fill="none" stroke="#C8102E" strokeWidth="9" strokeLinecap="round" />
    </>
  );
}

// the letters of Wisconsin's name and year, each as strokes in a box 22 high: [path, width]
const GLYPHS: Record<string, [string, number]> = {
  W: ["M0 0 L4 22 L8 6 L12 22 L16 0", 16],
  I: ["M0 0 V22", 0],
  S: ["M12 3 Q6 -2 2 3 Q-2 9 6 11 Q14 13 11 19 Q6 24 0 19", 12],
  C: ["M13 4 Q7 -3 2 5 Q-1 11 2 17 Q7 25 13 18", 13],
  O: ["M7 0 Q0 0 0 11 Q0 22 7 22 Q14 22 14 11 Q14 0 7 0 Z", 14],
  N: ["M0 22 V0 L13 22 V0", 13],
  "1": ["M0 5 L6 0 V22", 6],
  "8": ["M7 0 Q1 0 1 5.5 Q1 11 7 11 Q13 11 13 5.5 Q13 0 7 0 Z M7 11 Q0 11 0 16.5 Q0 22 7 22 Q14 22 14 16.5 Q14 11 7 11 Z", 14],
  "4": ["M10 22 V0 L0 15 H14", 14],
};

/** A word in the stroked capitals above, centred on x = 150 with its top at `y`. */
function lettering(word: string, y: number) {
  const gap = 8;
  const width = [...word].reduce((w, ch) => w + GLYPHS[ch][1], 0) + gap * (word.length - 1);
  let x = 150 - width / 2;
  return (
    <g fill="none" stroke="#fff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round">
      {[...word].map((ch, i) => {
        const [d, w] = GLYPHS[ch];
        const at = x;
        x += w + gap;
        return <path key={i} d={d} transform={`translate(${at.toFixed(1)} ${y})`} />;
      })}
    </g>
  );
}

/**
 * Wisconsin: the state's arms on blue between the state's name and 1848 in white: a gold shield
 * in quarters with the national shield at its heart, a sailor and a miner either side, the badger
 * above, and the horn of plenty and lead ingots below.
 */
function wisconsin() {
  const shield = "M124 72 h52 v32 q0 20 -26 30 q-26 -10 -26 -30 z";
  return (
    <>
      <rect width="300" height="200" fill="#002986" />
      {lettering("WISCONSIN", 12)}
      {lettering("1848", 168)}
      {/* the sailor and the miner */}
      <path d="M96 138 l3 -30 h14 l3 30 z" fill="#fff" />
      <path d="M97 82 h18 l2 28 h-22 z" fill="#7FB2E5" />
      <circle cx="106" cy="72" r="8" fill="#E8B896" />
      <path d="M184 138 l3 -30 h14 l3 30 z" fill="#8A6A3A" />
      <path d="M185 82 h18 l2 28 h-22 z" fill="#fff" />
      <circle cx="194" cy="72" r="8" fill="#E8B896" />
      {/* the shield, its quarters and the national shield */}
      <path d={shield} fill="#F2C230" stroke="#8A5A2B" strokeWidth="3" />
      <path d="M150 72 V134 M124 100 H176" stroke="#8A5A2B" strokeWidth="3" />
      <circle cx="150" cy="100" r="11" fill="#fff" stroke="#8A5A2B" strokeWidth="2" />
      <path d="M140 96 a10.5 10.5 0 0 1 20 0 z" fill="#002986" />
      <path d="M146 97 v13 M154 97 v13" stroke="#C8102E" strokeWidth="3" />
      {/* the badger on its scroll */}
      <path d="M118 64 q32 -10 64 0" fill="none" stroke="#fff" strokeWidth="7" strokeLinecap="round" />
      <ellipse cx="150" cy="52" rx="20" ry="8" fill="#4A3A2E" />
      <path d="M132 52 h22" stroke="#fff" strokeWidth="3" strokeLinecap="round" />
      {/* the horn of plenty and the lead ingots */}
      <path d="M116 156 q10 -16 30 -10 q-8 12 -24 14 z" fill="#E08A1E" />
      <path d="M158 158 h28 l-6 -8 h-16 z M165 150 h14 l-4 -7 h-6 z" fill="#B8BCC4" />
    </>
  );
}

/**
 * Wyoming: a white bison, facing the hoist, on blue inside a white border and a red one; the
 * state seal is the blue ring on its ribs.
 */
function wyoming() {
  const blue = "#0A2A66";
  return (
    <>
      <rect width="300" height="200" fill="#BF0A30" />
      <rect x="17" y="17" width="266" height="166" fill="#fff" />
      <rect x="26" y="26" width="248" height="148" fill={blue} />
      <g fill="#fff">
        {/* the bison: low head and beard, high hump, the back sloping to the rump, four legs */}
        <path d="M70 116 Q68 98 84 92 C90 60 120 48 142 54 C166 58 186 72 210 74 Q230 78 227 106 L224 150 H213 L210 118 Q204 122 197 120 L195 150 H185 L182 120 Q162 130 146 128 L144 150 H134 L132 130 H125 L123 150 H113 L110 128 Q102 134 96 136 L88 146 Q86 132 78 128 Q70 124 70 116 Z" />
      </g>
      <path d="M88 94 q-10 -2 -9 -13 M226 86 q12 10 8 32" fill="none" stroke="#fff" strokeWidth="5" strokeLinecap="round" />
      <circle cx="160" cy="94" r="14" fill="none" stroke={blue} strokeWidth="4" />
      <circle cx="160" cy="94" r="5" fill={blue} />
    </>
  );
}

export const US_FLAGS_4: Record<string, (id: string) => ReactNode> = {
  "us-pa": pennsylvania,
  "us-ri": rhodeIsland,
  "us-sd": southDakota,
  "us-tn": tennessee,
  "us-ut": utah,
  "us-vt": vermont,
  "us-va": virginia,
  "us-wa": washington,
  "us-wv": westVirginia,
  "us-wi": wisconsin,
  "us-wy": wyoming,
};
