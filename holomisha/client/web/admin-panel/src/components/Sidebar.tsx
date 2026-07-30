import React from 'react';
import { Link } from 'react-router-dom';

interface SidebarProps {
  isOpen: boolean;
}

export const Sidebar: React.FC<SidebarProps> = ({ isOpen }) => {
  return (
    <aside className={`sidebar ${isOpen ? 'open' : ''}`}>
      <nav>
        <ul>
          <li><Link to="/dashboard">Dashboard</Link></li>
          <li><Link to="/users">Users</Link></li>
          <li><Link to="/configuration">Configuration</Link></li>
          <li><Link to="/projects">Projects</Link></li>
          <li><Link to="/agents">Agents</Link></li>
          <li><Link to="/quantum-verification">Quantum Verification</Link></li>
          <li><Link to="/security">Security</Link></li>
          <li><Link to="/analytics">Analytics</Link></li>
        </ul>
      </nav>
    </aside>
  );
};