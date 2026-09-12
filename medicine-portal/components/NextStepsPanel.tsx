'use client';

/**
 * K-208 (02.09.2026): другий спільний компонент довідкової системи.
 * Рендериться під реальним результатом інструменту -- "науковець вніс
 * дані, натиснув кнопку, отримав результат" (партнер, 02.09.2026) --
 * і одразу показує 1-3 конкретні наступні дії (перехід на інший
 * інструмент) ТА -- окремим рядком, поруч із застереженнями/підказками
 * результату -- прив'язаний якорем лінк на відповідний розділ довідки
 * (партнер, 02.09.2026, уточнення: якір належить саме тут, не в
 * заголовку сторінки), щоб користувач одразу потрапив на потрібний
 * розділ, а не гортав усю /help.
 */
import { ArrowRight, HelpCircle } from 'lucide-react';
import Link from 'next/link';

export interface NextStep {
  text: string;
  href: string;
}

export interface NextStepsPanelProps {
  items: NextStep[];
  /** Якір розділу /help для ЦЬОГО результату -- напр. "ask-compound". */
  helpAnchor: string;
}

export function NextStepsPanel({ items, helpAnchor }: NextStepsPanelProps) {
  if (!items.length && !helpAnchor) return null;

  return (
    <div style={{
      background: 'var(--bg-void)',
      border: '1px solid var(--border)',
      borderLeft: '3px solid var(--mint)',
      padding: '0.75rem 1rem',
      marginTop: '0.75rem',
    }}>
      <div style={{
        fontFamily: 'var(--font-mono)',
        fontSize: '0.58rem',
        fontWeight: 700,
        letterSpacing: '0.1em',
        color: 'var(--mint)',
        marginBottom: '0.5rem',
      }}>
        ЩО ДАЛІ
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
        {items.map((item, i) => (
          <Link
            key={i}
            href={item.href}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.68rem',
              color: 'var(--text-secondary)',
              textDecoration: 'none',
            }}
          >
            <ArrowRight size={11} style={{ color: 'var(--mint)', flexShrink: 0 }} />
            <span>{item.text}</span>
          </Link>
        ))}
        {helpAnchor && (
          <Link
            href={`/help#${helpAnchor}`}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.68rem',
              color: 'var(--cyan)',
              textDecoration: 'none',
              marginTop: items.length ? '0.15rem' : 0,
              paddingTop: items.length ? '0.4rem' : 0,
              borderTop: items.length ? '1px solid var(--border)' : 'none',
            }}
          >
            <HelpCircle size={11} style={{ color: 'var(--cyan)', flexShrink: 0 }} />
            <span>Що означають ці застереження і поля результату — довідка з поясненнями</span>
          </Link>
        )}
      </div>
    </div>
  );
}
