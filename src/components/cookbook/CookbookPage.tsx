import React from 'react';
import { Bookmark, BookmarkCheck, Clock, Users } from 'lucide-react';
import { Recipe } from '../../types';
import { RecipeSketch } from '../illustrations/Illustrations';

interface CookbookPageProps {
  recipe: Recipe;
  pageNumber: number;
  totalPages: number;
  isSaved: boolean;
  onToggleSave: (id: string) => void;
}

export const CookbookPage: React.FC<CookbookPageProps> = ({
  recipe,
  pageNumber,
  totalPages,
  isSaved,
  onToggleSave,
}) => (
  <div className="cookbook-spread animate-page-turn" key={recipe.id}>
    {/* Left page: title, sketch, ingredients */}
    <div className="cookbook-page cookbook-page--left">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
        <span className="eyebrow" style={{ fontSize: '0.65rem' }}>
          {recipe.region}
        </span>
        <span className="mono-time" style={{ color: 'var(--umber)' }}>
          p. {pageNumber} / {totalPages}
        </span>
      </div>

      <div>
        <h3 style={{ fontSize: '1.65rem', color: 'var(--chocolate)' }}>{recipe.title}</h3>
        <p className="editorial-note">{recipe.subtitle}</p>
      </div>

      <div style={{ borderRadius: '8px', overflow: 'hidden', border: '1.5px solid var(--border-ink)' }}>
        <RecipeSketch variant={recipe.sketch} />
      </div>

      <div style={{ display: 'flex', gap: '1rem', fontSize: '0.82rem', color: 'var(--cocoa)' }}>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}>
          <Clock size={14} aria-hidden="true" />
          {recipe.prepTime}
        </span>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}>
          <Users size={14} aria-hidden="true" />
          {recipe.yield}
        </span>
      </div>

      <div>
        <h4
          style={{
            fontFamily: 'var(--font-sans)',
            fontSize: '0.7rem',
            fontWeight: 700,
            letterSpacing: '0.12em',
            textTransform: 'uppercase',
            color: 'var(--umber)',
            marginBottom: '0.45rem',
          }}
        >
          Ingredients
        </h4>
        <ul className="cookbook-ingredients">
          {recipe.ingredients.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </div>
    </div>

    {/* Right page: method, context note, save toggle */}
    <div className="cookbook-page">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
        <span className="modality-tag modality-tag--visual">Kitchen Notes</span>
        <button
          type="button"
          className={`btn btn--sm ${isSaved ? 'btn--primary' : 'btn--secondary'}`}
          onClick={() => onToggleSave(recipe.id)}
          aria-pressed={isSaved}
        >
          {isSaved ? (
            <>
              <BookmarkCheck size={14} aria-hidden="true" />
              Saved
            </>
          ) : (
            <>
              <Bookmark size={14} aria-hidden="true" />
              Save recipe
            </>
          )}
        </button>
      </div>

      <div>
        <h4
          style={{
            fontFamily: 'var(--font-sans)',
            fontSize: '0.7rem',
            fontWeight: 700,
            letterSpacing: '0.12em',
            textTransform: 'uppercase',
            color: 'var(--umber)',
            marginBottom: '0.5rem',
          }}
        >
          Method
        </h4>
        <ol className="cookbook-steps">
          {recipe.steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
      </div>

      <div
        style={{
          marginTop: 'auto',
          background: 'var(--inferred-bg)',
          border: '1.5px solid rgba(35, 22, 16, 0.2)',
          borderLeft: '4px solid var(--saffron)',
          borderRadius: '0 6px 6px 0',
          padding: '0.75rem 0.9rem',
          fontSize: '0.84rem',
        }}
      >
        <div
          style={{
            fontSize: '0.64rem',
            fontWeight: 700,
            letterSpacing: '0.12em',
            textTransform: 'uppercase',
            color: 'var(--umber)',
            marginBottom: '0.2rem',
          }}
        >
          Andaaz Se Context Note
        </div>
        <p style={{ color: 'var(--chocolate)', fontStyle: 'italic', fontFamily: 'var(--font-display)' }}>
          {recipe.contextNote}
        </p>
      </div>
    </div>
  </div>
);
