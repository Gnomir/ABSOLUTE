import React from 'react';

export const SystemStatus: React.FC = () => {
  return (
    <div className="system-status">
      <div className="status-item">
        <span className="status-label">Server Status:</span>
        <span className="status-value status-good">Operational</span>
      </div>
      <div className="status-item">
        <span className="status-label">Database:</span>
        <span className="status-value status-good">Connected</span>
      </div>
      <div className="status-item">
        <span className="status-label">API Gateway:</span>
        <span className="status-value status-good">Running</span>
      </div>
      <div className="status-item">
        <span className="status-label">Auth Service:</span>
        <span className="status-value status-warning">Degraded</span>
      </div>
      <div className="status-item">
        <span className="status-label">Quantum Engine:</span>
        <span className="status-value status-good">Active</span>
      </div>
    </div>
  );
};