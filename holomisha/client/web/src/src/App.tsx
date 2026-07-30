import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Link, useLocation } from 'react-router-dom';
import { LinearMathematicsEngine } from './LinearMathematicsEngine';
import { QuantumVerifier } from './QuantumVerifier';
import { PQCSecurity } from './PQCSecurity';
import { Dashboard } from './Dashboard';
import { LoginForm } from './LoginForm';
import { SecureAPI } from './SecureAPI';

// Main App component
const AppContent: React.FC = () => {
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [user, setUser] = useState<any>(null);
  const [darkMode, setDarkMode] = useState(true);

  useEffect(() => {
    // Check if user is logged in from localStorage
    const userData = localStorage.getItem('currentUser');
    if (userData) {
      const parsedUser = JSON.parse(userData);
      setIsLoggedIn(true);
      setUser(parsedUser);
    }
  }, []);

  const handleLogin = (userData: any) => {
    setIsLoggedIn(true);
    setUser(userData);
    localStorage.setItem('currentUser', JSON.stringify(userData));
  };

  const handleLogout = () => {
    setIsLoggedIn(false);
    setUser(null);
    localStorage.removeItem('currentUser');
  };

  return (
    <div className={`app ${darkMode ? 'dark' : 'light'}`}>
      <header className="app-header">
        <nav className="navbar">
          <div className="logo-container">
            <h1>HOLOMISHA-Ψ</h1>
            <span className="subtitle">Quantum Proving System</span>
          </div>
          <ul className="nav-menu">
            {isLoggedIn && (
              <>
                <li><Link to="/dashboard">Dashboard</Link></li>
                <li><Link to="/quantum-verifier">Quantum Verifier</Link></li>
                <li><Link to="/linear-math">Linear Mathematics</Link></li>
                <li><Link to="/pqc-security">PQC Security</Link></li>
              </>
            )}
            <li>
              <button 
                className="theme-toggle" 
                onClick={() => setDarkMode(!darkMode)}
              >
                {darkMode ? '☀️ Light' : '🌙 Dark'}
              </button>
            </li>
            {isLoggedIn ? (
              <li>
                <button className="logout-btn" onClick={handleLogout}>
                  Logout ({user?.username})
                </button>
              </li>
            ) : (
              <li><Link to="/login">Login</Link></li>
            )}
          </ul>
        </nav>
      </header>

      <main className="app-main">
        <Routes>
          <Route path="/" element={<Home isLoggedIn={isLoggedIn} />} />
          <Route path="/login" element={<LoginForm onLogin={handleLogin} />} />
          <Route path="/dashboard" element={isLoggedIn ? <Dashboard /> : <NavigateToLogin />} />
          <Route path="/quantum-verifier" element={isLoggedIn ? <QuantumVerifier /> : <NavigateToLogin />} />
          <Route path="/linear-math" element={isLoggedIn ? <LinearMathematicsEngine /> : <NavigateToLogin />} />
          <Route path="/pqc-security" element={isLoggedIn ? <PQCSecurity /> : <NavigateToLogin />} />
        </Routes>
      </main>

      <footer className="app-footer">
        <p>HOLOMISHA-Ψ Quantum Proving System • Deterministic Verification • O(√N) Complexity</p>
        <p>© {new Date().getFullYear()} • Post-Quantum Cryptography FIPS 203/204/205 Compliant</p>
      </footer>
    </div>
  );
};

// Navigation helper component
const NavigateToLogin: React.FC = () => {
  useEffect(() => {
    window.location.href = '/login';
  }, []);
  return <div>Redirecting to login...</div>;
};

// Home component
const Home: React.FC<{ isLoggedIn: boolean }> = ({ isLoggedIn }) => {
  return (
    <div className="home-page">
      <section className="hero-section">
        <h2>Revolutionary Quantum Proving System</h2>
        <p>
          HOLOMISHA-Ψ delivers deterministic verification with mathematical certainty through Linear Mathematics O(√N) complexity.
          Our system replaces probabilistic quantum approaches with provable security guarantees.
        </p>
        {!isLoggedIn && (
          <Link to="/login" className="cta-button">
            Access Secure Platform
          </Link>
        )}
      </section>

      <section className="features-grid">
        <div className="feature-card">
          <h3>Linear Mathematics</h3>
          <p>O(√N) complexity instead of exponential O(2^N) - achieving deterministic verification in nanosecond timeframes</p>
        </div>
        <div className="feature-card">
          <h3>Quantum Verification</h3>
          <p>Deterministic quantum state verification with mathematical certainty, not probabilistic outcomes</p>
        </div>
        <div className="feature-card">
          <h3>Post-Quantum Security</h3>
          <p>NIST PQC FIPS 203/204/205 compliant cryptography protecting against both classical and quantum attacks</p>
        </div>
        <div className="feature-card">
          <h3>Formal Verification</h3>
          <p>Mathematical proof of system properties ensuring zero-state integrity and logical invariance</p>
        </div>
      </section>
    </div>
  );
};

// Main App wrapper with Router
const App: React.FC = () => {
  return (
    <Router>
      <AppContent />
    </Router>
  );
};

export default App;