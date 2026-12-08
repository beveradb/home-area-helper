import type { ReactNode } from "react";

/** A five-pointed star as polygon points: centre, outer radius. */
function star(cx: number, cy: number, r: number): string {
  return Array.from({ length: 10 }, (_, i) => {
    const d = i % 2 ? r * 0.4 : r;
    const a = (-90 + i * 36) * (Math.PI / 180);
    return `${(cx + Math.cos(a) * d).toFixed(1)},${(cy + Math.sin(a) * d).toFixed(1)}`;
  }).join(" ");
}

/** Points on a circle: n of them, evenly spaced, the first at `from` degrees (0 is the top). */
function ring(cx: number, cy: number, r: number, n: number, from = 0): [number, number, number][] {
  return Array.from({ length: n }, (_, i) => {
    const deg = from + (i * 360) / n;
    const a = ((deg - 90) * Math.PI) / 180;
    return [cx + Math.cos(a) * r, cy + Math.sin(a) * r, deg];
  });
}

/** Capital letters and figures as strokes in a 10 by 14 box: the few that these flags spell out. */
const GLYPHS: Record<string, string> = {
  A: "M0 14 L5 0 L10 14 M2.2 9 H7.8",
  E: "M10 0 H0 V14 H10 M0 7 H7",
  F: "M10 0 H0 V14 M0 7 H7",
  G: "M10 3 Q8.5 0 5 0 Q0 0 0 7 Q0 14 5 14 Q10 14 10 8 H5.5",
  H: "M0 0 V14 M10 0 V14 M0 7 H10",
  K: "M0 0 V14 M10 0 L0 8.5 M3.8 5.6 L10 14",
  L: "M0 0 V14 H10",
  M: "M0 14 V0 L5 8 L10 0 V14",
  N: "M0 14 V0 L10 14 V0",
  O: "M5 0 Q10 0 10 7 Q10 14 5 14 Q0 14 0 7 Q0 0 5 0 Z",
  R: "M0 14 V0 H6 Q10 0 10 3.5 Q10 7 6 7 H0 M5 7 L10 14",
  S: "M10 3 Q9 0 5 0 Q0 0 0 3.5 Q0 7 5 7 Q10 7 10 10.5 Q10 14 5 14 Q1 14 0 11",
  T: "M0 0 H10 M5 0 V14",
  "1": "M2 3.5 L5.5 0 V14",
  "5": "M9 0 H1.5 V6 H5 Q10 6 10 10 Q10 14 5 14 Q1.5 14 0 12",
  "8": "M5 0 Q9 0 9 3.5 Q9 7 5 7 Q1 7 1 3.5 Q1 0 5 0 Z M5 7 Q10 7 10 10.5 Q10 14 5 14 Q0 14 0 10.5 Q0 7 5 7 Z",
  "9": "M9 4.5 Q9 9 5 9 Q1 9 1 4.5 Q1 0 5 0 Q9 0 9 4.5 V10 Q9 14 4 14",
};

/**
 * A word the flag itself carries in large letters (a state's name, a year), drawn as strokes and
 * centred on `cx` with its top at `y`. At 36 px it is a bar of the right colour in the right place.
 */
function word(text: string, cx: number, y: number, height: number, colour: string) {
  const s = height / 14;
  const advance = 14.5;
  const width = text.length * advance - 4.5;
  return (
    <g transform={`translate(${(cx - (width * s) / 2).toFixed(1)} ${y}) scale(${s.toFixed(3)})`} fill="none" stroke={colour} strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
      {[...text].map((ch, i) => (GLYPHS[ch] ? <path key={i} d={GLYPHS[ch]} transform={`translate(${(i * advance).toFixed(1)} 0)`} /> : null))}
    </g>
  );
}

/**
 * Missouri: red, white and blue bands, and in the middle the seal as far as 36 px can carry it: a
 * blue ring of twenty-four stars around two grizzly bears holding a round shield.
 */
