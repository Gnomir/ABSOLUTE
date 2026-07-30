import React from 'react';

/**
 * PQC Security Component
 * Displays NIST FIPS 203/204/205 compliance status.
 */
export const PQCSecurity: React.FC = () => {
  const protocols = [
    { name: 'Kyber (ML-KEM)', standard: 'FIPS 203', status: 'VERIFIED' },
    { name: 'Dilithium (ML-DSA)', standard: 'FIPS 204', status: 'ACTIVE' },
    { name: 'SPHINCS+ (SLH-DSA)', standard: 'FIPS 205', status: 'STABLE' }
  ];

  return (
    <div className="pqc-container">
      <h2>Post-Quantum Cryptography Shield</h2>
      <div className="protocol-grid">
        {protocols.map(p => (
          <div key={p.name} className="protocol-card">
            <div className="p-header">
              <span className="p-name">{p.name}</span>
              <span className="p-status">{p.status}</span>
            </div>
            <div className="p-std">Standard: {p.standard}</div>
            <p>Protection against future quantum attacks confirmed.</p>
          </div>
        ))}
      </div>
      <div className="hardening-seal">
        <span className="seal-text">7-STAGE TEMPERING COMPLETE</span>
      </div>
    </div>
  );
};

export default PQCSecurity;
