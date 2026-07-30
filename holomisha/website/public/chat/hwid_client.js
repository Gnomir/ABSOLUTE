// RealityForge HWID Client Library (Browser-Compatible Subset)
// Note: Full HWID generation requires native access, so browser version uses available identifiers

class RealityForgeHWIDClient {
    constructor() {
        this.browserFingerprint = this.generateBrowserFingerprint();
    }
    
    // Generate a fingerprint based on available browser information
    generateBrowserFingerprint() {
        const canvas = document.createElement('canvas');
        const ctx = canvas.getContext('2d');
        
        // Draw text to create a unique canvas fingerprint
        ctx.textBaseline = 'top';
        ctx.font = '14px Arial';
        ctx.fillText('RealityForge', 2, 2);
        
        const canvasData = canvas.toDataURL();
        
        // Get other browser properties
        const properties = [
            navigator.userAgent,
            navigator.language,
            screen.colorDepth,
            screen.pixelDepth,
            String(screen.width) + String(screen.height),
            String(screen.availWidth) + String(screen.availHeight),
            navigator.platform,
            navigator.vendor,
            navigator.hardwareConcurrency,
            navigator.deviceMemory || 'unknown',
            canvasData // Canvas fingerprint
        ].join('|');
        
        // Generate hash using simple algorithm (in real implementation, use crypto API)
        return this.simpleHash(properties);
    }
    
    // Simple hash function for browser compatibility
    simpleHash(str) {
        let hash = 0;
        for (let i = 0; i < str.length; i++) {
            const char = str.charCodeAt(i);
            hash = ((hash << 5) - hash) + char;
            hash |= 0; // Convert to 32bit integer
        }
        
        // Convert to hex and pad
        let hexHash = Math.abs(hash).toString(16).toUpperCase();
        while (hexHash.length < 8) {
            hexHash = '0' + hexHash;
        }
        
        return hexHash;
    }
    
    // Get the browser-based pseudo-HWID
    getPseudoHWID() {
        // Combine the browser fingerprint with a timestamp to make it more unique
        const timestamp = Date.now().toString();
        const combined = this.browserFingerprint + '|' + timestamp;
        
        // Generate a longer hash for the pseudo-HWID
        let longHash = '';
        for (let i = 0; i < combined.length; i += 8) {
            const chunk = combined.substr(i, 8);
            longHash += this.simpleHash(chunk);
        }
        
        // Return first 32 characters (similar to the Python version)
        return longHash.substring(0, 32);
    }
    
    // Register device with server
    async registerDevice() {
        try {
            const pseudoHWID = this.getPseudoHWID();
            
            const response = await fetch('/api/register-device', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    hwid: pseudoHWID,
                    userAgent: navigator.userAgent,
                    timestamp: Date.now()
                })
            });
            
            if (response.ok) {
                const result = await response.json();
                console.log('Device registered:', result);
                localStorage.setItem('RealityForge_HWID', pseudoHWID);
                return result;
            } else {
                throw new Error(`Registration failed: ${response.statusText}`);
            }
        } catch (error) {
            console.error('Error registering device:', error);
            throw error;
        }
    }
    
    // Check if device is registered
    isDeviceRegistered() {
        return localStorage.getItem('RealityForge_HWID') !== null;
    }
    
    // Get stored HWID
    getStoredHWID() {
        return localStorage.getItem('RealityForge_HWID');
    }
    
    // Verify device with server
    async verifyDevice() {
        try {
            if (!this.isDeviceRegistered()) {
                throw new Error('Device not registered');
            }
            
            const storedHWID = this.getStoredHWID();
            
            // In a real implementation, this would verify with the server
            // For now, we'll just confirm it exists
            console.log('Device verification passed for HWID:', storedHWID.substring(0, 8) + '...');
            
            return {
                verified: true,
                hwid: storedHWID,
                message: 'Device verification successful'
            };
        } catch (error) {
            console.error('Device verification failed:', error);
            throw error;
        }
    }
}

// Initialize HWID client when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    const hwidClient = new RealityForgeHWIDClient();
    
    // Add to global scope for other scripts to use
    window.RealityForgeHWIDClient = hwidClient;
    
    // Check device registration status
    if (!hwidClient.isDeviceRegistered()) {
        console.log('Device not registered. Please register for full access.');
        // Optionally prompt user to register
    } else {
        console.log('Device already registered with RealityForge security system.');
    }
});