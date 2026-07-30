// RealityForge Quantum Verification Web Application
// This file serves as the entry point for the webpack build

// Import the CLI module (WASM has been replaced by CLI approach)
// Note: The actual CLI module will be loaded via the script tag in index.html
// This is because CLI generates specific JavaScript bindings

console.log('RealityForge Quantum Verification Web Application Loaded');

// Initialize RealityForge engine when the CLI module is ready (WASM has been replaced by CLI approach)
document.addEventListener('DOMContentLoaded', function() {
    console.log('RealityForge Web App initialized');
    
    // The actual initialization happens in index.html
    // This is just a placeholder for additional client-side logic
});

// Export any functions that might be needed globally
export { initRealityForge, performVerification, transformVector };