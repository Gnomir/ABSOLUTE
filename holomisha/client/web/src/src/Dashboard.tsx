import React, { useState, useEffect } from 'react';
import './styles.css';

// Import Micro-Blocks (Micro-files architecture)
import { HackerArchive } from './blocks/HackerArchive';
import { HomeHero } from './blocks/HomeHero';

interface AgentStatus {
  name: string;
  group: string;
  status: 'ACTIVE' | 'STANDBY' | 'MISSION';
  efficiency: number;
}

export const Dashboard: React.FC<{ tier: string, activeFeatures: string[] }> = ({ tier, activeFeatures }) => {
  const [agents, setAgents] = useState<AgentStatus[]>([]);

  useEffect(() => {
    const initialAgents: AgentStatus[] = [
      { name: 'SCOUT', group: 'Intelligence', status: 'ACTIVE', efficiency: 0.99 },
      { name: 'SENTINEL', group: 'Defense', status: 'ACTIVE', efficiency: 1.0 },
      { name: 'JUDGE', group: 'Oversight', status: 'STANDBY', efficiency: 1.0 },
      { name: 'EXORCIST', group: 'Cleanup', status: 'STANDBY', efficiency: 0.98 }
    ];
    setAgents(initialAgents);
  }, []);

  return (
    <div className="rf-dashboard">
      <header className="rf-header">
        <h1>RealityForge Professional Cabinet</h1>
        <div className="status-badge">TIER: {tier} | STATUS: SINGULARITY</div>
      </header>

      {/* Logic: Only render Hero if explicitly active or for new users */}
      {activeFeatures.includes('HOME_VIEW') && <HomeHero />}

      <section className="metrics-grid">
        <div className="metric-card">
          <h3>Complexity</h3>
          <div className="value">O(√N)</div>
        </div>
        <div className="metric-card">
          <h3>Precision</h3>
          <div className="value">1e-12</div>
        </div>
      </section>

      {/* Dynamic Feature Blocks */}
      <div className="dynamic-blocks-container">
        {activeFeatures.includes('KNOW_YOUR_ENEMY') && <HackerArchive />}
        
        {/* Placeholder for other micro-blocks like AgentCommand, PQCShield etc. */}
      </div>

      <section className="agent-network">
        <h2>Digital Specnaz Network</h2>
        <div className="agent-list">
          {agents.map(agent => (
            <div key={agent.name} className={`agent-item ${agent.status.toLowerCase()}`}>
              <span className="agent-name">{agent.name}</span>
              <span className="agent-eff">EFF: {(agent.efficiency * 100).toFixed(2)}%</span>
            </div>
          ))}
        </div>
      </section>

      <footer className="rf-footer">
        <p>© 2026 HOLOMISHA-Ψ RealityForge | Micro-Block Architecture V2</p>
      </footer>
    </div>
  );
};

export default Dashboard;
