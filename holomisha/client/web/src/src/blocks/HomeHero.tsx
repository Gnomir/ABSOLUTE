import React from 'react';

/**
 * Home Hero Micro-Block
 * The main entrance to RealityForge.
 */
export const HomeHero: React.FC = () => {
  return (
    <div className="micro-block home-hero">
      <h1 className="glitch-text">HOLOMISHA-Ψ REALITYFORGE</h1>
      <p className="subtitle">Mathematical Singularity in Infrastructure Defense</p>
      <div className="hero-stats">
        <span>Complexity: O(√N)</span>
        <span>Precision: 10^-12</span>
      </div>
      <button className="btn-primary">Initiate Hardening</button>
    </div>
  );
};

export default HomeHero;
