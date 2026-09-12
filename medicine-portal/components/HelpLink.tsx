'use client';

/**
 * K-208 (02.09.2026): перший спільний компонент довідкової системи сайту
 * (docs/roadmaps -- план "довідка + подальші дії"). Партнер (02.09.2026,
 * уточнення): у верхньому блоці заголовка інструменту посилання веде на
 * КОРІНЬ довідника (/help, без якоря) -- загальний вхід у довідку. Якір
 * на конкретний розділ належить окремому місцю -- біля застережень/
 * підказок під результатом (див. NextStepsPanel's helpAnchor), не сюди.
 */
import { HelpCircle } from 'lucide-react';
import Link from 'next/link';

export interface HelpLinkProps {
  /** Якір розділу в /help, без "#". Якщо не задано -- веде на корінь /help. */
  anchor?: string;
  /** За замовчуванням "ДОВІДКА" */
  label?: string;
}

export function HelpLink({ anchor, label = 'ДОВІДКА' }: HelpLinkProps) {
  return (
    <Link
      href={anchor ? `/help#${anchor}` : '/help'}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '0.3rem',
        fontFamily: 'var(--font-mono)',
        fontSize: '0.6rem',
        fontWeight: 700,
        letterSpacing: '0.06em',
        color: 'var(--cyan)',
        textDecoration: 'none',
        whiteSpace: 'nowrap',
        flexShrink: 0,
      }}
    >
      <HelpCircle size={12} />
      {label}
    </Link>
  );
}