function missouri() {
  const blue = "#002F87";
  const bear = "#6B4226";
  return (
    <>
      <rect width="300" height="200" fill={blue} />
      <rect width="300" height="133.33" fill="#fff" />
      <rect width="300" height="66.67" fill="#C8102E" />
      <circle cx="150" cy="100" r="56" fill={blue} />
      {ring(150, 100, 46.5, 24).map(([x, y]) => (
        <circle key={`${x.toFixed(1)},${y.toFixed(1)}`} cx={x} cy={y} r="3.2" fill="#fff" />
      ))}
      <circle cx="150" cy="100" r="37" fill="#fff" />
      {/* the bears, standing either side */}
      <path d="M118 124 q-4 -26 8 -42 q-2 -8 6 -9 q8 1 6 9 l2 42 z" fill={bear} />
      <path d="M182 124 q4 -26 -8 -42 q2 -8 -6 -9 q-8 1 -6 9 l-2 42 z" fill={bear} />
      {/* the shield between them: the bear and crescent, and the arms of the United States */}
      <circle cx="150" cy="101" r="17" fill="#E0B23A" />
      <path d="M150 88 a13 13 0 0 0 0 26 z" fill="#C8102E" />
      <path d="M150 88 a13 13 0 0 1 0 26 z" fill={blue} />
      {/* the helmet above */}
      <path d="M142 80 q8 -14 16 0 z" fill="#8A8F98" />
    </>
  );
}

/**
 * Montana: the state's name in gold above the seal, on blue. The seal, as far as 36 px can carry
 * it: the sun rising behind snowy mountains, the Great Falls of the Missouri, and green ground
 * with a plough in front.
 */
function montana(id: string) {
  const gold = "#F2B700";
  return (
    <>
      <rect width="300" height="200" fill="#00247D" />
      {word("MONTANA", 150, 12, 28, gold)}
      <clipPath id={`${id}mt`}>
        <circle cx="150" cy="122" r="62" />
      </clipPath>
      <g clipPath={`url(#${id}mt)`}>
        <rect x="80" y="55" width="140" height="140" fill="#9CCBEE" />
        <circle cx="118" cy="112" r="24" fill="#F7D23E" />
        {/* mountains, snow on the peaks */}
        <path d="M80 128 L112 84 L136 112 L166 74 L196 110 L220 96 V140 H80 Z" fill="#5B5F8F" />
        <path d="M112 84 l-10 14 l10 -4 l9 6 z M166 74 l-12 15 l12 -5 l11 7 z" fill="#fff" />
        {/* the falls and the river */}
        <path d="M178 116 h34 v10 h-8 v16 h-26 z" fill="#EAF4FB" />
        <path d="M80 140 h140 v20 h-140 z" fill="#2E6FB5" />
        <path d="M80 150 q50 -14 100 2 q24 6 40 0 v50 h-140 z" fill="#3C8A3A" />
        {/* the plough */}
        <path d="M124 166 l34 -6 l8 10 l-22 4 z M158 160 l22 -10" fill="#6B4226" stroke="#6B4226" strokeWidth="4" strokeLinecap="round" />
      </g>
      <circle cx="150" cy="122" r="62" fill="none" stroke={gold} strokeWidth="6" />
    </>
  );
}

/**
 * Nebraska: the state seal in gold and silver on blue, as far as 36 px can carry it: a gold disc
 * with its lettered rim, and inside it silver mountains, a steamboat on the Missouri and the
 * smith's anvil in front.
 */
function nebraska() {
  const blue = "#00297A";
  const gold = "#DDAE38";
  const silver = "#DCE0E6";
  return (
    <>
      <rect width="300" height="200" fill={blue} />
      <circle cx="150" cy="100" r="68" fill={gold} />
      <circle cx="150" cy="100" r="62" fill="none" stroke="#9A741C" strokeWidth="2.5" />
      <circle cx="150" cy="100" r="47" fill="#9A741C" />
      <circle cx="150" cy="100" r="44" fill={gold} />
      {/* mountains, the river with its steamboat, the anvil */}
      <path d="M110 92 L128 70 L142 86 L158 64 L176 86 L190 78 V96 H110 Z" fill={silver} />
      <path d="M108 100 h84 v12 h-84 z" fill={silver} />
      <path d="M130 100 h34 l-5 -9 h-24 z M146 91 v-10 h5 v10 z" fill="#9A741C" />
      <path d="M134 120 h32 v7 h-10 v8 h8 v6 h-28 v-6 h8 v-8 h-10 z" fill={silver} />
    </>
  );
}

/**
 * Nevada: cobalt blue, and in the upper hoist a silver star between two sprays of sagebrush with
 * yellow flowers, under a gold scroll.
 */
function nevada() {
  const flowers = ring(74, 66, 41, 24, 97.5).filter(([, , deg]) => deg < 265);
  return (
    <>
      <rect width="300" height="200" fill="#00338D" />
      {/* the sagebrush: a half wreath, open at the top */}
      <path d="M33 62 A41 41 0 0 0 115 62" fill="none" stroke="#2E8B3D" strokeWidth="12" strokeLinecap="round" />
      {flowers.map(([x, y]) => (
        <circle key={`${x.toFixed(1)},${y.toFixed(1)}`} cx={x} cy={y} r="3.4" fill="#F7D23E" />
      ))}
      <polygon points={star(74, 64, 27)} fill="#D9DDE3" />
      {/* the scroll */}
      <path d="M36 32 Q74 4 112 32" fill="none" stroke="#F2B700" strokeWidth="11" strokeLinecap="round" />
    </>
  );
}

