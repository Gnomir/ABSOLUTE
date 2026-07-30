import React, { useState, useEffect } from 'react';

interface SecurityTest {
  id: string;
  name: string;
  status: 'passed' | 'failed' | 'pending';
  lastRun: string;
  details: string;
}

interface AccessControlRule {
  id: string;
  name: string;
  type: string;
  target: string;
  enabled: boolean;
  createdAt: string;
}

export const Security: React.FC = () => {
  const [securityTests, setSecurityTests] = useState<SecurityTest[]>([]);
  const [accessRules, setAccessRules] = useState<AccessControlRule[]>([]);
  const [newRule, setNewRule] = useState({
    name: '',
    type: 'whitelist',
    target: ''
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadSecurityData();
  }, []);

  const loadSecurityData = async () => {
    try {
      // Load security compliance tests
      const testsResponse = await fetch('/api/security/compliance-tests');
      if (testsResponse.ok) {
        const testsData = await testsResponse.json();
        setSecurityTests(testsData.tests);
      }

      // Load access control rules
      const rulesResponse = await fetch('/api/security/access-control');
      if (rulesResponse.ok) {
        const rulesData = await rulesResponse.json();
        setAccessRules(rulesData.rules);
      }
    } catch (error) {
      console.error('Error loading security data:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleAddRule = async (e: React.FormEvent) => {
    e.preventDefault();
    
    try {
      const response = await fetch('/api/security/access-control', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(newRule)
      });
      
      if (response.ok) {
        const result = await response.json();
        // Add the new rule to the list
        setAccessRules([...accessRules, result.rule]);
        setNewRule({ name: '', type: 'whitelist', target: '' });
        alert('Access control rule added successfully!');
      } else {
        alert('Failed to add access control rule');
      }
    } catch (error) {
      console.error('Error adding rule:', error);
      alert('Error adding access control rule');
    }
  };

  if (loading) {
    return <div>Loading security data...</div>;
  }

  return (
    <div className="security-page">
      <h1>Security Operations Center</h1>
      
      <div className="security-tests">
        <h2>Compliance Tests</h2>
        <div className="tests-grid">
          {securityTests.map(test => (
            <div key={test.id} className={`test-card ${test.status}`}>
              <h3>{test.name}</h3>
              <p className={`status ${test.status}`}>{test.status.toUpperCase()}</p>
              <p className="last-run">Last run: {new Date(test.lastRun).toLocaleString()}</p>
              <p className="details">{test.details}</p>
            </div>
          ))}
        </div>
      </div>
      
      <div className="security-rules">
        <h2>Access Control Rules</h2>
        <form onSubmit={handleAddRule} className="rule-form">
          <div className="form-row">
            <div className="form-group">
              <label htmlFor="ruleName">Rule Name:</label>
              <input
                type="text"
                id="ruleName"
                value={newRule.name}
                onChange={(e) => setNewRule({...newRule, name: e.target.value})}
                required
              />
            </div>
            <div className="form-group">
              <label htmlFor="ruleType">Rule Type:</label>
              <select
                id="ruleType"
                value={newRule.type}
                onChange={(e) => setNewRule({...newRule, type: e.target.value})}
              >
                <option value="whitelist">Whitelist</option>
                <option value="blacklist">Blacklist</option>
                <option value="rate_limit">Rate Limit</option>
              </select>
            </div>
            <div className="form-group">
              <label htmlFor="ruleTarget">Target:</label>
              <input
                type="text"
                id="ruleTarget"
                value={newRule.target}
                onChange={(e) => setNewRule({...newRule, target: e.target.value})}
                placeholder="IP, endpoint, or user"
              />
            </div>
          </div>
          <button type="submit">Add Rule</button>
        </form>
        
        <div className="rules-list">
          <h3>Current Rules</h3>
          {accessRules.length > 0 ? (
            <table className="rules-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Type</th>
                  <th>Target</th>
                  <th>Status</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody>
                {accessRules.map(rule => (
                  <tr key={rule.id}>
                    <td>{rule.name}</td>
                    <td>{rule.type}</td>
                    <td>{rule.target}</td>
                    <td>
                      <span className={`status ${rule.enabled ? 'active' : 'inactive'}`}>
                        {rule.enabled ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td>{new Date(rule.createdAt).toLocaleDateString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p>No access control rules configured.</p>
          )}
        </div>
      </div>
    </div>
  );
};