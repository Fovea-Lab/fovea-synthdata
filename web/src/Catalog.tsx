import { useRef } from "react";
import type { GeneratorSummary } from "./api";
import "./catalog.css";

interface CatalogProps {
  generators: GeneratorSummary[];
  query: string;
  onQueryChange: (value: string) => void;
}

function searchable(value: string) {
  return value.toLowerCase().replace(/[_-]+/g, " ").trim();
}

function CatalogCard({ generator }: { generator: GeneratorSummary }) {
  return (
    <li>
      <a
        className="catalog-card"
        href={`#/generators/${encodeURIComponent(generator.name)}`}
        aria-label={`Open ${generator.title}`}
      >
        {generator.thumbnail ? (
          <img
            className="catalog-card__image"
            src={generator.thumbnail}
            alt={generator.thumbnail_alt || `Sample output from ${generator.title}`}
            width="642"
            height="264"
          />
        ) : null}
        <div className="catalog-card__body">
          <h2>{generator.title}</h2>
          <p>{generator.description}</p>
          {generator.tags.length > 0 ? (
            <ul className="catalog-card__tags" aria-label="Topics">
              {generator.tags.slice(0, 3).map(tag => <li key={tag}>{tag}</li>)}
            </ul>
          ) : null}
        </div>
        <span className="catalog-card__action" aria-hidden="true">
          Open generator <span>→</span>
        </span>
      </a>
    </li>
  );
}

export default function Catalog({ generators, query, onQueryChange }: CatalogProps) {
  const searchInput = useRef<HTMLInputElement>(null);
  const terms = searchable(query).split(/\s+/).filter(Boolean);
  const matches = generators.filter(generator => {
    const text = searchable([generator.title, generator.name, generator.description, ...generator.tags].join(" "));
    return terms.every(term => text.includes(term));
  });

  function clearSearch() {
    onQueryChange("");
    searchInput.current?.focus();
  }

  return (
    <section className="catalog" aria-labelledby="catalog-title">
      <header className="catalog-intro">
        <h1 id="catalog-title">Generator catalog</h1>
        <p>Choose a generator to configure, preview, and create a labeled synthetic dataset.</p>
      </header>

      <div className="catalog-toolbar">
        <div role="search" aria-label="Generator catalog" className="catalog-search">
          <span className="catalog-search__icon" aria-hidden="true" />
          <input
            aria-label="Search generators"
            type="search"
            placeholder="Search generators by name or topic"
            ref={searchInput}
            value={query}
            onChange={event => onQueryChange(event.target.value)}
          />
          {query ? (
            <button type="button" onClick={clearSearch} aria-label="Clear search">Clear</button>
          ) : null}
        </div>
        <p className="catalog-count" role="status">
          {terms.length ? `${matches.length} of ${generators.length}` : generators.length}
          {" "}{generators.length === 1 ? "generator" : "generators"}
        </p>
      </div>

      {matches.length ? (
        <ul className="catalog-grid">
          {matches.map(generator => <CatalogCard generator={generator} key={generator.name} />)}
        </ul>
      ) : (
        <div className="catalog-empty">
          {terms.length ? (
            <>
              <h2>No matching generators</h2>
              <p>Try a different name or topic.</p>
              <button type="button" onClick={clearSearch}>Show all generators</button>
            </>
          ) : <h2>No generators are registered yet.</h2>}
        </div>
      )}
    </section>
  );
}