/**
 * New Hampshire: the state seal on blue inside a gold wreath of laurel with nine stars. The seal,
 * as far as 36 px can carry it: the frigate Raleigh on the stocks, flags flying, with the sun
 * rising over the water behind her and granite in front.
 */
function newHampshire(id: string) {
  const gold = "#F2B700";
  const hull = "#5A3A1E";
  return (
    <>
      <rect width="300" height="200" fill="#002664" />
      {/* the wreath: laurel leaves, every third place a star */}
      {ring(150, 100, 82, 27).map(([x, y, deg], i) =>
        i % 3 === 0 ? <polygon key={i} points={star(x, y, 9)} fill={gold} /> : <ellipse key={i} cx={x} cy={y} rx="9" ry="4.5" fill={gold} transform={`rotate(${deg.toFixed(1)} ${x.toFixed(1)} ${y.toFixed(1)})`} />,
      )}
      <clipPath id={`${id}nh`}>
        <circle cx="150" cy="100" r="60" />
      </clipPath>
      <g clipPath={`url(#${id}nh)`}>
        <rect x="85" y="35" width="130" height="130" fill="#F6E3A1" />
        <circle cx="150" cy="112" r="30" fill="#F2B700" />
        <rect x="85" y="112" width="130" height="60" fill="#2E6FB5" />
        <path d="M85 134 q40 -10 70 0 q30 8 60 -2 v40 h-130 z" fill="#8A8F98" />
        {/* the ship: hull, three masts, flags */}
        <path d="M108 104 h86 q-4 22 -18 24 h-52 q-12 -4 -16 -24 z" fill={hull} />
        <path d="M128 104 v-38 M150 104 v-48 M172 104 v-38" stroke={hull} strokeWidth="4" />
        <path d="M130 66 h16 v10 h-16 z M152 56 h18 v11 h-18 z M174 66 h16 v10 h-16 z" fill="#C8102E" />
      </g>
      <circle cx="150" cy="100" r="60" fill="none" stroke={gold} strokeWidth="6" />
    </>
  );
}

/**
 * New Jersey: the state's arms on buff, as far as 36 px can carry them: a blue shield with three
 * ploughs, a horse's head above it, Liberty and Ceres standing either side, and a blue scroll
 * beneath.
 */
function newJersey() {
  const blue = "#2B4C9B";
  const gown = "#F7F3E8";
  return (
    <>
      <rect width="300" height="200" fill="#E1B584" />
      {/* Liberty, with her cap on a staff, and Ceres, with her horn of plenty */}
      <path d="M98 78 q9 -11 18 0 l7 78 h-32 z" fill={gown} />
      <path d="M100 100 l20 14 l3 42 h-16 z" fill={blue} />
      <circle cx="107" cy="68" r="9" fill="#C98F62" />
      <path d="M88 156 V50" stroke="#5A3A1E" strokeWidth="4" strokeLinecap="round" />
      <path d="M80 52 q8 -16 16 0 z" fill="#C8102E" />
      <path d="M184 78 q9 -11 18 0 l7 78 h-32 z" fill={gown} />
      <path d="M200 100 l-20 14 l-3 42 h16 z" fill={blue} />
      <circle cx="193" cy="68" r="9" fill="#C98F62" />
      <path d="M204 96 q22 -4 20 -28 q-14 4 -24 18 z" fill="#D9A520" />
      {/* the shield and its three ploughs */}
      <path d="M124 72 h52 v42 q0 24 -26 36 q-26 -12 -26 -36 z" fill={blue} />
      <path d="M134 86 h32 M136 106 h28 M140 126 h20" stroke="#F2C230" strokeWidth="7" strokeLinecap="round" />
      {/* the helmet and the horse's head */}
      <path d="M138 70 q12 -18 24 0 z" fill="#8A8F98" />
      <path d="M142 54 q0 -22 18 -26 l2 8 q8 8 4 18 l-8 -4 l-2 8 z" fill="#6B4226" />
      {/* the scroll */}
      <path d="M96 168 Q150 190 204 168" fill="none" stroke={blue} strokeWidth="13" strokeLinecap="round" />
    </>
  );
}

/**
 * New Mexico: the red sun of the Zia on yellow: a ring with four rays to each of the four
 * directions, the inner pair of each four longer than the outer.
 */
