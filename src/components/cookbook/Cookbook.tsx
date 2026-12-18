import React, { useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, X } from 'lucide-react';
import { COOKBOOK_RECIPES } from '../../data/recipes';
import { readSavedRecipeIds, writeSavedRecipeIds } from '../../utils/storage';
import { CookbookCoverEmblem } from '../illustrations/Illustrations';
import { CookbookPage } from './CookbookPage';

export const Cookbook: React.FC = () => {
  const [isOpen, setIsOpen] = useState(false);
  const [pageIdx, setPageIdx] = useState(0);
  const [filterSaved, setFilterSaved] = useState(false);
  const [savedIds, setSavedIds] = useState<string[]>(() => readSavedRecipeIds());

  useEffect(() => {
    writeSavedRecipeIds(savedIds);
  }, [savedIds]);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setIsOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen]);

  const visibleRecipes = filterSaved
    ? COOKBOOK_RECIPES.filter((r) => savedIds.includes(r.id))
    : COOKBOOK_RECIPES;

  const safeIdx = visibleRecipes.length > 0 ? Math.min(pageIdx, visibleRecipes.length - 1) : 0;
  const currentRecipe = visibleRecipes[safeIdx] ?? null;

  const handleToggleSave = (id: string) => {
    setSavedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  return (
    <>
      {/* Resting physical hardcover cookbook docked at bottom-right */}
      <div className="cookbook-dock">
        <button
          type="button"
          className="cookbook-closed animate-book-idle"
          onClick={() => setIsOpen(true)}
          aria-label={`Open Kitchen Cookbook (${savedIds.length} saved recipes)`}
          title="Open Kitchen Cookbook"
        >
          <span className="cookbook-closed__shadow" aria-hidden="true" />
          <span className="cookbook-closed__pages" aria-hidden="true" />
          <span className="cookbook-closed__cover">
            <span
              style={{
                fontSize: '0.54rem',
                letterSpacing: '0.16em',
                textTransform: 'uppercase',
                color: '#E2B55A',
                fontWeight: 700,
              }}
            >
              Andaaz Se
            </span>
            <CookbookCoverEmblem />
            <span className="cookbook-closed__title">Kitchen Cookbook</span>
          </span>
          <span className="cookbook-closed__ribbon" aria-hidden="true" />
          <span className="cookbook-closed__badge" aria-hidden="true">
            {savedIds.length}
          </span>
        </button>
      </div>

      {/* Opened hardcover spread modal */}
      {isOpen && (
        <div
          className="cookbook-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Andaaz Se Illustrated Cookbook"
          onClick={() => setIsOpen(false)}
        >
          <div className="cookbook-open" onClick={(e) => e.stopPropagation()}>
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: '0.75rem',
                padding: '0.15rem 0.4rem 0.65rem',
                color: 'var(--ivory)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
                <span style={{ fontFamily: 'var(--font-display)', fontSize: '1.15rem', color: '#F4E7CF' }}>
                  The Andaaz Se Cookbook
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setFilterSaved((prev) => !prev);
                    setPageIdx(0);
                  }}
                  style={{
                    fontSize: '0.72rem',
                    fontWeight: 700,
                    letterSpacing: '0.08em',
                    textTransform: 'uppercase',
                    padding: '0.28rem 0.65rem',
                    borderRadius: '999px',
                    border: '1px solid rgba(244, 231, 207, 0.35)',
                    background: filterSaved ? 'var(--terracotta)' : 'rgba(247, 242, 232, 0.1)',
                    color: 'var(--ivory)',
                  }}
                >
                  {filterSaved ? `Saved only (${savedIds.length})` : `All recipes (${COOKBOOK_RECIPES.length})`}
                </button>
              </div>

              <button
                type="button"
                className="player-btn"
                onClick={() => setIsOpen(false)}
                aria-label="Close cookbook"
              >
                <X size={18} aria-hidden="true" />
              </button>
            </div>

            {currentRecipe ? (
              <CookbookPage
                recipe={currentRecipe}
                pageNumber={safeIdx + 1}
                totalPages={visibleRecipes.length}
                isSaved={savedIds.includes(currentRecipe.id)}
                onToggleSave={handleToggleSave}
              />
            ) : (
              <div
                style={{
                  background: 'var(--ivory)',
                  borderRadius: '8px',
                  padding: '3rem 1.5rem',
                  textAlign: 'center',
                  color: 'var(--cocoa)',
                }}
              >
                <h3 style={{ fontSize: '1.35rem', marginBottom: '0.5rem' }}>No saved recipes yet</h3>
                <p style={{ marginBottom: '1rem' }}>
                  Switch back to all recipes and bookmark the ones you want to keep on hand.
                </p>
                <button
                  type="button"
                  className="btn btn--primary btn--sm"
                  onClick={() => setFilterSaved(false)}
                >
                  Browse all recipes
                </button>
              </div>
            )}

            <div className="cookbook-footer">
              <button
                type="button"
                className="btn btn--inverse btn--sm"
                disabled={safeIdx <= 0 || visibleRecipes.length === 0}
                onClick={() => setPageIdx((prev) => Math.max(0, prev - 1))}
              >
                <ChevronLeft size={16} aria-hidden="true" />
                Previous page
              </button>

              <span style={{ color: '#E2D3BE' }}>
                Saved recipes persist locally in your browser ({savedIds.length} saved)
              </span>

              <button
                type="button"
                className="btn btn--inverse btn--sm"
                disabled={safeIdx >= visibleRecipes.length - 1 || visibleRecipes.length === 0}
                onClick={() =>
                  setPageIdx((prev) => Math.min(visibleRecipes.length - 1, prev + 1))
                }
              >
                Next page
                <ChevronRight size={16} aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
