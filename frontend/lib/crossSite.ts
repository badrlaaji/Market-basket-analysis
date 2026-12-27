/**
 * True if another web site sent this request with the browser of the merchant.
 * Browsers say it in Sec-Fetch-Site (https, localhost), or at least in Origin.
 */
export function isCrossSite(request: Request): boolean {
  const site = request.headers.get("sec-fetch-site");
  if (site !== null) return site !== "same-origin";
  const origin = request.headers.get("origin");
  if (origin === null) return false; // not a browser form or script
  return !URL.canParse(origin) || new URL(origin).host !== request.headers.get("host");
}
