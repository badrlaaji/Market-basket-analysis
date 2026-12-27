"use client"; // needs the current URL to mark the active page

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

// 24 × 24 line icons (decorative: the label says it)
const ICONS: Record<string, ReactNode> = {
  "/": (
    <>
      <path d="M3.5 20.5V3.5M3.5 20.5h17" />
      <path d="M7.3 13.7c2.2-2 3.8-3.2 5.6-4.8l1.1 4.4 4.9-4.1" />
    </>
  ),
  "/win-back": (
    <path d="M6 4h3l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v3a2 2 0 0 1-2 2A16 16 0 0 1 4 6a2 2 0 0 1 2-2z" />
  ),
  "/basket": (
    <>
      <circle cx="9.6" cy="19.2" r="0.9" />
      <circle cx="17.9" cy="19.2" r="0.9" />
      <path d="M3.5 4h3l2 10.2a1.5 1.5 0 0 0 1.5 1.2h7.4a1.5 1.5 0 0 0 1.5-1.2l1.2-6.4H7.3" />
    </>
  ),
  "/results": (
    <>
      <circle cx="12" cy="8.7" r="5.7" />
      <path d="M8.9 14.2l-1 7.5 4.1-2.5 4.1 2.5-1-7.5" />
    </>
  ),
  "/segments": (
    <>
      <circle cx="9" cy="8" r="3" />
      <path d="M3 20a6 6 0 0 1 12 0M16 11a3 3 0 1 0-1-5.8M17 14a5 5 0 0 1 4 6" />
    </>
  ),
};

// Named by the task of the week; every older route stays reachable from its page
const LINKS = [
  { href: "/", label: "This week", paths: ["/"] },
  { href: "/win-back", label: "Win back", paths: ["/win-back"] },
  { href: "/basket", label: "Sell more", paths: ["/basket", "/rules"] },
  { href: "/segments", label: "Customers", paths: ["/segments"] },
  { href: "/results", label: "Results", paths: ["/results"] },
];

/** "page" on the link to this page, "true" on its section (/rules is in Sell more). */
function current(link: (typeof LINKS)[number], pathname: string) {
  if (pathname === link.href) return "page";
  return link.paths.includes(pathname) ? "true" : undefined;
}

/** Main navigation; the current task gets aria-current. */
export default function NavLinks() {
  const pathname = usePathname();

  return (
    <ul className="nav">
      {LINKS.map((link) => (
        <li key={link.href}>
          <Link href={link.href} aria-current={current(link, pathname)}>
            <svg className="nav-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
              {ICONS[link.href]}
            </svg>
            {link.label}
          </Link>
        </li>
      ))}
    </ul>
  );
}
