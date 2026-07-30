import React, { useState } from 'react';

interface Metric {
  id: string;
  name: string;
  value: number;
  change: number;
  trend: 'up' | 'down';
}

interface LogEntry {
  id: string;
  timestamp: string;
  level: 'info' | 'warning' | 'error';
  message: string;
  source: string;
}

export const Analytics: React.FC = () => {
  const [metrics] = useState<Metric[]>([
    {
      id: '1',
      name: 'System Uptime',
      value: 99.9,
      change: 0.1,
      trend: 'up'
    },
    {
      id: '2',
      name: 'Avg. Response Time',
      value: 42,
      change: -5,
      trend: 'down'
    },
    {
      id: '3',
      name: 'Active Connections',
      value: 1248,
      change: 24,
      trend: 'up'
    },
    {
      id: '4',
      name: 'Security Score',
      value: 98.7,
      change: 0.3,
      trend: 'up'
    }
  ]);

  const [logs] = useState<LogEntry[]>([
    {
      id: '1',
      timestamp: '2023-01-15T10:30:15Z',
      level: 'info',
      message: 'System started successfully',
      source: 'core'
    },
    {
      id: '2',
      timestamp: '2023-01-15T10:28:45Z',
      level: 'info',
      message: 'New quantum verification task queued',
      source: 'quantum-engine'
    },
    {
      id: '3',
      timestamp: '2023-01-15T10:25:30Z',
      level: 'warning',
      message: 'High memory usage detected',
      source: 'monitoring'
    },
    {
      id: '4',
      timestamp: '2023-01-15T10:20:15Z',
      level: 'info',
      message: 'Security scan completed',
      source: 'security'
    }
  ]);

  return (
    <div className="analytics-page">
      <h1>Analytics & Reporting</h1>
      
      <div className="metrics-grid">
        {metrics.map(metric => (
          <div key={metric.id} className="metric-card">
            <h3>{metric.name}</h3>
            <div className="metric-value">{metric.value}{metric.name.includes('Time') ? 'ms' : '%'}</div>
            <div className={`metric-change ${metric.trend}`}>
              {metric.trend === 'up' ? '↑' : '↓'} {Math.abs(metric.change)}%
            </div>
          </div>
        ))}
      </div>
      
      <div className="logs-section">
        <h2>Recent Logs</h2>
        <div className="logs-table-container">
          <table className="logs-table">
            <thead>
              <tr>
                <th>Time</th>
                <th>Level</th>
                <th>Source</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              {logs.map(log => (
                <tr key={log.id} className={`log-${log.level}`}>
                  <td>{new Date(log.timestamp).toLocaleTimeString()}</td>
                  <td>
                    <span className={`log-level ${log.level}`}>
                      {log.level.toUpperCase()}
                    </span>
                  </td>
                  <td>{log.source}</td>
                  <td>{log.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};