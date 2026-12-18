import React from 'react';

interface LoadingStateProps {
  title?: string;
  description?: string;
}

export const LoadingState: React.FC<LoadingStateProps> = ({
  title = 'Loading analysis…',
  description = 'Preparing speech segments, visual observations, and contextual alignment.',
}) => (
  <div className="state-card" role="status" aria-live="polite">
    <div className="state-card__spinner" aria-hidden="true" />
    <h3 className="state-card__title">{title}</h3>
    <p className="state-card__desc">{description}</p>
  </div>
);
