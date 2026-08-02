import type { PageName } from "../App";

interface NavigationProps {
  currentPage: PageName;
  onNavigate: (page: PageName) => void;
}

const items: Array<{ page: PageName; label: string }> = [
  { page: "import", label: "Import" },
  { page: "review", label: "Review" },
  { page: "candidate", label: "Candidate Check" },
];

export function Navigation({ currentPage, onNavigate }: NavigationProps) {
  return (
    <nav className="tabs" aria-label="Primary">
      {items.map((item) => (
        <button
          className={item.page === currentPage ? "tab active" : "tab"}
          key={item.page}
          onClick={() => onNavigate(item.page)}
          type="button"
        >
          {item.label}
        </button>
      ))}
    </nav>
  );
}
