import { type ReactNode, useId } from "react";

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

const FLAGS: Record<string, (id: string) => ReactNode> = {
  gb: unionFlag,
  "us-sc": southCarolina,
};
