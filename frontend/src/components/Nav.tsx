"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const svg = {
  className: "h-6 w-6",
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.8,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
};

const TABS = [
  {
    href: "/",
    label: "Today",
    icon: (
      <svg {...svg}>
        <path d="M12 3l2.4 5.1 5.6.7-4.1 3.9 1 5.5L12 15.5 7.1 18.2l1-5.5L4 8.8l5.6-.7z" />
      </svg>
    ),
  },
  {
    href: "/beitraege",
    label: "Posts",
    icon: (
      <svg {...svg}>
        <path d="M4 5h16v11H9l-5 4z" />
      </svg>
    ),
  },
  {
    href: "/einstellungen",
    label: "Settings",
    icon: (
      <svg {...svg}>
        <path d="M4 7h10M18 7h2M4 17h2M10 17h10" />
        <circle cx="16" cy="7" r="2" />
        <circle cx="8" cy="17" r="2" />
      </svg>
    ),
  },
];

export function Nav() {
  const path = usePathname();
  return (
    <nav className="fixed inset-x-0 bottom-0 z-30 mx-auto flex max-w-md gap-1 border-t border-sand bg-cream/90 px-3 pb-[env(safe-area-inset-bottom)] pt-2 backdrop-blur-lg">
      {TABS.map((t) => {
        const active = path === t.href;
        return (
          <Link
            key={t.href}
            href={t.href}
            aria-current={active ? "page" : undefined}
            className={`flex flex-1 flex-col items-center gap-0.5 rounded-2xl py-2 text-[11px] font-semibold transition active:scale-95 ${
              active ? "bg-espresso text-cream" : "text-mocha"
            }`}
          >
            {t.icon}
            {t.label}
          </Link>
        );
      })}
    </nav>
  );
}
