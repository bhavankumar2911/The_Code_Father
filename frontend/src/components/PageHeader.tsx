export function PageHeader({ title, subtitle, children }: { title: string; subtitle?: string; children?: React.ReactNode }) {
  return (
    <header className="relative mb-5 overflow-hidden rounded-b-[2rem] bg-gradient-to-br from-espresso to-roast px-5 pb-6 pt-8 text-cream">
      <div className="pointer-events-none absolute -right-10 -top-10 h-40 w-40 rounded-full bg-terracotta/30 blur-2xl" />
      <div className="pointer-events-none absolute -bottom-12 left-10 h-32 w-32 rounded-full bg-honey/20 blur-2xl" />
      <div className="relative animate-fade-up">
        <p className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.2em] text-honey">
          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-honey text-[10px] text-roast">M</span>
          Café Morgenrot
        </p>
        <h1 className="mt-2 font-display text-[2rem] font-semibold leading-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-cream/70">{subtitle}</p>}
        {children}
      </div>
    </header>
  );
}
