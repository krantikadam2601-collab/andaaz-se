import React, { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { Menu, X, Upload } from 'lucide-react';
import { BrandMark } from '../illustrations/Illustrations';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', end: true },
  { to: '/upload', label: 'Upload' },
  { to: '/studio', label: 'Context Studio' },
  { to: '/results', label: 'Results' },
];

export const Navbar: React.FC = () => {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className="navbar">
      <div className="container navbar__inner">
        <Link to="/" className="brand" onClick={() => setMenuOpen(false)}>
          <BrandMark className="brand__mark" />
          <span className="brand__text">
            <span className="brand__name">Andaaz Se</span>
            <span className="brand__sub">Context Beyond Words</span>
          </span>
        </Link>

        <nav className="nav-links" aria-label="Primary navigation">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `nav-link ${isActive ? 'nav-link--active' : ''}`}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="nav-actions">
          <Link to="/upload" className="btn btn--primary btn--sm">
            <Upload size={15} aria-hidden="true" />
            Upload video
          </Link>
        </div>

        <button
          type="button"
          className="nav-toggle"
          aria-expanded={menuOpen}
          aria-label={menuOpen ? 'Close menu' : 'Open menu'}
          onClick={() => setMenuOpen((prev) => !prev)}
        >
          {menuOpen ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
        </button>
      </div>

      {menuOpen && (
        <nav className="nav-mobile" aria-label="Mobile navigation">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setMenuOpen(false)}
              className={({ isActive }) => `nav-link ${isActive ? 'nav-link--active' : ''}`}
            >
              {item.label}
            </NavLink>
          ))}
          <Link
            to="/upload"
            className="btn btn--primary btn--md"
            style={{ marginTop: '0.5rem' }}
            onClick={() => setMenuOpen(false)}
          >
            <Upload size={16} aria-hidden="true" />
            Upload video
          </Link>
        </nav>
      )}
    </header>
  );
};
