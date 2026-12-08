import type { ReactNode } from "react";

/** A five-pointed star as polygon points, one point up; `r` is the radius of its points. */
function star(cx: number, cy: number, r: number): string {
  return Array.from({ length: 10 }, (_, i) => {
    const d = i % 2 ? r * 0.382 : r;
    const a = (-90 + i * 36) * (Math.PI / 180);
    return `${(cx + Math.cos(a) * d).toFixed(1)},${(cy + Math.sin(a) * d).toFixed(1)}`;
  }).join(" ");
}

/**
 * A name on a flag, which 36 px cannot carry as letters: a row of blocks where the word stands,
 * one per letter, so the flag keeps its band of colour there.
 */
function word(x: number, y: number, widths: number[], height: number, fill: string) {
  let at = x;
  return widths.map((w, i) => {
    const left = at;
    at += w + 4;
    return <rect key={i} x={left} y={y} width={w} height={height} fill={fill} />;
  });
}

/** Alabama: a crimson St Andrew's cross on white. */
function alabama() {
  return (
    <>
      <rect width="300" height="200" fill="#fff" />
      <path d="M-30 -20 L330 220 M330 -20 L-30 220" stroke="#B10021" strokeWidth="34" />
    </>
  );
}

/**
 * Arizona: thirteen rays, red and gold, fanning from the centre over the top half; the bottom half
 * blue; a copper star over the middle.
 */
function arizona() {
  const at = (i: number) => {
    const a = ((180 + (i * 180) / 13) * Math.PI) / 180;
    return `${(150 + Math.cos(a) * 400).toFixed(1)} ${(100 + Math.sin(a) * 400).toFixed(1)}`;
  };
  return (
    <>
      <rect width="300" height="100" fill="#BF0A30" />
      {[1, 3, 5, 7, 9, 11].map((i) => (
        <path key={i} d={`M150 100 L${at(i)} L${at(i + 1)} Z`} fill="#FED700" />
      ))}
      <rect y="100" width="300" height="100" fill="#002664" />
      <polygon points={star(150, 100, 54)} fill="#CE5C17" />
    </>
  );
}

/**
 * Arkansas: a white diamond on red, inside a blue band of twenty-five white stars; in the diamond
 * the state's name (a row of blue blocks here) with one blue star above it and three below.
 */
function arkansas() {
  const blue = "#002D62";
  // the band's stars: evenly round a diamond midway through the band, starting at its foot
  const stars = Array.from({ length: 25 }, (_, i) => {
    const t = (i / 25) * 4;
    const side = Math.floor(t);
    const f = t - side;
    const corners: [number, number][] = [[150, 178], [271, 100], [150, 22], [29, 100]];
    const [ax, ay] = corners[side]!;
    const [bx, by] = corners[(side + 1) % 4]!;
    return [ax + (bx - ax) * f, ay + (by - ay) * f] as const;
  });
  return (
    <>
      <rect width="300" height="200" fill="#BF0A30" />
      <path d="M150 8 L292 100 L150 192 L8 100 Z" fill={blue} />
      <path d="M150 36 L249 100 L150 164 L51 100 Z" fill="#fff" />
      {stars.map(([x, y], i) => (
        <polygon key={i} points={star(x, y, 7.5)} fill="#fff" />
      ))}
      {word(100, 91, [9, 9, 9, 9, 9, 9, 9, 9], 16, blue)}
      <polygon points={star(150, 66, 12)} fill={blue} />
      <polygon points={star(120, 124, 11)} fill={blue} />
      <polygon points={star(180, 124, 11)} fill={blue} />
      <polygon points={star(150, 144, 11)} fill={blue} />
    </>
  );
}

/** Colorado: blue, white and blue bands; a red C towards the hoist, wrapped round a gold disc. */
function colorado() {
  return (
    <>
      <rect width="300" height="200" fill="#002868" />
      <rect y="66.67" width="300" height="66.67" fill="#fff" />
      <path d="M179.9 125.6 A67 67 0 1 1 179.9 74.4 L149.4 87 A34 34 0 1 0 149.4 113 Z" fill="#BF0A30" />
      <circle cx="118" cy="100" r="34" fill="#FFD700" />
    </>
  );
}

