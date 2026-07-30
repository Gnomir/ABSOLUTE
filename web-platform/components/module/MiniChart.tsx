'use client';
import React, { useMemo } from 'react';

// ---------------------------------------------------------------------------
// BarChart — vertical bars
// ---------------------------------------------------------------------------
export interface BarChartData {
  label: string;
  value: number;
  color?: string;
}

export interface BarChartProps {
  data: BarChartData[];
  height?: number;
  showValues?: boolean;
  accentColor?: string;
}

export function BarChart({
  data,
  height = 80,
  showValues = true,
  accentColor = '#6366f1',
}: BarChartProps) {
  if (data.length === 0) return null;

  const max = Math.max(...data.map(d => d.value), 1);
  const barW = 100 / data.length;

  return (
    <svg
      viewBox={`0 0 100 ${height}`}
      width="100%"
      height={height}
      aria-hidden="true"
      className="overflow-visible"
    >
      {data.map((d, i) => {
        const barH = (d.value / max) * (height - (showValues ? 14 : 4));
        const x = i * barW + barW * 0.15;
        const w = barW * 0.7;
        const y = height - barH - (showValues ? 14 : 4);
        const fill = d.color ?? accentColor;
        return (
          <g key={i}>
            <rect
              x={x}
              y={y}
              width={w}
              height={barH}
              rx={1.5}
              fill={fill}
              opacity={0.85}
            />
            {showValues && (
              <text
                x={x + w / 2}
                y={height - 2}
                textAnchor="middle"
                fontSize={6}
                fill="#9ca3af"
              >
                {d.label.length > 6 ? d.label.slice(0, 5) + '…' : d.label}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}

// ---------------------------------------------------------------------------
// DonutChart — ring diagram
// ---------------------------------------------------------------------------
export interface DonutSegment {
  label: string;
  value: number;
  color: string;
}

export interface DonutChartProps {
  segments: DonutSegment[];
  size?: number;
  centerLabel?: string;
  centerValue?: string;
}

function polarToXY(cx: number, cy: number, r: number, angle: number) {
  const rad = ((angle - 90) * Math.PI) / 180;
  return {
    x: cx + r * Math.cos(rad),
    y: cy + r * Math.sin(rad),
  };
}

function describeArc(
  cx: number,
  cy: number,
  r: number,
  startAngle: number,
  endAngle: number,
): string {
  const start = polarToXY(cx, cy, r, endAngle);
  const end   = polarToXY(cx, cy, r, startAngle);
  const large = endAngle - startAngle > 180 ? 1 : 0;
  return [
    `M ${start.x} ${start.y}`,
    `A ${r} ${r} 0 ${large} 0 ${end.x} ${end.y}`,
  ].join(' ');
}

export function DonutChart({
  segments,
  size = 80,
  centerLabel,
  centerValue,
}: DonutChartProps) {
  const total = segments.reduce((s, d) => s + d.value, 0);
  if (total === 0) return null;

  const cx = size / 2;
  const cy = size / 2;
  const r  = size * 0.35;
  const strokeW = size * 0.12;

  const arcs = useMemo(() => {
    let cursor = 0;
    return segments.map(seg => {
      const pct   = seg.value / total;
      const sweep = pct * 360;
      const start = cursor;
      cursor += sweep;
      return { ...seg, start, end: cursor, pct };
    });
  }, [segments, total]);

  return (
    <svg viewBox={`0 0 ${size} ${size}`} width={size} height={size} aria-hidden="true">
      {/* Track */}
      <circle
        cx={cx}
        cy={cy}
        r={r}
        fill="none"
        stroke="#374151"
        strokeWidth={strokeW}
      />
      {/* Segments */}
      {arcs.map((arc, i) => (
        <path
          key={i}
          d={describeArc(cx, cy, r, arc.start, arc.end)}
          fill="none"
          stroke={arc.color}
          strokeWidth={strokeW}
          strokeLinecap="butt"
          opacity={0.9}
        />
      ))}
      {/* Center text */}
      {centerValue && (
        <text
          x={cx}
          y={cy + (centerLabel ? 2 : 4)}
          textAnchor="middle"
          fontSize={size * 0.16}
          fontWeight="bold"
          fill="#f3f4f6"
        >
          {centerValue}
        </text>
      )}
      {centerLabel && (
        <text
          x={cx}
          y={cy + size * 0.15}
          textAnchor="middle"
          fontSize={size * 0.1}
          fill="#9ca3af"
        >
          {centerLabel}
        </text>
      )}
    </svg>
  );
}

// ---------------------------------------------------------------------------
// SparkLine — mini trend line
// ---------------------------------------------------------------------------
export interface SparkLineProps {
  values: number[];
  width?: number;
  height?: number;
  color?: string;
  showDots?: boolean;
}

export function SparkLine({
  values,
  width = 120,
  height = 32,
  color = '#6366f1',
  showDots = false,
}: SparkLineProps) {
  if (values.length < 2) return null;

  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;

  const pad = 2;
  const w   = width  - pad * 2;
  const h   = height - pad * 2;

  const points = values.map((v, i) => ({
    x: pad + (i / (values.length - 1)) * w,
    y: pad + h - ((v - min) / range) * h,
  }));

  const polyline = points.map(p => `${p.x},${p.y}`).join(' ');

  // Filled area path
  const areaPath = [
    `M ${points[0].x} ${pad + h}`,
    ...points.map(p => `L ${p.x} ${p.y}`),
    `L ${points[points.length - 1].x} ${pad + h}`,
    'Z',
  ].join(' ');

  const gradId = `spark-grad-${color.replace('#', '')}`;

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      width={width}
      height={height}
      aria-hidden="true"
      className="overflow-visible"
    >
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity={0.25} />
          <stop offset="100%" stopColor={color} stopOpacity={0.02} />
        </linearGradient>
      </defs>
      {/* Area fill */}
      <path d={areaPath} fill={`url(#${gradId})`} />
      {/* Line */}
      <polyline
        points={polyline}
        fill="none"
        stroke={color}
        strokeWidth={1.5}
        strokeLinejoin="round"
        strokeLinecap="round"
      />
      {/* Dots */}
      {showDots &&
        points.map((p, i) => (
          <circle key={i} cx={p.x} cy={p.y} r={1.5} fill={color} />
        ))}
    </svg>
  );
}

// ---------------------------------------------------------------------------
// GaugeArc — semicircle gauge for amplitude / certainty (0–1)
// ---------------------------------------------------------------------------
export interface GaugeArcProps {
  value: number;     // 0–1
  label?: string;
  color?: string;
  size?: number;
}

export function GaugeArc({
  value,
  label,
  color = '#6366f1',
  size = 80,
}: GaugeArcProps) {
  // Clamp
  const v   = Math.max(0, Math.min(1, value));
  const cx  = size / 2;
  const cy  = size / 2;
  const r   = size * 0.38;
  const sw  = size * 0.1;

  // Arc spans 180° (from 180° to 360° = left to right semicircle)
  const startAngle = 180;
  const endAngle   = 180 + v * 180;

  function arcPath(from: number, to: number) {
    const toRad  = (a: number) => ((a - 90) * Math.PI) / 180;
    const sx = cx + r * Math.cos(toRad(from));
    const sy = cy + r * Math.sin(toRad(from));
    const ex = cx + r * Math.cos(toRad(to));
    const ey = cy + r * Math.sin(toRad(to));
    const large = to - from > 180 ? 1 : 0;
    return `M ${sx} ${sy} A ${r} ${r} 0 ${large} 1 ${ex} ${ey}`;
  }

  const pct = Math.round(v * 100);

  return (
    <svg
      viewBox={`0 0 ${size} ${size * 0.6}`}
      width={size}
      height={size * 0.6}
      aria-hidden="true"
    >
      {/* Track */}
      <path
        d={arcPath(startAngle, startAngle + 180)}
        fill="none"
        stroke="#374151"
        strokeWidth={sw}
        strokeLinecap="round"
      />
      {/* Fill */}
      {v > 0 && (
        <path
          d={arcPath(startAngle, endAngle)}
          fill="none"
          stroke={color}
          strokeWidth={sw}
          strokeLinecap="round"
          opacity={0.9}
        />
      )}
      {/* Center percentage */}
      <text
        x={cx}
        y={size * 0.48}
        textAnchor="middle"
        fontSize={size * 0.2}
        fontWeight="bold"
        fill="#f3f4f6"
      >
        {pct}%
      </text>
      {/* Optional label */}
      {label && (
        <text
          x={cx}
          y={size * 0.58}
          textAnchor="middle"
          fontSize={size * 0.1}
          fill="#9ca3af"
        >
          {label}
        </text>
      )}
    </svg>
  );
}
