'use client';

import { ShieldCheck, Link2, Eye, Heart } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';

interface TrustItem {
    icon: LucideIcon;
    title: string;
    description: string;
}

const ITEMS: TrustItem[] = [
    {
        icon: ShieldCheck,
        title: 'EU AI Act Стаття 9',
        description: 'Автоматична оцінка й сертифікат для кожного скринінгу. Це підготовка до реальної перевірки регулятором, не заміна її — межі сервісу вказані прямо у відповіді API.',
    },
    {
        icon: Link2,
        title: 'Блокчейн-якір Polygon',
        description: 'Незмінний, датований запис результату на публічному блокчейні — реально задеплоєно (Polygon Amoy, ReceiptRegistry), не концепція на папері.',
    },
    {
        icon: Eye,
        title: 'Повне розкриття точності',
        description: 'Кожна метрика точності публікується як є — включно зі слабшими (DILI ROC-AUC 0.68, а не лише hERG 0.88). Перевірте самі: /pharma-chem/validate/badge.',
    },
    {
        icon: Heart,
        title: '60% прибутку — фонду "Повернись живим"',
        description: 'Комерційна платформа з прямим внеском у Збройні Сили України — та сама модель, що й на сторінках входу/реєстрації.',
    },
];

export default function TrustSection() {
    return (
        <section style={{ borderBottom: '1px solid var(--border)' }}>
            <div style={{ maxWidth: '1180px', margin: '0 auto', padding: '3.5rem 1.5rem' }}>
                <div className="section-label" style={{ color: 'var(--cyan)', marginBottom: '0.6rem' }}>
                    ДОВІРА, ЯКУ МОЖНА ПЕРЕВІРИТИ
                </div>
                <h2 style={{ fontFamily: 'var(--font-ui)', fontSize: '1.6rem', fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 2rem' }}>
                    Не просимо повірити — даємо чим перевірити
                </h2>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1.5rem' }}>
                    {ITEMS.map((item) => {
                        const Icon = item.icon;
                        return (
                            <div key={item.title}>
                                <div style={{ width: '32px', height: '32px', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--mint-dim)', border: '1px solid var(--border)', marginBottom: '0.75rem' }}>
                                    <Icon size={16} style={{ color: 'var(--mint)' }} />
                                </div>
                                <h3 style={{ fontFamily: 'var(--font-ui)', fontSize: '0.88rem', fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 0.4rem' }}>
                                    {item.title}
                                </h3>
                                <p style={{ fontFamily: 'var(--font-ui)', fontSize: '0.76rem', color: 'var(--text-secondary)', lineHeight: 1.55, margin: 0 }}>
                                    {item.description}
                                </p>
                            </div>
                        );
                    })}
                </div>
            </div>
        </section>
    );
}