/**
 * Connecticut: a white shield on azure blue, as far as 36 px can carry it: three grapevines, each
 * green leaves and purple fruit on a stake, inside a gold border; the white motto ribbon beneath.
 */
function connecticut() {
  const gold = "#C9A227";
  const vine = (x: number, y: number) => (
    <g key={`${x},${y}`}>
      <path d={`M${x} ${y - 20} V${y + 20}`} stroke="#6B4226" strokeWidth="4" />
      <ellipse cx={x} cy={y - 9} rx="15" ry="10" fill="#3C7A3A" />
      <circle cx={x - 8} cy={y + 7} r="7" fill="#6A2C91" />
      <circle cx={x + 8} cy={y + 9} r="7" fill="#6A2C91" />
    </g>
  );
  return (
    <>
      <rect width="300" height="200" fill="#1B4AA0" />
      <path d="M96 30 q27 10 54 -2 q27 12 54 2 q-9 30 0 58 q2 38 -54 58 q-56 -20 -54 -58 q9 -28 0 -58 z" fill="#fff" stroke={gold} strokeWidth="6" strokeLinejoin="round" />
      {vine(126, 62)}
      {vine(174, 62)}
      {vine(150, 110)}
      <path d="M84 156 q66 28 132 0 l10 20 q-76 28 -152 0 z" fill="#fff" stroke={gold} strokeWidth="4" strokeLinejoin="round" />
    </>
  );
}

/**
 * Delaware: a buff diamond on colonial blue, holding the state's arms as far as 36 px can carry
 * them: a shield banded gold, blue and white, a farmer and a soldier either side, a ship above and
 * a ribbon below; the date under the diamond is a row of white dashes.
 */
function delaware() {
  return (
    <>
      <rect width="300" height="200" fill="#6FA3CC" />
      <path d="M150 10 L268 92 L150 174 L32 92 Z" fill="#E8D5A2" />
      {/* the ship above the shield */}
      <path d="M138 56 h24 l-4 8 h-16 z" fill="#5A3A1E" />
      <path d="M142 38 h16 v16 h-16 z" fill="#fff" />
      {/* the shield: wheat, the river, the ox's field */}
      <path d="M126 68 h48 v20 h-48 z" fill="#D9A521" />
      <path d="M126 88 h48 v10 h-48 z" fill="#2E6FB5" />
      <path d="M126 98 h48 v6 q0 18 -24 26 q-24 -8 -24 -26 z" fill="#fff" />
      <path d="M126 68 h48 v36 q0 18 -24 26 q-24 -8 -24 -26 z" fill="none" stroke="#8A6A2A" strokeWidth="3" />
      {/* the farmer and the soldier */}
      <circle cx="106" cy="70" r="7" fill="#C89B6D" />
      <path d="M98 79 h16 l3 49 h-22 z" fill="#3C7A3A" />
      <circle cx="194" cy="70" r="7" fill="#C89B6D" />
      <path d="M186 79 h16 l3 49 h-22 z" fill="#1F3F7A" />
      <path d="M104 136 q46 16 92 0 l4 11 q-50 17 -100 0 z" fill="#fff" stroke="#8A6A2A" strokeWidth="2" />
      {word(105, 182, [26, 6, 10, 36], 9, "#fff")}
    </>
  );
}

/** District of Columbia: three red stars above two red bars, on white. */
function districtOfColumbia() {
  const red = "#E4002B";
  return (
    <>
      <rect width="300" height="200" fill="#fff" />
      <rect y="60" width="300" height="40" fill={red} />
      <rect y="120" width="300" height="40" fill={red} />
      {[70, 150, 230].map((x) => (
        <polygon key={x} points={star(x, 31, 22)} fill={red} />
      ))}
    </>
  );
}

