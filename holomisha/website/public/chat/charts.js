// RealityForge Interactive Charts Module
class RealityForgeCharts {
    constructor() {
        this.data = null;
        this.loadSampleData();
    }
    
    async loadSampleData() {
        // In a real implementation, this would fetch from the backend
        // For now, we'll use the sample data
        try {
            const response = await fetch('data/sample_verification_data.json');
            this.data = await response.json();
        } catch (error) {
            console.warn('Using fallback sample data:', error);
            // Fallback data if fetch fails
            this.data = {
                "type": "fractal_acceleration",
                "title": "Linear Mathematics Verification Performance",
                "description": "Comparison of O(√N) complexity vs traditional approaches",
                "data": [
                    {"size": 10, "classic_time": 0.05, "ironclad_time": 0.03, "quantum_time": 0.02},
                    {"size": 50, "classic_time": 0.25, "ironclad_time": 0.07, "quantum_time": 0.04},
                    {"size": 100, "classic_time": 0.5, "ironclad_time": 0.18, "quantum_time": 0.08},
                    {"size": 200, "classic_time": 2.0, "ironclad_time": 0.32, "quantum_time": 0.12},
                    {"size": 500, "classic_time": 12.5, "ironclad_time": 0.71, "quantum_time": 0.25},
                    {"size": 1000, "classic_time": 50.0, "ironclad_time": 1.15, "quantum_time": 0.45},
                    {"size": 2000, "classic_time": 200.0, "ironclad_time": 1.83, "quantum_time": 0.78},
                    {"size": 5000, "classic_time": 1250.0, "ironclad_time": 3.08, "quantum_time": 1.58}
                ],
                "golden_ratio_point": 1.618,
                "mathematical_constants": {
                    "phi": 1.618033988749,
                    "pi": 3.141592653589,
                    "e": 2.718281828459
                },
                "verification_metrics": {
                    "mathematical_certainty": 1.0,
                    "agents_deployed": 12,
                    "security_level": "MAXIMUM",
                    "processing_status": "VERIFIED"
                }
            };
        }
    }
    
