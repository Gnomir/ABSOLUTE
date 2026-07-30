import React, { useState, useEffect } from 'react';
import { Project } from '../../../../shared/types';

export const Projects: React.FC = () => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Simulate API call to fetch projects
    setTimeout(() => {
      const mockProjects: Project[] = [
        {
          id: '1',
          name: 'Quantum Verifier',
          description: 'Post-quantum cryptography verification engine',
          status: 'active',
          owner: 'admin',
          createdAt: '2023-01-15T10:30:00Z',
          updatedAt: '2023-01-15T10:30:00Z',
          lastRun: '2023-01-15T10:25:00Z'
        },
        {
          id: '2',
          name: 'Linear Math Engine',
          description: 'Mathematical framework with O(√N) complexity',
          status: 'active',
          owner: 'admin',
          createdAt: '2023-01-12T14:45:00Z',
          updatedAt: '2023-01-12T14:45:00Z',
          lastRun: '2023-01-12T14:40:00Z'
        },
        {
          id: '3',
          name: 'Agent Coordinator',
          description: 'Multi-agent coordination system',
          status: 'maintenance',
          owner: 'admin',
          createdAt: '2023-01-10T09:20:00Z',
          updatedAt: '2023-01-10T09:20:00Z',
          lastRun: '2023-01-10T09:15:00Z'
        }
      ];
      setProjects(mockProjects);
      setLoading(false);
    }, 500);
  }, []);

  if (loading) {
    return <div>Loading projects...</div>;
  }

  return (
    <div className="projects-page">
      <h1>Project Management</h1>
      <div className="table-container">
        <table className="projects-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Name</th>
              <th>Description</th>
              <th>Status</th>
              <th>Owner</th>
              <th>Last Run</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {projects.map(project => (
              <tr key={project.id}>
                <td>{project.id}</td>
                <td>{project.name}</td>
                <td>{project.description}</td>
                <td>
                  <span className={`status-badge ${project.status}`}>
                    {project.status.charAt(0).toUpperCase() + project.status.slice(1)}
                  </span>
                </td>
                <td>{project.owner}</td>
                <td>{project.lastRun ? new Date(project.lastRun).toLocaleString() : 'N/A'}</td>
                <td>
                  <button>Edit</button>
                  <button>Run</button>
                  <button>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};