/**
 * Cloudflare Web Analytics' site token for homearea.info. Public by design: it is in every page that
 * counts and can only report page loads. In a file of its own so that GitGuardian, which reads it
 * as a secret, ignores this path alone (.gitguardian.yaml) and still scans analytics.ts.
 */
export const CF_TOKEN = "c219ab6f03bc4af78d103f02759ea3c7";