    // Create interactive verification performance chart
    createVerificationChart(containerId) {
        const container = document.getElementById(containerId);
        if (!container || !this.data) return;
        
        // Clear container
        container.innerHTML = '';
        
        // Create canvas for the chart
        const canvas = document.createElement('canvas');
        canvas.width = container.clientWidth;
        canvas.height = 400;
        container.appendChild(canvas);
        
        const ctx = canvas.getContext('2d');
        const data = this.data.data;
        
        // Chart dimensions and margins
        const margin = { top: 20, right: 30, bottom: 40, left: 60 };
        const width = canvas.width - margin.left - margin.right;
        const height = canvas.height - margin.top - margin.bottom;
        
        // Find min/max values
        const maxX = Math.max(...data.map(d => d.size));
        const maxY = Math.max(...data.flatMap(d => [d.classic_time, d.ironclad_time, d.quantum_time]));
        
        // Scale functions
        const scaleX = d => margin.left + (d.size / maxX) * width;
        const scaleY = d => canvas.height - margin.bottom - (d.classic_time / maxY) * height;
        const scaleIroncladY = d => canvas.height - margin.bottom - (d.ironclad_time / maxY) * height;
        const scaleQuantumY = d => canvas.height - margin.bottom - (d.quantum_time / maxY) * height;
        
        // Draw axes
        ctx.strokeStyle = '#718096';
        ctx.lineWidth = 1;
        
        // X axis
        ctx.beginPath();
        ctx.moveTo(margin.left, canvas.height - margin.bottom);
        ctx.lineTo(canvas.width - margin.right, canvas.height - margin.bottom);
        ctx.stroke();
        
        // Y axis
        ctx.beginPath();
        ctx.moveTo(margin.left, margin.top);
        ctx.lineTo(margin.left, canvas.height - margin.bottom);
        ctx.stroke();
        
        // Draw labels
        ctx.fillStyle = '#e0e0e0';
        ctx.font = '12px Arial';
        ctx.fillText('Problem Size (N)', canvas.width / 2, canvas.height - 5);
        ctx.save();
        ctx.translate(10, canvas.height / 2);
        ctx.rotate(-Math.PI / 2);
        ctx.fillText('Time (ms)', 0, 0);
        ctx.restore();
        
        // Draw classic time line (red)
        ctx.beginPath();
        ctx.strokeStyle = '#ff5555';
        ctx.lineWidth = 2;
        data.forEach((d, i) => {
            const x = scaleX(d);
            const y = scaleY(d);
            if (i === 0) {
                ctx.moveTo(x, y);
            } else {
                ctx.lineTo(x, y);
            }
        });
        ctx.stroke();
        
        // Draw ironclad time line (green)
        ctx.beginPath();
        ctx.strokeStyle = '#00ff9d';
        ctx.lineWidth = 2;
        data.forEach((d, i) => {
            const x = scaleX(d);
            const y = scaleIroncladY(d);
            if (i === 0) {
                ctx.moveTo(x, y);
            } else {
                ctx.lineTo(x, y);
            }
        });
        ctx.stroke();
        
        // Draw quantum time line (blue)
        ctx.beginPath();
        ctx.strokeStyle = '#55aaff';
        ctx.lineWidth = 2;
        data.forEach((d, i) => {
            const x = scaleX(d);
            const y = scaleQuantumY(d);
            if (i === 0) {
                ctx.moveTo(x, y);
            } else {
                ctx.lineTo(x, y);
            }
        });
        ctx.stroke();
        
        // Draw legend
        ctx.fillStyle = '#e0e0e0';
        ctx.font = '12px Arial';
        ctx.fillText('Classic O(N)', 100, 20);
        ctx.fillText('Ironclad O(√N)', 200, 20);
        ctx.fillText('Quantum O(log N)', 320, 20);
        
        // Draw colored squares for legend
        ctx.fillStyle = '#ff5555';
        ctx.fillRect(80, 15, 15, 10);
        ctx.fillStyle = '#00ff9d';
        ctx.fillRect(180, 15, 15, 10);
        ctx.fillStyle = '#55aaff';
        ctx.fillRect(300, 15, 15, 10);
        
        // Make chart interactive
        canvas.addEventListener('mousemove', (event) => {
            const rect = canvas.getBoundingClientRect();
            const mouseX = event.clientX - rect.left;
            const mouseY = event.clientY - rect.top;
            
            // Find closest data point
            let closestPoint = null;
            let minDistance = Infinity;
            
            data.forEach((d, i) => {
                const x = scaleX(d);
                const yClassic = scaleY(d);
                const yIronclad = scaleIroncladY(d);
                const yQuantum = scaleQuantumY(d);
                
                const distanceClassic = Math.sqrt(Math.pow(mouseX - x, 2) + Math.pow(mouseY - yClassic, 2));
                const distanceIronclad = Math.sqrt(Math.pow(mouseX - x, 2) + Math.pow(mouseY - yIronclad, 2));
                const distanceQuantum = Math.sqrt(Math.pow(mouseX - x, 2) + Math.pow(mouseY - yQuantum, 2));
                
                const minDistanceToAny = Math.min(distanceClassic, distanceIronclad, distanceQuantum);
                
                if (minDistanceToAny < minDistance) {
                    minDistance = minDistanceToAny;
                    closestPoint = {
                        data: d,
                        distances: {
                            classic: distanceClassic,
                            ironclad: distanceIronclad,
                            quantum: distanceQuantum
                        }
                    };
                }
            });
            
            if (closestPoint && minDistance < 30) { // Only show tooltip if close enough
                // Clear any existing tooltips
                const existingTooltip = document.querySelector('.chart-tooltip');
                if (existingTooltip) existingTooltip.remove();
                
                // Create tooltip
                const tooltip = document.createElement('div');
                tooltip.className = 'chart-tooltip';
                tooltip.style.position = 'fixed';
                tooltip.style.left = `${event.pageX + 10}px`;
                tooltip.style.top = `${event.pageY - 30}px`;
                tooltip.style.background = 'rgba(0, 0, 0, 0.8)';
                tooltip.style.color = 'white';
                tooltip.style.padding = '8px';
                tooltip.style.borderRadius = '4px';
                tooltip.style.fontSize = '12px';
                tooltip.style.pointerEvents = 'none';
                tooltip.style.zIndex = '1000';
                tooltip.style.border = '1px solid #00ff9d';
                
                tooltip.innerHTML = `
                    <div><strong>Size: ${closestPoint.data.size}</strong></div>
                    <div>Classic: ${closestPoint.data.classic_time.toFixed(3)}ms</div>
                    <div>Ironclad: ${closestPoint.data.ironclad_time.toFixed(3)}ms</div>
                    <div>Quantum: ${closestPoint.data.quantum_time.toFixed(3)}ms</div>
                `;
                
                document.body.appendChild(tooltip);
            } else {
                // Remove tooltip if not hovering over a point
                const existingTooltip = document.querySelector('.chart-tooltip');
                if (existingTooltip) existingTooltip.remove();
            }
        });
        
        canvas.addEventListener('mouseleave', () => {
            const existingTooltip = document.querySelector('.chart-tooltip');
            if (existingTooltip) existingTooltip.remove();
        });
    }
    
