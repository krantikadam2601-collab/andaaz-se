import React from 'react';
import { Link } from 'react-router-dom';
import { IS_MOCK_MODE } from '../../services/api';

export const Footer: React.FC = () => (
  <footer className="footer">
    <div className="container">
      <div className="footer__grid">
        <div>
          <p className="eyebrow eyebrow--light">Multimodal Context Platform</p>
          <h2 className="footer__title">Andaaz Se</h2>
          <p className="footer__copy">
            Some things are said. Some things are shown. Andaaz Se preserves verbatim speech
            alongside visual observations, separating what was heard, seen, and inferred.
          </p>
        </div>

        <div>
          <h3 className="footer__heading">Workspace</h3>
          <ul className="footer__list">
            <li><Link to="/">Overview</Link></li>
            <li><Link to="/upload">Video Upload</Link></li>
            <li><Link to="/studio">Context Studio</Link></li>
            <li><Link to="/results">Structured Results</Link></li>
          </ul>
        </div>

        <div>
          <h3 className="footer__heading">Pipeline Status</h3>
          <ul className="footer__list">
            <li>
              Mode:{' '}
              <strong style={{ color: '#F0DFB7' }}>
                {IS_MOCK_MODE ? 'Mock Demo Adapter' : 'Connected Backend'}
              </strong>
            </li>
            <li>Contract: Shared JSON v1</li>
            <li>First domain: Cooking instructions</li>
            <li>Architecture: Domain-independent</li>
          </ul>
        </div>
      </div>

      <div className="footer__bottom">
        <span>Andaaz Se — Context Beyond Words</span>
        <span>Built to keep original speech unchanged.</span>
      </div>
    </div>
  </footer>
);
