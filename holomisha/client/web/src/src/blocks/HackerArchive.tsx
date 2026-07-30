import React from 'react';

/**
 * Hacker Archive Micro-Block (Know Your Enemy)
 * Displays identified attackers using 4D tracing.
 */
export const HackerArchive: React.FC = () => {
  const attackers = [
    { id: 'TR-99', origin: '192.x.x.x (Unknown VPN)', method: 'Quantum Brute-Force', status: 'ANNIHILATED' },
    { id: 'SH-01', origin: 'Distributed Botnet', method: 'Logic Breach Attempt', status: 'DECONSTRUCTED' }
  ];

  return (
    <div className="micro-block hacker-archive">
      <h3>Hacker Archive: Singularity Defense Log</h3>
      <table className="hacker-table">
        <thead>
          <tr>
            <th>Entity ID</th>
            <th>Origin (4D Trace)</th>
            <th>Attack Vector</th>
            <th>Final Status</th>
          </tr>
        </thead>
        <tbody>
          {attackers.map(a => (
            <tr key={a.id}>
              <td>{a.id}</td>
              <td>{a.origin}</td>
              <td>{a.method}</td>
              <td className="status-purged">{a.status}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="note">Managed by Agent INQUISITOR & ORACLE</p>
    </div>
  );
};

export default HackerArchive;