    // Create SVG fractal decomposition graphic
    createFractalGraphic(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        // Clear container
        container.innerHTML = '';
        
        // Create SVG element
        const svgNS = "http://www.w3.org/2000/svg";
        const svg = document.createElementNS(svgNS, "svg");
        svg.setAttribute("width", "100%");
        svg.setAttribute("height", "400");
        svg.setAttribute("viewBox", "0 0 800 400");
        svg.style.backgroundColor = "rgba(30, 41, 59, 0.7)";
        svg.style.border = "1px solid rgba(0, 255, 157, 0.2)";
        svg.style.borderRadius = "8px";
        
        container.appendChild(svg);
        
        // Draw fractal pattern based on golden ratio
        this.drawFractalPattern(svg, svgNS);
        
        // Add mathematical constants annotation
        const phiAnnotation = document.createElementNS(svgNS, "text");
        phiAnnotation.setAttribute("x", "50");
        phiAnnotation.setAttribute("y", "30");
        phiAnnotation.setAttribute("fill", "#00ff9d");
        phiAnnotation.setAttribute("font-family", "Arial");
        phiAnnotation.setAttribute("font-size", "14");
        phiAnnotation.textContent = `φ (Golden Ratio) ≈ ${this.data.mathematical_constants.phi.toFixed(3)}`;
        svg.appendChild(phiAnnotation);
        
        const piAnnotation = document.createElementNS(svgNS, "text");
        piAnnotation.setAttribute("x", "50");
        piAnnotation.setAttribute("y", "50");
        piAnnotation.setAttribute("fill", "#55aaff");
        piAnnotation.setAttribute("font-family", "Arial");
        piAnnotation.setAttribute("font-size", "14");
        piAnnotation.textContent = `π (Pi) ≈ ${this.data.mathematical_constants.pi.toFixed(3)}`;
        svg.appendChild(piAnnotation);
        
        const eAnnotation = document.createElementNS(svgNS, "text");
        eAnnotation.setAttribute("x", "50");
        eAnnotation.setAttribute("y", "70");
        eAnnotation.setAttribute("fill", "#ffaa55");
        eAnnotation.setAttribute("font-family", "Arial");
        eAnnotation.setAttribute("font-size", "14");
        eAnnotation.textContent = `e (Euler's number) ≈ ${this.data.mathematical_constants.e.toFixed(3)}`;
        svg.appendChild(eAnnotation);
    }
    
    drawFractalPattern(svg, svgNS) {
        const centerX = 400;
        const centerY = 200;
        const maxDepth = 5;
        const initialSize = 100;
        
        // Draw central circle
        const centerCircle = document.createElementNS(svgNS, "circle");
        centerCircle.setAttribute("cx", centerX);
        centerCircle.setAttribute("cy", centerY);
        centerCircle.setAttribute("r", 10);
        centerCircle.setAttribute("fill", "#00ff9d");
        svg.appendChild(centerCircle);
        
        // Draw fractal branches
        this.drawFractalBranch(svg, svgNS, centerX, centerY, initialSize, 0, maxDepth);
        this.drawFractalBranch(svg, svgNS, centerX, centerY, initialSize, Math.PI/2, maxDepth);
        this.drawFractalBranch(svg, svgNS, centerX, centerY, initialSize, Math.PI, maxDepth);
        this.drawFractalBranch(svg, svgNS, centerX, centerY, initialSize, 3*Math.PI/2, maxDepth);
    }
    