function newMexico() {
  const red = "#BF0A30";
  // one group of four rays, pointing up; the other three are this one turned
  const rays = [-17.25, -5.75, 5.75, 17.25].map((x, i) => `M${150 + x} 72 V${i === 1 || i === 2 ? 34 : 44}`).join(" ");
  return (
    <>
      <rect width="300" height="200" fill="#FFD700" />
      <g stroke={red} strokeWidth="7.5" strokeLinecap="round">
        {[0, 90, 180, 270].map((a) => (
          <path key={a} d={rays} transform={`rotate(${a} 150 100)`} />
        ))}
      </g>
      <circle cx="150" cy="100" r="19" fill="none" stroke={red} strokeWidth="7.5" />
    </>
  );
}

/**
 * North Dakota: on blue, an eagle with its wings spread and a striped shield on its breast, an
 * olive branch in one claw and arrows in the other, a gold sunburst of stars above and a red
 * scroll beneath.
 */
function northDakota() {
  const brown = "#5F3B1F";
  const gold = "#F2B700";
  const red = "#C8102E";
  return (
    <>
      <rect width="300" height="200" fill="#003F87" />
      {/* the sunburst and its stars */}
      <path d="M150 52 L112 22 Q150 -4 188 22 Z" fill={gold} />
      {[
        [126, 24],
        [138, 17],
        [150, 14],
        [162, 17],
        [174, 24],
        [144, 30],
        [156, 30],
      ].map(([x, y]) => (
        <circle key={`${x},${y}`} cx={x} cy={y} r="3.2" fill="#fff" />
      ))}
      {/* the eagle: wings, tail, body, white head with a gold beak */}
      <path d="M150 92 Q120 60 62 52 Q70 78 92 96 Q84 100 80 112 Q112 122 150 116 Q188 122 220 112 Q216 100 208 96 Q230 78 238 52 Q180 60 150 92 Z" fill={brown} />
      <path d="M132 136 h36 l8 26 h-52 z" fill={brown} />
      <path d="M140 74 q0 -18 14 -18 q12 0 12 12 l-10 4 v10 z" fill="#fff" />
      <path d="M140 68 l-14 6 l14 4 z" fill={gold} />
      {/* the olive branch and the arrows */}
      <path d="M124 138 L92 160" stroke="#2E8B3D" strokeWidth="9" strokeLinecap="round" />
      <path d="M176 138 L210 160 M182 132 L216 150" stroke="#D9DDE3" strokeWidth="4.5" strokeLinecap="round" />
      {/* the shield: red and white stripes under a blue chief */}
      <path d="M126 88 h48 v34 q0 18 -24 26 q-24 -8 -24 -26 z" fill="#fff" />
      <path d="M133 100 h7 v40 l-7 -6 z M146.5 100 h7 v47 l-3.5 1.5 l-3.5 -1.5 z M160 100 h7 v34 l-7 6 z" fill={red} />
      <path d="M126 88 h48 v14 h-48 z" fill="#0A2A66" />
      <path d="M126 88 h48 v34 q0 18 -24 26 q-24 -8 -24 -26 z" fill="none" stroke="#fff" strokeWidth="2.5" />
      {/* the scroll */}
      <path d="M78 176 Q150 198 222 176" fill="none" stroke={red} strokeWidth="14" strokeLinecap="round" />
    </>
  );
}

/**
 * Ohio: the swallowtail burgee, filling the frame's height on a white ground: five stripes, red
 * and white, narrowing to the two points of the fly, and a blue triangle at the hoist with
 * seventeen white stars around a white O with a red centre.
 */
function ohio() {
  const red = "#C8102E";
  // the burgee narrows from the full height at the hoist to 160 at the fly: stripe k's upper edge
  const edge = (k: number) => `0,${k * 40} 300,${20 + k * 32}`;
  const flip = (pts: string) => pts.split(" ").reverse().join(" ");
  const stars: [number, number][] = [
    [16, 28],
    [30, 43],
    [14, 64],
    [12, 100],
    [14, 136],
    [30, 157],
    [16, 172],
    [46, 54],
    [46, 146],
    [74, 64],
    [74, 136],
    [92, 85],
    [92, 115],
    [106, 100],
    [119, 91],
    [119, 109],
    [132, 100],
  ];
  return (
    <>
      <rect width="300" height="200" fill="#fff" />
      {[0, 2, 4].map((k) => (
        <polygon key={k} points={`${edge(k)} ${flip(edge(k + 1))}`} fill={red} />
      ))}
      {/* the notch of the swallowtail */}
      <polygon points="301,18 222,100 301,182" fill="#fff" />
      <polygon points="0,0 156,100 0,200" fill="#001C5A" />
      <circle cx="50" cy="100" r="27" fill="#fff" />
      <circle cx="50" cy="100" r="16" fill={red} />
      {stars.map(([x, y]) => (
        <polygon key={`${x},${y}`} points={star(x, y, 7)} fill="#fff" />
      ))}
    </>
  );
}

