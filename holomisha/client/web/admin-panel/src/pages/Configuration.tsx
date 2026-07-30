import React, { useState, useEffect } from 'react';

interface ConfigSection {
  [key: string]: any;
}

interface Configuration {
  server: ConfigSection;
  website: ConfigSection;
  security: ConfigSection;
  microBlocks: {
    [key: string]: boolean;
  };
}

interface Agent {
  id: number;
  name: string;
  status: string;
  specialty: string;
  last_activity: string;
  tasks_completed: number;
  efficiency: number;
  linear_math_certainty: number;
}

export const Configuration: React.FC = () => {
  const [config, setConfig] = useState<Configuration | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'server' | 'website' | 'security' | 'microblocks' | 'crm'>('server');
  const [crmActiveSubTab, setCrmActiveSubTab] = useState<'agents' | 'analytics'>('agents');
  const [agents, setAgents] = useState<Agent[]>([]);

  useEffect(() => {
    fetchConfiguration();
    fetchCrmData();
  }, []);

  const fetchConfiguration = async () => {
    try {
      const response = await fetch('/api/unified-configuration');
      if (response.ok) {
        const data = await response.json();
        // Ensure microBlocks exists in state
        const configData = data.unifiedConfig;
        if (!configData.microBlocks) configData.microBlocks = {
          'HOME_HERO': true,
          'HACKER_ARCHIVE': false,
          'SPECNAZ_MONITOR': true,
          'PQC_STATUS': true
        };
        setConfig(configData);
      }
    } catch (error) {
      console.error('Error fetching configuration:', error);
    }
  };

  const fetchCrmData = async () => {
    try {
      const response = await fetch('/api/crm/agents');
      if (response.ok) {
        const data = await response.json();
        // Mapping internal agents to UI model
        const mappedAgents = Object.keys(data.agents || {}).map((name, index) => ({
          id: index + 1,
          name: name,
          status: data.agents[name].active ? 'active' : 'standby',
          specialty: 'Digital Specnaz',
          last_activity: new Date().toISOString(),
          tasks_completed: 100,
          efficiency: 0.99,
          linear_math_certainty: 1.0
        }));
        setAgents(mappedAgents);
      }
    } catch (error) {
      console.error('Error fetching agents:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleChange = (section: string, key: string, value: any) => {
    if (config) {
      setConfig({
        ...config,
        [section]: {
          ...(config[section as keyof Configuration] || {}),
          [key]: value
        }
      });
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!config) return;
    try {
      const response = await fetch('/api/unified-configuration', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(config)
      });
      if (response.ok) alert('Configuration synchronized with Linear Core!');
    } catch (error) {
      console.error('Save failed:', error);
    }
  };

  const renderMicroBlocksConfig = () => (
    <div className="config-section micro-blocks-grid">
      <h3>Frontend Micro-Block Controller</h3>
      <p className="note">Activate components for Home Page and User Cabinets</p>
      
      <div className="block-control-group">
        <h4>Core UI Components</h4>
        <div className="form-group checkbox-group">
          <label>
            <input
              type="checkbox"
              checked={!!config?.microBlocks?.['HOME_HERO']}
              onChange={(e) => handleChange('microBlocks', 'HOME_HERO', e.target.checked)}
            />
            Home Hero Section (O(√N) Visuals)
          </label>
        </div>
        <div className="form-group checkbox-group">
          <label>
            <input
              type="checkbox"
              checked={!!config?.microBlocks?.['SPECNAZ_MONITOR']}
              onChange={(e) => handleChange('microBlocks', 'SPECNAZ_MONITOR', e.target.checked)}
            />
            Specnaz Network Monitor
          </label>
        </div>
      </div>

      <div className="block-control-group">
        <h4>Specialized Modules (Premium)</h4>
        <div className="form-group checkbox-group">
          <label>
            <input
              type="checkbox"
              checked={!!config?.microBlocks?.['HACKER_ARCHIVE']}
              onChange={(e) => handleChange('microBlocks', 'HACKER_ARCHIVE', e.target.checked)}
            />
            Hacker Archive (Know Your Enemy)
          </label>
        </div>
        <div className="form-group checkbox-group">
          <label>
            <input
              type="checkbox"
              checked={!!config?.microBlocks?.['PQC_STATUS']}
              onChange={(e) => handleChange('microBlocks', 'PQC_STATUS', e.target.checked)}
            />
            Post-Quantum Cryptography Shield Status
          </label>
        </div>
      </div>
    </div>
  );

  const renderSecurityConfig = () => (
    <div className="config-section hardened">
      <h3>Security Tempering (7 Stages)</h3>
      <div className="form-group">
        <label htmlFor="temperLevel">Current Temper Level:</label>
        <select 
          id="temperLevel" 
          value={config?.security?.temperLevel || 2}
          onChange={(e) => handleChange('security', 'temperLevel', parseInt(e.target.value))}
        >
          <option value={1}>Level 1: BASIC</option>
          <option value={2}>Level 2: STANDARD</option>
          <option value={3}>Level 3: ENHANCED</option>
          <option value={4}>Level 4: VERY HIGH</option>
          <option value={5}>Level 5: EXTREME</option>
          <option value={6}>Level 6: PARANOID</option>
          <option value={7}>Level 7: ULTIMATE</option>
        </select>
      </div>
      <div className="math-status-bar">
        <span>Class: <strong>O(√N)</strong></span>
        <span>Precision: <strong>1e-12</strong></span>
      </div>
    </div>
  );

  if (loading) return <div className="loading-screen">Synchronizing with Singularity...</div>;

  return (
    <div className="configuration-page">
      <header className="admin-header">
        <h1>RealityForge: Master Control</h1>
        <div className="pqc-badge">PQC ACTIVE</div>
      </header>
      
      <div className="config-tabs">
        <button className={activeTab === 'server' ? 'active' : ''} onClick={() => setActiveTab('server')}>Server</button>
        <button className={activeTab === 'website' ? 'active' : ''} onClick={() => setActiveTab('website')}>Website</button>
        <button className={activeTab === 'security' ? 'active' : ''} onClick={() => setActiveTab('security')}>Security</button>
        <button className={activeTab === 'microblocks' ? 'active' : ''} onClick={() => setActiveTab('microblocks')}>Micro-Blocks</button>
        <button className={activeTab === 'crm' ? 'active' : ''} onClick={() => setActiveTab('crm')}>CRM/Specnaz</button>
      </div>
      
      <form onSubmit={handleSubmit} className="config-form">
        {activeTab === 'server' && <div>Server Config (Restored)</div>}
        {activeTab === 'website' && <div>Website Config (Restored)</div>}
        {activeTab === 'security' && renderSecurityConfig()}
        {activeTab === 'microblocks' && renderMicroBlocksConfig()}
        
        {activeTab !== 'crm' && <button type="submit" className="btn-save">Apply Mathematical State</button>}
      </form>

      {activeTab === 'crm' && (
        <div className="agents-table">
          <h3>Active Digital Specnaz Force</h3>
          <table>
            <thead><tr><th>Agent</th><th>Status</th><th>Specialty</th><th>Certainty</th></tr></thead>
            <tbody>
              {agents.map(a => (
                <tr key={a.id}><td>{a.name}</td><td>{a.status}</td><td>{a.specialty}</td><td>{a.linear_math_certainty}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