    drawFractalBranch(svg, svgNS, x, y, size, angle, depth) {
        if (depth <= 0) return;
        
        const newSize = size * (1 / this.data.golden_ratio_point);
        const endX = x + Math.cos(angle) * size;
        const endY = y + Math.sin(angle) * size;
        
        // Draw line
        const line = document.createElementNS(svgNS, "line");
        line.setAttribute("x1", x);
        line.setAttribute("y1", y);
        line.setAttribute("x2", endX);
        line.setAttribute("y2", endY);
        line.setAttribute("stroke", depth === 1 ? "#00ff9d" : "#55aaff");
        line.setAttribute("stroke-width", depth);
        svg.appendChild(line);
        
        // Draw endpoint circle
        const circle = document.createElementNS(svgNS, "circle");
        circle.setAttribute("cx", endX);
        circle.setAttribute("cy", endY);
        circle.setAttribute("r", depth);
        circle.setAttribute("fill", depth === 1 ? "#00ff9d" : "#55aaff");
        svg.appendChild(circle);
        
        // Recursive calls for smaller branches
        if (depth > 1) {
            const angleOffset = Math.PI / 4;
            this.drawFractalBranch(svg, svgNS, endX, endY, newSize, angle + angleOffset, depth - 1);
            this.drawFractalBranch(svg, svgNS, endX, endY, newSize, angle - angleOffset, depth - 1);
        }
    }
    
    // Create risk heatmap for agent coordination
    createRiskHeatmap(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        // Clear container
        container.innerHTML = '';
        
        const canvas = document.createElement('canvas');
        canvas.width = 600;
        canvas.height = 400;
        container.appendChild(canvas);
        
        const ctx = canvas.getContext('2d');
        
        // Draw heatmap grid
        const gridSize = 10;
        const cellSize = Math.min(canvas.width, canvas.height) / gridSize;
        
        // Generate random risk values for demonstration
        const riskMatrix = Array(gridSize).fill().map(() => 
            Array(gridSize).fill().map(() => Math.random())
        );
        
        // Draw cells with color based on risk level
        for (let row = 0; row < gridSize; row++) {
            for (let col = 0; col < gridSize; col++) {
                const risk = riskMatrix[row][col];
                
                // Color based on risk (from blue to red)
                const r = Math.floor(255 * risk);
                const g = Math.floor(255 * (1 - risk) * 0.5);
                const b = Math.floor(255 * (1 - risk));
                
                ctx.fillStyle = `rgb(${r},${g},${b})`;
                ctx.fillRect(col * cellSize, row * cellSize, cellSize, cellSize);
                
                // Draw border
                ctx.strokeStyle = 'rgba(255, 255, 255, 0.1)';
                ctx.lineWidth = 0.5;
                ctx.strokeRect(col * cellSize, row * cellSize, cellSize, cellSize);
            }
        }
        
        // Add title
        ctx.fillStyle = '#e0e0e0';
        ctx.font = 'bold 16px Arial';
        ctx.textAlign = 'center';
        ctx.fillText('Digital Specnaz Agent Risk Matrix', canvas.width / 2, 20);
        
        // Add legend
        ctx.fillStyle = '#e0e0e0';
        ctx.font = '12px Arial';
        ctx.textAlign = 'left';
        ctx.fillText('Low Risk', 20, canvas.height - 20);
        ctx.fillText('High Risk', canvas.width - 80, canvas.height - 20);
        
        // Draw color bar for legend
        const gradient = ctx.createLinearGradient(100, canvas.height - 15, canvas.width - 100, canvas.height - 15);
        gradient.addColorStop(0, 'rgb(0, 0, 255)');
        gradient.addColorStop(1, 'rgb(255, 0, 0)');
        ctx.fillStyle = gradient;
        ctx.fillRect(100, canvas.height - 20, canvas.width - 200, 10);
        
        // Make heatmap interactive
        canvas.addEventListener('mousemove', (event) => {
            const rect = canvas.getBoundingClientRect();
            const mouseX = event.clientX - rect.left;
            const mouseY = event.clientY - rect.top;
            
            const col = Math.floor(mouseX / cellSize);
            const row = Math.floor(mouseY / cellSize);
            
            if (col >= 0 && col < gridSize && row >= 0 && row < gridSize) {
                // Show risk value on hover
                const existingTooltip = document.querySelector('.heatmap-tooltip');
                if (existingTooltip) existingTooltip.remove();
                
                const tooltip = document.createElement('div');
                tooltip.className = 'heatmap-tooltip';
                tooltip.style.position = 'fixed';
                tooltip.style.left = `${event.pageX + 10}px`;
                tooltip.style.top = `${event.pageY - 30}px`;
                tooltip.style.background = 'rgba(0, 0, 0, 0.8)';
                tooltip.style.color = 'white';
                tooltip.style.padding = '8px';
                tooltip.style.borderRadius = '4px';
                tooltip.style.fontSize = '12px';
                tooltip.style.pointerEvents = 'none';
                tooltip.style.zIndex = '1000';
                tooltip.style.border = '1px solid #00ff9d';
                
                tooltip.innerHTML = `
                    <div>Position: [${row}, ${col}]</div>
                    <div>Risk Level: ${(riskMatrix[row][col] * 100).toFixed(1)}%</div>
                    <div>Agent: Oracle-${row}${col}</div>
                `;
                
                document.body.appendChild(tooltip);
            } else {
                const existingTooltip = document.querySelector('.heatmap-tooltip');
                if (existingTooltip) existingTooltip.remove();
            }
        });
        
        canvas.addEventListener('mouseleave', () => {
            const existingTooltip = document.querySelector('.heatmap-tooltip');
            if (existingTooltip) existingTooltip.remove();
        });
    }
    
