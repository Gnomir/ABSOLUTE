import React, { useState, useEffect } from 'react';

interface IntegrationStatus {
  integration: {
    websiteServerConnected: boolean;
    unifiedConfigManagement: boolean;
    sharedUserManagement: boolean;
    consistentSecurity: boolean;
    realTimeSync: boolean;
  };
  connectionHealth: {
    latencyMs: number;
    reliability: number;
    bandwidth: string;
  };
  features: {
    unifiedLogging: boolean;
    crossPlatformNotifications: boolean;
    sharedCaching: boolean;
    commonAuthentication: boolean;
  };
  timestamp: string;
}

export const IntegrationDashboard: React.FC = () => {
  const [integrationStatus, setIntegrationStatus] = useState<IntegrationStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchIntegrationStatus();
  }, []);

  const fetchIntegrationStatus = async () => {
    try {
      const response = await fetch('/api/integration-status');
      if (response.ok) {
        const data = await response.json();
        setIntegrationStatus(data);
      } else {
        setError('Failed to fetch integration status');
      }
    } catch (err) {
      setError('Error fetching integration status');
      console.error('Error fetching integration status:', err);
    } finally {
      setLoading(false);
    }
  };

  const updateIntegrationSetting = async (settingName: string, value: any) => {
    try {
      const response = await fetch('/api/integration-settings', {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ [settingName]: value })
      });
      
      if (response.ok) {
        alert(`Integration setting ${settingName} updated successfully!`);
        // Refresh the status after update
        fetchIntegrationStatus();
      } else {
        alert('Failed to update integration setting');
      }
    } catch (err) {
      console.error('Error updating integration setting:', err);
      alert('Error updating integration setting');
    }
  };

  if (loading) {
    return <div>Loading integration status...</div>;
  }

  if (error) {
    return <div>Error: {error}</div>;
  }

  if (!integrationStatus) {
    return <div>No integration status data available</div>;
  }

  return (
    <div className="integration-dashboard">
      <h1>Integration Dashboard</h1>
      
      <div className="dashboard-section">
        <h2>System Integration Status</h2>
        <div className="status-grid">
          <div className={`status-card ${integrationStatus.integration.websiteServerConnected ? 'connected' : 'disconnected'}`}>
            <h3>Website-Server Connection</h3>
            <p className={`status ${integrationStatus.integration.websiteServerConnected ? 'ok' : 'error'}`}>
              {integrationStatus.integration.websiteServerConnected ? 'Connected' : 'Disconnected'}
            </p>
          </div>
          
          <div className={`status-card ${integrationStatus.integration.unifiedConfigManagement ? 'connected' : 'disconnected'}`}>
            <h3>Unified Config Management</h3>
            <p className={`status ${integrationStatus.integration.unifiedConfigManagement ? 'ok' : 'error'}`}>
              {integrationStatus.integration.unifiedConfigManagement ? 'Enabled' : 'Disabled'}
            </p>
          </div>
          
          <div className={`status-card ${integrationStatus.integration.sharedUserManagement ? 'connected' : 'disconnected'}`}>
            <h3>Shared User Management</h3>
            <p className={`status ${integrationStatus.integration.sharedUserManagement ? 'ok' : 'error'}`}>
              {integrationStatus.integration.sharedUserManagement ? 'Enabled' : 'Disabled'}
            </p>
          </div>
          
          <div className={`status-card ${integrationStatus.integration.consistentSecurity ? 'connected' : 'disconnected'}`}>
            <h3>Consistent Security</h3>
            <p className={`status ${integrationStatus.integration.consistentSecurity ? 'ok' : 'error'}`}>
              {integrationStatus.integration.consistentSecurity ? 'Enabled' : 'Disabled'}
            </p>
          </div>
        </div>
      </div>
      
      <div className="dashboard-section">
        <h2>Connection Health</h2>
        <div className="health-info">
          <div className="health-item">
            <label>Latency:</label>
            <span>{integrationStatus.connectionHealth.latencyMs} ms</span>
          </div>
          <div className="health-item">
            <label>Reliability:</label>
            <span>{integrationStatus.connectionHealth.reliability}%</span>
          </div>
          <div className="health-item">
            <label>Bandwidth:</label>
            <span>{integrationStatus.connectionHealth.bandwidth}</span>
          </div>
        </div>
      </div>
      
      <div className="dashboard-section">
        <h2>Shared Features</h2>
        <div className="features-grid">
          <div className={`feature-card ${integrationStatus.features.unifiedLogging ? 'enabled' : 'disabled'}`}>
            <h3>Unified Logging</h3>
            <p className={`status ${integrationStatus.features.unifiedLogging ? 'ok' : 'warning'}`}>
              {integrationStatus.features.unifiedLogging ? 'Active' : 'Inactive'}
            </p>
          </div>
          
          <div className={`feature-card ${integrationStatus.features.crossPlatformNotifications ? 'enabled' : 'disabled'}`}>
            <h3>Cross-Platform Notifications</h3>
            <p className={`status ${integrationStatus.features.crossPlatformNotifications ? 'ok' : 'warning'}`}>
              {integrationStatus.features.crossPlatformNotifications ? 'Active' : 'Inactive'}
            </p>
          </div>
          
          <div className={`feature-card ${integrationStatus.features.sharedCaching ? 'enabled' : 'disabled'}`}>
            <h3>Shared Caching</h3>
            <p className={`status ${integrationStatus.features.sharedCaching ? 'ok' : 'warning'}`}>
              {integrationStatus.features.sharedCaching ? 'Active' : 'Inactive'}
            </p>
          </div>
          
          <div className={`feature-card ${integrationStatus.features.commonAuthentication ? 'enabled' : 'disabled'}`}>
            <h3>Common Authentication</h3>
            <p className={`status ${integrationStatus.features.commonAuthentication ? 'ok' : 'warning'}`}>
              {integrationStatus.features.commonAuthentication ? 'Active' : 'Inactive'}
            </p>
          </div>
        </div>
      </div>
      
      <div className="dashboard-section">
        <h2>Integration Controls</h2>
        <div className="controls">
          <div className="control-group">
            <label htmlFor="realTimeSync">Enable Real-Time Sync:</label>
            <input
              type="checkbox"
              id="realTimeSync"
              checked={integrationStatus.integration.realTimeSync}
              onChange={(e) => updateIntegrationSetting('enableRealTimeSync', e.target.checked)}
            />
          </div>
        </div>
      </div>
    </div>
  );
};