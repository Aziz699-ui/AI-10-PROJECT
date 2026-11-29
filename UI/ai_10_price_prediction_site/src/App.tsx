import { useState } from "react";
import PredictPage from "./PredictPage";
import ManageDataPage from "./ManageDataPage";
import "./App.css";

type Page = "predict" | "manage";

function App() {
  const [page, setPage] = useState<Page>("predict");

  return (
      <div className="estate-app">
        <header className="site-header">
          <a
              className="wordmark"
              href="./"
              aria-label="Məkan — главная"
              onClick={(event) => {
                event.preventDefault();
                setPage("predict");
              }}
          >
            məkan<span>.</span>
          </a>

          <span className="header-caption">
                    Недвижимость в цифрах
                </span>

          <nav className="main-nav" aria-label="Разделы сайта">
            <button
                type="button"
                className={`nav-button ${page === "predict" ? "is-active" : ""}`}
                onClick={() => setPage("predict")}
            >
              Прогноз
            </button>
            <button
                type="button"
                className={`nav-button ${page === "manage" ? "is-active" : ""}`}
                onClick={() => setPage("manage")}
            >
              Управление данными
            </button>
          </nav>

          <span className="edition">AZ / 01</span>
        </header>

        {page === "predict" ? <PredictPage /> : <ManageDataPage />}

        <footer className="site-footer">
          <span>MƏKAN — PROPERTY INTELLIGENCE</span>
          <span>Азербайджан / AZN</span>
        </footer>
      </div>
  );
}

export default App;