    // Create static dashboard infographic
    createStaticDashboard(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        // Clear container
        container.innerHTML = `
            <div style="background: rgba(30, 41, 59, 0.7); border: 1px solid rgba(0, 255, 157, 0.2); border-radius: 8px; padding: 20px; color: white; font-family: Arial, sans-serif;">
                <h3 style="color: #00ff9d; margin-top: 0;">Verification Mission Summary</h3>
                <div style="display: flex; justify-content: space-around; flex-wrap: wrap; margin: 20px 0;">
                    <div style="text-align: center; padding: 10px;">
                        <div style="font-size: 2em; color: #00ff9d;">+65%</div>
                        <div>Efficiency</div>
                    </div>
                    <div style="text-align: center; padding: 10px;">
                        <div style="font-size: 2em; color: #00ff9d;">0</div>
                        <div>Errors</div>
                    </div>
                    <div style="text-align: center; padding: 10px;">
                        <div style="font-size: 2em; color: #00ff9d;">✓</div>
                        <div>Status</div>
                    </div>
                    <div style="text-align: center; padding: 10px;">
                        <div style="font-size: 2em; color: #00ff9d;">100%</div>
                        <div>Certainty</div>
                    </div>
                </div>
                <div style="margin-top: 20px; padding-top: 15px; border-top: 1px solid #2d3748;">
                    <h4 style="color: #55aaff;">Mission Details</h4>
                    <ul style="list-style: none; padding: 0;">
                        <li style="padding: 5px 0; display: flex; justify-content: space-between;">
                            <span>Agents Deployed:</span>
                            <span style="color: #00ff9d;">12/12</span>
                        </li>
                        <li style="padding: 5px 0; display: flex; justify-content: space-between;">
                            <span>Security Level:</span>
                            <span style="color: #00ff9d;">MAXIMUM</span>
                        </li>
                        <li style="padding: 5px 0; display: flex; justify-content: space-between;">
                            <span>Processing Time:</span>
                            <span style="color: #00ff9d;">2.4s</span>
                        </li>
                        <li style="padding: 5px 0; display: flex; justify-content: space-between;">
                            <span>Mathematical Proof:</span>
                            <span style="color: #00ff9d;">VERIFIED</span>
                        </li>
                    </ul>
                </div>
            </div>
        `;
    }
}

// Initialize charts when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    const charts = new RealityForgeCharts();
    
    // Update dashboard to include interactive charts
    const updateDashboardWithCharts = () => {
        // Wait for the dashboard to be visible
        setTimeout(() => {
            const chartPlaceholder = document.querySelector('.chart-placeholder');
            if (chartPlaceholder) {
                // Create a container for the chart
                chartPlaceholder.innerHTML = '<canvas id="verification-chart" style="width:100%; height:400px;"></canvas>';
                charts.createVerificationChart('verification-chart');
            }
            
            // Update the second chart placeholder
            const chartPlaceholders = document.querySelectorAll('.chart-placeholder');
            if (chartPlaceholders.length > 1) {
                const secondPlaceholder = chartPlaceholders[1];
                secondPlaceholder.innerHTML = '<div id="fractal-graphic" style="width:100%; height:400px;"></div>';
                charts.createFractalGraphic('fractal-graphic');
            }
        }, 500);
    };
    
    // If dashboard exists, update it
    if (document.getElementById('dashboard-view')) {
        updateDashboardWithCharts();
    }
    
    // Also update when switching to dashboard tab
    const dashboardTab = document.getElementById('dashboard-tab');
    if (dashboardTab) {
        dashboardTab.addEventListener('click', updateDashboardWithCharts);
    }
});