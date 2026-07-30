import React, { useState, useEffect } from 'react';
import { Agent } from '../../../../shared/types';

export const Agents: React.FC = () => {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Simulate API call to fetch agents
    setTimeout(() => {
      const mockAgents: Agent[] = [
        {
          id: '1',
          name: 'QuantumVerifier',
          status: 'active',
          type: 'verifier',
          lastSeen: '2023-01-15T10:30:00Z',
          tasksCompleted: 1248,
          cpuUsage: 45,
          memoryUsage: 62
        },
        {
          id: '2',
          name: 'LinearMathAgent',
          status: 'active',
          type: 'processor',
          lastSeen: '2023-01-15T10:28:45Z',
          tasksCompleted: 987,
          cpuUsage: 32,
          memoryUsage: 58
        },
        {
          id: '3',
          name: 'SecurityAuditor',
          status: 'idle',
          type: 'auditor',
          lastSeen: '2023-01-15T10:25:30Z',
          tasksCompleted: 654,
          cpuUsage: 8,
          memoryUsage: 35
        },
        {
          id: '4',
          name: 'DataProcessor',
          status: 'maintenance',
          type: 'processor',
          lastSeen: '2023-01-15T09:45:15Z',
          tasksCompleted: 321,
          cpuUsage: 0,
          memoryUsage: 12
        }
      ];
      setAgents(mockAgents);
      setLoading(false);
    }, 500);
  }, []);

  if (loading) {
    return <div>Loading agents...</div>;
  }

  return (
    <div className="agents-page">
      <h1>Agent Management</h1>
      <div className="table-container">
        <table className="agents-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Name</th>
              <th>Type</th>
              <th>Status</th>
              <th>Last Seen</th>
              <th>Tasks Completed</th>
              <th>CPU %</th>
              <th>Memory %</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {agents.map(agent => (
              <tr key={agent.id}>
                <td>{agent.id}</td>
                <td>{agent.name}</td>
                <td>{agent.type}</td>
                <td>
                  <span className={`status-badge ${agent.status}`}>
                    {agent.status.charAt(0).toUpperCase() + agent.status.slice(1)}
                  </span>
                </td>
                <td>{new Date(agent.lastSeen).toLocaleString()}</td>
                <td>{agent.tasksCompleted.toLocaleString()}</td>
                <td>{agent.cpuUsage}%</td>
                <td>{agent.memoryUsage}%</td>
                <td>
                  <button>Edit</button>
                  <button>Restart</button>
                  <button>Terminate</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};