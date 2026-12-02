/**
 * The bits of the map built as DOM rather than by React: the neighbourhood popup and the names
 * written on areas. Their text comes from the data host (OpenStreetMap names, zone names), so
 * it is only ever set as text, never parsed as HTML.
 */

/** The popup for a neighbourhood on the whole-map colouring: its name, nation and scores. */
export function zonePopup(props: Record<string, unknown>, indicators: { id: string; label: string }[], [low, high]: [string, string]): HTMLElement {
  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text?: unknown, className?: string) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  };
  const box = el("div", undefined, "zone-pop");
  box.append(el("strong", props.n), el("div", `${props.c} · scored 1 (${low.toLowerCase()}) to 10 (${high.toLowerCase()})`, "muted"));
  const table = el("table");
  for (const i of indicators) {
    if (props[i.id] === undefined) continue;
    const row = el("tr");
    row.append(el("td", i.label), el("td", props[i.id], "num"));
    table.append(row);
  }
  box.append(table);
  return box;
}

/** An area's name on the map, pressable: `short` on a phone, the whole name read out. */
export function areaLabel(short: string, name: string, selected: boolean, onPress: () => void): HTMLButtonElement {
  const node = document.createElement("button");
  node.className = `area-label${selected ? " sel" : ""}`;
  node.textContent = short;
  node.setAttribute("aria-label", name);
  node.addEventListener("click", (ev) => {
    ev.stopPropagation();
    onPress();
  });
  return node;
}
