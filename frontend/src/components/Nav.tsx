import Link from "next/link";

const LINKS = [
  { href: "/", label: "Heute" },
  { href: "/beitraege", label: "Beiträge & Kommentare" },
  { href: "/einstellungen", label: "Einstellungen" },
];

export function Nav() {
  return (
    <nav className="flex gap-4 border-b border-neutral-200 px-4 py-3 text-sm">
      {LINKS.map((l) => (
        <Link key={l.href} href={l.href} className="hover:underline">
          {l.label}
        </Link>
      ))}
    </nav>
  );
}
