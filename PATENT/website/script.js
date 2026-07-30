/* ═══════════════════════════════════════════════
   AQPU Edge Node — Shared JavaScript
   ═══════════════════════════════════════════════ */

// ── Mobile navigation toggle ──
document.addEventListener('DOMContentLoaded', () => {
  const btn = document.getElementById('nav-mobile-btn');
  const links = document.getElementById('nav-links');
  if (btn && links) {
    btn.addEventListener('click', () => {
      links.classList.toggle('open');
      btn.textContent = links.classList.contains('open') ? '✕' : '☰';
    });
    // close on link click
    links.querySelectorAll('a').forEach(a => {
      a.addEventListener('click', () => {
        links.classList.remove('open');
        btn.textContent = '☰';
      });
    });
  }

  // ── Active nav link ──
  const page = location.pathname.split('/').pop() || 'index.html';
  document.querySelectorAll('.nav-links a').forEach(a => {
    if (a.getAttribute('href') === page) a.classList.add('active');
  });

  // ── Animated counters ──
  const counters = document.querySelectorAll('[data-count]');
  const observerCfg = { threshold: 0.3 };
  const counterObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      const el = entry.target;
      const target = parseFloat(el.dataset.count);
      const suffix = el.dataset.suffix || '';
      const prefix = el.dataset.prefix || '';
      const decimals = el.dataset.decimals ? parseInt(el.dataset.decimals) : 0;
      const duration = 1600;
      const start = performance.now();
      const step = (now) => {
        const elapsed = Math.min((now - start) / duration, 1);
        // ease-out cubic
        const eased = 1 - Math.pow(1 - elapsed, 3);
        const value = eased * target;
        el.textContent = prefix + (decimals
          ? value.toFixed(decimals)
          : Math.floor(value).toLocaleString()) + suffix;
        if (elapsed < 1) requestAnimationFrame(step);
        else el.textContent = prefix + (decimals
          ? target.toFixed(decimals)
          : target.toLocaleString()) + suffix;
      };
      requestAnimationFrame(step);
      counterObserver.unobserve(el);
    });
  }, observerCfg);

  counters.forEach(c => counterObserver.observe(c));

  // ── Metric bars ──
  const bars = document.querySelectorAll('.metric-bar[data-width]');
  const barObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      const bar = entry.target;
      setTimeout(() => {
        bar.style.width = bar.dataset.width + '%';
      }, 100);
      barObserver.unobserve(bar);
    });
  }, { threshold: 0.2 });
  bars.forEach(b => { b.style.width = '0%'; barObserver.observe(b); });

  // ── Cost chart bars (log scale, animate on scroll) ──
  const costBars = document.querySelectorAll('.cost-bar[data-value]');
  if (costBars.length) {
    const maxLog = Math.log10(3_000_000);
    const minLog = Math.log10(80);
    const range = maxLog - minLog;
    costBars.forEach(bar => {
      const v = parseFloat(bar.dataset.value);
      const pct = ((Math.log10(v) - minLog) / range * 97 + 1).toFixed(2);
      bar.dataset.targetW = pct + '%';
    });
    const cObs = new IntersectionObserver(entries => {
      entries.forEach(e => {
        if (!e.isIntersecting) return;
        document.querySelectorAll('.cost-bar[data-value]').forEach(b => {
          b.style.width = b.dataset.targetW;
        });
        cObs.disconnect();
      });
    }, { threshold: 0.3 });
    const chart = document.getElementById('cost-chart');
    if (chart) cObs.observe(chart);
  }

  // ── Speed timeline bars (animate on scroll) ──
  const speedBars = document.querySelectorAll('.speed-bar[data-target-w]');
  if (speedBars.length) {
    const sObs = new IntersectionObserver(entries => {
      entries.forEach(e => {
        if (!e.isIntersecting) return;
        document.querySelectorAll('.speed-bar[data-target-w]').forEach(b => {
          b.style.width = b.dataset.targetW;
        });
        sObs.disconnect();
      });
    }, { threshold: 0.3 });
    const timeline = document.getElementById('speed-timeline');
    if (timeline) sObs.observe(timeline);
  }

  // ── Fade-up on scroll ──
  const fadeEls = document.querySelectorAll('.fade-up-scroll');
  const fadeObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.style.opacity = '1';
        entry.target.style.transform = 'translateY(0)';
        fadeObserver.unobserve(entry.target);
      }
    });
  }, { threshold: 0.15 });
  fadeEls.forEach(el => {
    el.style.opacity = '0';
    el.style.transform = 'translateY(24px)';
    el.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
    fadeObserver.observe(el);
  });
});

