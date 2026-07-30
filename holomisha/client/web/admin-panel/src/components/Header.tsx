import React from 'react';
import { useAuth } from '../contexts/AuthContext';

interface HeaderProps {
  toggleSidebar: () => void;
}

export const Header: React.FC<HeaderProps> = ({ toggleSidebar }) => {
  const { user, logout } = useAuth();

  return (
    <header className="header">
      <div className="header-left">
        <button className="menu-toggle" onClick={toggleSidebar}>
          â˜°
        </button>
        <h1>RealityForge Admin</h1>
      </div>
      <div className="header-right">
        <span>Welcome, {user?.username}</span>
        <button onClick={logout}>Logout</button>
      </div>
    </header>
  );
};