/**
 * Oklahoma: on sky blue, an Osage shield of buffalo hide with six crosses and seven eagle
 * feathers hanging from it, crossed by a peace pipe and an olive branch, and the state's name in
 * white beneath.
 */
function oklahoma() {
  const hide = "#C9A06A";
  const feathers = [-66, -44, -22, 0, 22, 44, 66];
  const crosses: [number, number][] = [
    [131, 62],
    [169, 62],
    [124, 84],
    [176, 84],
    [136, 104],
    [164, 104],
  ];
  return (
    <>
      <rect width="300" height="200" fill="#0072CE" />
      {/* the feathers: white, tipped dark, fanned along the shield's lower edge */}
      {feathers.map((a) => (
        <g key={a} transform={`rotate(${a} 150 84)`}>
          <path d="M150 122 q9 18 0 42 q-9 -24 0 -42 z" fill="#fff" />
          <path d="M145.8 152 h8.4 q-1.2 7 -4.2 12 q-3 -5 -4.2 -12 z" fill="#4A2E18" />
        </g>
      ))}
      <circle cx="150" cy="84" r="46" fill={hide} stroke="#8B6234" strokeWidth="4" />
      <g stroke="#F3E6C8" strokeWidth="4" strokeLinecap="round">
        {crosses.map(([x, y]) => (
          <path key={`${x},${y}`} d={`M${x - 6} ${y} h12 M${x} ${y - 6} v12`} />
        ))}
      </g>
      {/* the olive branch, and over it the pipe with its red bowl */}
      <path d="M96 54 L204 110" stroke="#2E8B3D" strokeWidth="9" strokeLinecap="round" />
      <path d="M94 112 L206 54" stroke="#F3E6C8" strokeWidth="6" strokeLinecap="round" />
      <path d="M94 112 l-3 -14" stroke="#A8402A" strokeWidth="8" strokeLinecap="round" />
      {word("OKLAHOMA", 150, 172, 20, "#fff")}
    </>
  );
}

/**
 * Oregon: the front of the flag, gold on navy: the state's name above, 1859 below, and between
 * them the shield under its eagle, ringed by thirty-three stars. Inside the shield, as far as
 * 36 px can carry it: the sun setting over the ocean, mountains, the ribbon across the middle and
 * a sheaf and plough beneath.
 */
function oregon() {
  const navy = "#002A86";
  const gold = "#FFC72C";
  return (
    <>
      <rect width="300" height="200" fill={navy} />
      {word("STATE OF OREGON", 150, 9, 17, gold)}
      {ring(150, 102, 61, 33).map(([x, y]) => (
        <circle key={`${x.toFixed(1)},${y.toFixed(1)}`} cx={x} cy={y} r="3.1" fill={gold} />
      ))}
      {/* the eagle on top of the shield */}
      <path d="M112 62 q20 -20 38 -4 q18 -16 38 4 q-20 -6 -30 6 h-16 q-10 -12 -30 -6 z" fill={gold} />
      {/* the shield */}
      <path d="M108 70 q21 8 42 -2 q21 10 42 2 q6 44 -42 82 q-48 -38 -42 -82 z" fill={gold} />
      {/* the sun on the ocean, the mountains, the ribbon, the sheaf and the plough */}
      <path d="M122 96 a13 13 0 0 1 26 0 z" fill={navy} />
      <path d="M150 96 l12 -16 l9 10 l8 -8 l8 14 z" fill={navy} />
      <path d="M111 101 h78 v9 h-78 z" fill={navy} />
      <path d="M134 118 h7 v16 h-7 z M148 122 l18 -5 l4 7 l-18 6 z" fill={navy} />
      {word("1859", 150, 173, 19, gold)}
    </>
  );
}

/** Flags of the United States' states, Missouri to Oregon, keyed by region id. */
export const US_FLAGS_3: Record<string, (id: string) => ReactNode> = {
  "us-mo": missouri,
  "us-mt": montana,
  "us-ne": nebraska,
  "us-nv": nevada,
  "us-nh": newHampshire,
  "us-nj": newJersey,
  "us-nm": newMexico,
  "us-nd": northDakota,
  "us-oh": ohio,
  "us-ok": oklahoma,
  "us-or": oregon,
};