/**
 * Florida: a red St Andrew's cross on white with the state seal over the middle, as far as 36 px
 * can carry it: a gold rim, the sun and its rays in a yellow sky, blue water with a steamboat,
 * a green shore and a sabal palm.
 */
function florida(id: string) {
  return (
    <>
      <rect width="300" height="200" fill="#fff" />
      <path d="M-30 -20 L330 220 M330 -20 L-30 220" stroke="#C8102E" strokeWidth="30" />
      <clipPath id={`${id}fl`}>
        <circle cx="150" cy="100" r="50" />
      </clipPath>
      <g clipPath={`url(#${id}fl)`}>
        <rect x="95" y="45" width="110" height="110" fill="#F7D85A" />
        <path d="M128 108 L96 78 M128 108 L112 56 M128 108 L140 50 M128 108 L166 58" stroke="#E8742A" strokeWidth="6" />
        <circle cx="128" cy="108" r="19" fill="#E8742A" />
        <rect x="95" y="106" width="110" height="50" fill="#2E7FC1" />
        {/* the steamboat */}
        <path d="M104 112 h36 l-5 9 h-27 z" fill="#fff" />
        <path d="M117 98 h7 v14 h-7 z" fill="#3A2A1A" />
        <path d="M95 138 q50 -26 110 -18 v40 h-110 z" fill="#3C7A3A" />
        {/* the palm */}
        <path d="M171 132 Q174 104 173 84 L179 84 Q181 106 181 132 Z" fill="#6B4226" />
        {[-160, -115, -65, -20, 25, 155].map((a) => {
          const r = (a * Math.PI) / 180;
          const cx = 176 + Math.cos(r) * 13;
          const cy = 82 + Math.sin(r) * 11;
          return <ellipse key={a} cx={cx} cy={cy} rx="15" ry="5" fill="#2F6B2F" transform={`rotate(${a} ${cx} ${cy})`} />;
        })}
      </g>
      <circle cx="150" cy="100" r="50" fill="none" stroke="#D9A521" strokeWidth="7" />
    </>
  );
}

/**
 * Georgia (the 2003 flag): red, white and red bars with a blue canton; in it the gold arch on three
 * pillars from the state's arms, ringed by thirteen white stars.
 */
function georgia() {
  const gold = "#EAAA00";
  return (
    <>
      <rect width="300" height="200" fill="#BF0A30" />
      <rect y="66.67" width="300" height="66.67" fill="#fff" />
      <rect width="133.33" height="133.33" fill="#002868" />
      {Array.from({ length: 13 }, (_, i) => {
        const a = ((-90 + (i * 360) / 13) * Math.PI) / 180;
        return <polygon key={i} points={star(66.7 + Math.cos(a) * 52, 67 + Math.sin(a) * 52, 8)} fill="#fff" />;
      })}
      <g fill="none" stroke={gold}>
        <path d="M42 62 Q66.7 22 91.4 62" strokeWidth="8" />
        <path d="M38 62 h57.4 M38 98 h57.4" strokeWidth="7" />
        <path d="M46 62 v36 M66.7 62 v36 M87.4 62 v36" strokeWidth="8" />
      </g>
    </>
  );
}

/**
 * Idaho: the state seal on blue with a red scroll beneath, as far as 36 px can carry them: a gold
 * ring round sky, snow-topped mountains and green ground; a shield in the middle with a woman in
 * white on one side and a miner on the other; gold edging on the scroll.
 */
