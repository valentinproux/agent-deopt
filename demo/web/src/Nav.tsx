const PAGES = [
  { hash: "", label: "Live run" },
  { hash: "#review", label: "Review" },
];

export function Nav({ current }: { current: string }) {
  return (
    <nav className="name" aria-label="Demo pages">
      agent-deopt
      {PAGES.map(({ hash, label }) => (
        <a key={label} href={hash || "#"} aria-current={hash === current ? "page" : undefined}>
          {label}
        </a>
      ))}
    </nav>
  );
}