// ── SPI Ring SVG ──
(function buildSpiRing() {
  const svg = document.getElementById('spi-ring-svg');
  if (!svg) return;
  const ns = 'http://www.w3.org/2000/svg';
  const cx = 210, cy = 210, r = 160;
  const N = 16;
  const nodeTypes = ['🔊','📡','📐','🔊','📡','📐','🔊','📡','📐','🔊','📡','📐','🔊','📡','📐','🔊'];
  const nodeLabels = ['акуст','RF','IMU','акуст','RF','IMU','акуст','RF','IMU','акуст','RF','IMU','акуст','RF','IMU','акуст'];
  const linesG = document.getElementById('spi-lines');
  const nodesG = document.getElementById('spi-nodes');
  const pulsesG = document.getElementById('spi-pulses');

  const nodePositions = [];
  for (let i = 0; i < N; i++) {
    const angle = (i / N) * 2 * Math.PI - Math.PI / 2;
    const nx = cx + r * Math.cos(angle);
    const ny = cy + r * Math.sin(angle);
    nodePositions.push([nx, ny]);

    // Line hub → node
    const line = document.createElementNS(ns, 'line');
    line.setAttribute('x1', cx); line.setAttribute('y1', cy);
    line.setAttribute('x2', nx); line.setAttribute('y2', ny);
    linesG.appendChild(line);

    // Node circle
    const nodeG = document.createElementNS(ns, 'g');
    const circle = document.createElementNS(ns, 'circle');
    circle.setAttribute('cx', nx); circle.setAttribute('cy', ny); circle.setAttribute('r', '18');
    circle.setAttribute('fill', '#111e11'); circle.setAttribute('stroke', '#1a7a35'); circle.setAttribute('stroke-width', '1.2');
    nodeG.appendChild(circle);

    // Node label top
    const labelTop = document.createElementNS(ns, 'text');
    labelTop.setAttribute('x', nx); labelTop.setAttribute('y', ny - 4);
    labelTop.setAttribute('text-anchor', 'middle');
    labelTop.setAttribute('font-family', "'Orbitron',monospace");
    labelTop.setAttribute('font-size', '6.5');
    labelTop.setAttribute('font-weight', '700');
    labelTop.setAttribute('fill', '#4ade80');
    labelTop.textContent = 'nRF';
    nodeG.appendChild(labelTop);

    const labelBot = document.createElementNS(ns, 'text');
    labelBot.setAttribute('x', nx); labelBot.setAttribute('y', ny + 6);
    labelBot.setAttribute('text-anchor', 'middle');
    labelBot.setAttribute('font-family', "'Orbitron',monospace");
    labelBot.setAttribute('font-size', '5.5');
    labelBot.setAttribute('fill', '#8aaa8a');
    labelBot.textContent = nodeLabels[i];
    nodeG.appendChild(labelBot);

    nodesG.appendChild(nodeG);
  }

  // Animated data pulse along random lines
  let pulseIdx = 0;
  function spawnPulse() {
    const i = (pulseIdx++) % N;
    const [nx, ny] = nodePositions[i];
    const circle = document.createElementNS(ns, 'circle');
    circle.setAttribute('r', '3');
    circle.setAttribute('fill', '#FFD700');
    circle.setAttribute('opacity', '0.9');
    const anim = document.createElementNS(ns, 'animateMotion');
    anim.setAttribute('dur', '0.6s');
    anim.setAttribute('repeatCount', '1');
    anim.setAttribute('fill', 'freeze');
    anim.setAttribute('path', `M${nx},${ny} L${cx},${cy}`);
    circle.appendChild(anim);
    pulsesG.appendChild(circle);
    anim.addEventListener('endEvent', () => pulsesG.removeChild(circle));
    anim.beginElement();
  }
  setInterval(spawnPulse, 180);
})();

// ── Radar SVG ──
function buildRadar(svgId) {
  const svg = document.getElementById(svgId);
  if (!svg) return;
  const ns = 'http://www.w3.org/2000/svg';
  const cx = 300, cy = 300, r = 280;
  const rings = [60, 120, 180, 240, 280];
  rings.forEach(rr => {
    const c = document.createElementNS(ns, 'circle');
    c.setAttribute('cx', cx); c.setAttribute('cy', cy); c.setAttribute('r', rr);
    c.setAttribute('fill', 'none'); c.setAttribute('stroke', '#1a3a1a'); c.setAttribute('stroke-width', '1');
    svg.appendChild(c);
  });
  // crosshairs
  [0, 90].forEach(angle => {
    const rad = angle * Math.PI / 180;
    const line = document.createElementNS(ns, 'line');
    line.setAttribute('x1', cx - r * Math.cos(rad)); line.setAttribute('y1', cy - r * Math.sin(rad));
    line.setAttribute('x2', cx + r * Math.cos(rad)); line.setAttribute('y2', cy + r * Math.sin(rad));
    line.setAttribute('stroke', '#1a3a1a'); line.setAttribute('stroke-width', '1');
    svg.appendChild(line);
  });
  // sweep
  const sweep = document.createElementNS(ns, 'line');
  sweep.setAttribute('x1', cx); sweep.setAttribute('y1', cy);
  sweep.setAttribute('x2', cx); sweep.setAttribute('y2', cy - 280);
  sweep.setAttribute('stroke', '#1a7a35'); sweep.setAttribute('stroke-width', '2');
  sweep.setAttribute('opacity', '0.5');
  sweep.classList.add('radar-sweep-line');
  svg.appendChild(sweep);
  // blips
  [[200, 180], [320, 240], [150, 300]].forEach(([bx, by]) => {
    const blip = document.createElementNS(ns, 'circle');
    blip.setAttribute('cx', bx); blip.setAttribute('cy', by); blip.setAttribute('r', '4');
    blip.setAttribute('fill', '#FFD700'); blip.setAttribute('opacity', '0.7');
    svg.appendChild(blip);
  });
}
