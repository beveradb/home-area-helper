/**
 * "Clear and start again": everything this site keeps in the browser goes, and the page opens
 * at the start, as a first visit sees it (Andrew, 2026-12-08: a way to see what a brand new
 * visitor sees). What we keep is all in localStorage under our own prefixes: the region chosen
 * (`homearea.region`), saved searches (`homearea.saved.v2` and its import flag), a flag
 * older versions set once the pitch was seen (`homearea.introSeen`, no longer read), and the
 * 2019 app's saves (`hah_…`). The search itself
 * lives in the address, so the address goes back to the bare site.
 */
const OURS = ["homearea.", "hah_"];

/** Removes our keys from `storage`; returns how many went. Anything else there is left alone. */
export function clearOurs(storage: Storage): number {
  const keys: string[] = [];
  for (let i = 0; i < storage.length; i++) {
    const k = storage.key(i);
    if (k && OURS.some((p) => k.startsWith(p))) keys.push(k);
  }
  for (const k of keys) storage.removeItem(k);
  return keys.length;
}

/** Clears both stores (each can throw when storage is blocked) and reopens the site at its start. */
export function clearAndStartAgain(go: (url: string) => void = (url) => location.assign(url)): void {
  for (const get of [() => localStorage, () => sessionStorage]) {
    try {
      clearOurs(get());
    } catch {
      /* blocked storage: nothing was kept there either */
    }
  }
  go("/");
}
