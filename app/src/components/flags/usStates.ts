import type { ReactNode } from "react";
import { US_FLAGS_1 } from "./usStates1";
import { US_FLAGS_2 } from "./usStates2";
import { US_FLAGS_3 } from "./usStates3";
import { US_FLAGS_4 } from "./usStates4";
import { US_FLAGS_5 } from "./usStates5";

/** The state flags drawn on 2026-12-08, by region id ("us-fl"). The first five states' are in `Flag.tsx`. */
export const US_STATE_FLAGS: Record<string, (id: string) => ReactNode> = { ...US_FLAGS_1, ...US_FLAGS_2, ...US_FLAGS_3, ...US_FLAGS_4, ...US_FLAGS_5 };