function idaho(id: string) {
  const gold = "#E3B32B";
  return (
    <>
      <rect width="300" height="200" fill="#0A2D82" />
      <clipPath id={`${id}id`}>
        <circle cx="150" cy="86" r="56" />
      </clipPath>
      <g clipPath={`url(#${id}id)`}>
        <rect x="90" y="26" width="120" height="120" fill="#9CC9EC" />
        <path d="M90 96 L118 52 L140 82 L162 46 L188 84 L200 68 L212 96 Z" fill="#6E6A9A" />
        <path d="M118 52 l-9 14 h18 z M162 46 l-10 16 h20 z" fill="#fff" />
        <rect x="90" y="92" width="120" height="54" fill="#3C7A3A" />
        {/* the shield: sky, pines and the river */}
        <path d="M132 70 h36 v30 q0 16 -18 24 q-18 -8 -18 -24 z" fill="#CFE6F5" stroke={gold} strokeWidth="4" />
        <path d="M134 100 h32 q0 14 -16 21 q-16 -7 -16 -21 z" fill="#2E7FC1" />
        {/* the woman and the miner */}
        <circle cx="116" cy="76" r="6" fill="#C89B6D" />
        <path d="M109 84 h14 l4 44 h-22 z" fill="#fff" />
        <circle cx="184" cy="76" r="6" fill="#C89B6D" />
        <path d="M177 84 h14 l3 44 h-20 z" fill="#6B4226" />
      </g>
      <circle cx="150" cy="86" r="56" fill="none" stroke={gold} strokeWidth="9" />
      <path d="M92 160 q58 16 116 0 l6 22 q-64 16 -128 0 z" fill="#C8102E" stroke={gold} strokeWidth="4" strokeLinejoin="round" />
    </>
  );
}

/**
 * Illinois: the eagle from the state seal on white, as far as 36 px can carry it: a brown eagle on
 * a rock with a red ribbon in its beak, the stars-and-stripes shield at its feet, the sun rising
 * over water behind, green ground, and the state's name below (a row of blue blocks here).
 */
function illinois() {
  return (
    <>
      <rect width="300" height="200" fill="#fff" />
      {/* the sun over the water */}
      <path d="M196 124 a26 26 0 0 1 52 0 z" fill="#F2C230" />
      <path d="M222 124 L190 96 M222 124 L212 84 M222 124 L240 86 M222 124 L258 102" stroke="#F2C230" strokeWidth="5" />
      <rect x="178" y="124" width="84" height="12" fill="#2E7FC1" />
      <path d="M40 150 q110 -30 222 -14 v22 h-222 z" fill="#3C7A3A" />
      <path d="M112 150 q8 -26 40 -24 q26 2 32 24 z" fill="#8C8C8C" />
      {/* the eagle: wings and body */}
      <path d="M150 92 Q112 84 92 40 Q126 52 150 74 Q174 52 208 40 Q188 84 150 92 Z" fill="#5A3A1E" />
      <ellipse cx="152" cy="100" rx="17" ry="27" fill="#5A3A1E" />
      {/* the ribbon, then the eagle's white head over it */}
      <path d="M128 70 Q96 44 70 62 Q52 76 60 96" fill="none" stroke="#C8102E" strokeWidth="9" strokeLinecap="round" />
      <path d="M128 70 Q150 20 196 22 Q226 24 238 46" fill="none" stroke="#C8102E" strokeWidth="9" strokeLinecap="round" />
      <circle cx="146" cy="68" r="11" fill="#fff" stroke="#5A3A1E" strokeWidth="2" />
      <path d="M136 66 l-11 5 l11 3 z" fill="#F2C230" />
      {/* the shield */}
      <g transform="rotate(-18 112 124)">
        <path d="M94 104 h36 v24 q0 14 -18 20 q-18 -6 -18 -20 z" fill="#fff" stroke="#8A1A2B" strokeWidth="2" />
        <path d="M100 116 v25 M112 116 v31 M124 116 v25" stroke="#C8102E" strokeWidth="6" />
        <path d="M94 104 h36 v13 h-36 z" fill="#0A3161" />
      </g>
      {word(96, 170, [5, 12, 12, 5, 14, 14, 5, 13], 16, "#0A3161")}
    </>
  );
}

export const US_FLAGS_1: Record<string, (id: string) => ReactNode> = {
  "us-al": alabama,
  "us-az": arizona,
  "us-ar": arkansas,
  "us-co": colorado,
  "us-ct": connecticut,
  "us-de": delaware,
  "us-dc": districtOfColumbia,
  "us-fl": florida,
  "us-ga": georgia,
  "us-id": idaho,
  "us-il": illinois,
};
