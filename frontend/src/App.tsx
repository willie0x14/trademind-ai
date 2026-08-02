import { useState } from "react";

import { Navigation } from "./components/Navigation";
import { getStoredDevUserId, storeDevUserId } from "./lib/auth";
import { CandidatePage } from "./pages/CandidatePage";
import { ImportPage } from "./pages/ImportPage";
import { ReviewPage } from "./pages/ReviewPage";

export type PageName = "import" | "review" | "candidate";

export function App() {
  const [page, setPage] = useState<PageName>("import");
  const [savedUserId, setSavedUserId] = useState(getStoredDevUserId);
  const [userInput, setUserInput] = useState(savedUserId);
  const [reviewImportId, setReviewImportId] = useState<string | null>(null);

  function saveUserId() {
    storeDevUserId(userInput);
    setSavedUserId(userInput.trim());
  }

  function openReviewForImport(importId: string) {
    setReviewImportId(importId);
    setPage("review");
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <img src="/trademind-mark.svg" alt="" className="brand-mark" />
          <div>
            <h1>TradeMind AI</h1>
            <span>Development MVP</span>
          </div>
        </div>
        <label className="dev-user">
          <span>Development User</span>
          <input
            value={userInput}
            onChange={(event) => setUserInput(event.target.value)}
            placeholder="User UUID"
          />
        </label>
        <button className="button primary" onClick={saveUserId} type="button">
          Save
        </button>
      </header>

      <main className="workspace">
        <Navigation currentPage={page} onNavigate={setPage} />
        {!savedUserId ? (
          <section className="panel">
            <h2>Set Development User</h2>
            <p className="muted">
              Enter a local demo user UUID. The app sends it as the X-User-Id header.
            </p>
          </section>
        ) : null}
        {page === "import" ? (
          <ImportPage userId={savedUserId} onReviewImport={openReviewForImport} />
        ) : null}
        {page === "review" ? (
          <ReviewPage
            userId={savedUserId}
            importId={reviewImportId}
            onClearImportFilter={() => setReviewImportId(null)}
          />
        ) : null}
        {page === "candidate" ? <CandidatePage userId={savedUserId} /> : null}
      </main>
    </div>
  );
}
