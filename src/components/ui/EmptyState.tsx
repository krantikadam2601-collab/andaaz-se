import React from 'react';

interface EmptyStateProps {
  title: string;
  description: string;
  action?: React.ReactNode;
}

export const EmptyState: React.FC<EmptyStateProps> = ({ title, description, action }) => (
  <div className="state-card">
    <h3 className="state-card__title">{title}</h3>
    <p className="state-card__desc">{description}</p>
    {action}
  </div>
);
