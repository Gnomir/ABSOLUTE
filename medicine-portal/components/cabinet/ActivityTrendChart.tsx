'use client';

import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';

export interface TrendPoint {
    label: string;
    value: number;
}

// K-357 (21.09.2026, партнерське прохання): "блок АКТИВНІСТЬ ЗА 14
// ДНІВ не адаптивний, портить весь кабінет" -- корінь: старий
// SparkLine (components/module/MiniChart.tsx) рендерив SVG з
// ФІКСОВАНОЮ шириною width={220} у пікселях, що вилазило за межі
// панелі на вузьких екранах. ResponsiveContainer тут вимірює
// РЕАЛЬНУ ширину батьківського div і підганяє графік під неї на
// кожен ресайз -- сама архітектура recharts унеможливлює повторення
// цього класу бага. Партнер окремо попросив CRM-стиль -- м'яка area
// заливка з градієнтом замість голої лінії, той самий патерн, що в
// будь-якому SaaS/CRM-дашборді (HubSpot, Linear, Stripe).
function TrendTooltip({ active, payload, label }: {
    active?: boolean; payload?: { value: number }[]; label?: string;
}) {
    if (!active || !payload?.length) return null;
    return (
        <div style={{
            background: 'var(--bg-panel)', border: '1px solid var(--border)',
            padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem',
        }}>
            <div style={{ color: 'var(--text-dim)', marginBottom: '0.15rem' }}>{label}</div>
            <div style={{ color: 'var(--mint)', fontWeight: 700 }}>{payload[0].value} операцій</div>
        </div>
    );
}

export function ActivityTrendChart({ data }: { data: TrendPoint[] }) {
    return (
        <ResponsiveContainer width="100%" height={110}>
            <AreaChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: 4 }}>
                <defs>
                    <linearGradient id="activityTrendFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="var(--mint)" stopOpacity={0.28} />
                        <stop offset="100%" stopColor="var(--mint)" stopOpacity={0.02} />
                    </linearGradient>
                </defs>
                <XAxis
                    dataKey="label"
                    tick={{ fontFamily: 'var(--font-mono)', fontSize: 9, fill: 'var(--text-dim)' }}
                    axisLine={{ stroke: 'var(--border)' }}
                    tickLine={false}
                    interval="preserveStartEnd"
                    minTickGap={40}
                />
                <YAxis hide domain={[0, 'dataMax']} />
                <Tooltip content={<TrendTooltip />} cursor={{ stroke: 'var(--border)', strokeWidth: 1 }} />
                <Area
                    type="monotone"
                    dataKey="value"
                    stroke="var(--mint)"
                    strokeWidth={1.5}
                    fill="url(#activityTrendFill)"
                    dot={{ r: 2, fill: 'var(--mint)', strokeWidth: 0 }}
                    activeDot={{ r: 3, fill: 'var(--mint)', strokeWidth: 0 }}
                    isAnimationActive={false}
                />
            </AreaChart>
        </ResponsiveContainer>
    );
}
