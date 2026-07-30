import React from 'react';

export const QuickStats: React.FC = () => {
  return (
    <div className="quick-stats">
      <div className="stat-card">
        <h3>Total Users</h3>
        <p>1,248</p>
      </div>
      <div className="stat-card">
        <h3>Active Projects</h3>
        <p>42</p>
      </div>
      <div className="stat-card">
        <h3>Running Agents</h3>
        <p>17</p>
      </div>
      <div className="stat-card">
        <h3>System Health</h3>
        <p>98%</p>
      </div>
    </div>
  );
};