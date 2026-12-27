import type { Metadata, Viewport } from "next";
import Link from "next/link";
import { Suspense } from "react";
import DataDate from "@/components/DataDate";
import FindCustomer from "@/components/FindCustomer";
import Logo from "@/components/Logo";
import NavLinks from "@/components/NavLinks";
import TrustDrawing from "@/components/TrustDrawing";
import "./globals.css";
import "./shell.css";
import "./dashboard.css";

export const metadata: Metadata = {
  title: "Market Basket Analysis",
  description:
    "Who to call this week, what to offer them and what sells together, for a UK online gift shop.",
};

// Browser bar in the colour of the sheet (same values as --shell)
export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#fcfdfc" },
    { media: "(prefers-color-scheme: dark)", color: "#0f1714" },
  ],
};

// Same size as the date while it loads: the header does not jump (CLS)
const DATE_PLACEHOLDER = (
  <p className="data-date is-placeholder" aria-hidden="true">
    Data as of 00 Mmm 0000
  </p>
);

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#content">
          Skip to content
        </a>
        <div className="shell">
          <header className="site-header">
            <div className="site-header-inner">
              <Link href="/" className="brand" translate="no">
                <Logo />
                <span className="brand-name">Market Basket Analysis</span>
              </Link>
              <FindCustomer />
              <nav aria-label="Main">
                <NavLinks />
              </nav>
              <div className="side-foot">
                <div className="side-trust">
                  <TrustDrawing />
                  <p>See how the score did on real orders</p>
                  <Link className="button button-primary" href="/model">
                    Can I trust it?
                  </Link>
                </div>
                <Suspense fallback={DATE_PLACEHOLDER}>
                  <DataDate />
                </Suspense>
              </div>
            </div>
          </header>
          <div className="shell-main">
            <div id="content" tabIndex={-1}>
              {children}
            </div>
            <footer className="site-footer">
              <p className="trust-link">
                <Link href="/model">Can I trust these numbers?</Link>
              </p>
              <p>
                Two years of orders from a UK online gift shop: the Online Retail II dataset, UCI
                Machine Learning Repository (CC BY 4.0). Customers appear only as a number.
              </p>
            </footer>
          </div>
        </div>
      </body>
    </html>
  );
}
