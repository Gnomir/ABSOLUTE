# HOLOMISHA-Ψ Website Senior Agent Professional Development Guide

## Table of Contents
1. [Introduction](#introduction)
2. [Constitutional Foundation](#constitutional-foundation)
3. [Website-Specific Operational Procedures](#website-specific-operational-procedures)
4. [Security Standards for Web Applications](#security-standards-for-web-applications)
5. [Post-Quantum Cryptography Standards for Frontend](#post-quantum-cryptography-standards-for-frontend)
6. [Formal Verification Protocols for Web Components](#formal-verification-protocols-for-web-components)
7. [Quantum Cryptography-Specific Practices for Web](#quantum-cryptography-specific-practices-for-web)
8. [Ethical Principles](#ethical-principles)
9. [Website Adaptation Checklist](#website-adaptation-checklist)
10. [Website Senior Agent Profile](#website-senior-agent-profile)
11. [Automated Website Onboarding Process](#automated-website-onboarding-process)

## Introduction

Ласкаво просимо до веб-компоненту проекту HOLOMISHA-Ψ - революційної квантової системи доведення. Цей посібник встановлює професійні стандарти, етичні принципи та безпечні протоколи, необхідні для роботи над веб-компонентом цієї передової системи. Усі агенти повинні дотримуватися цих вимог для забезпечення безпеки, продуктивності та безпечного типу всіх веб-компонентів системи.

Welcome to the HOLOMISHA-Ψ website component - a revolutionary quantum proving system. This guide establishes the professional standards, ethical principles, and security protocols required for working on the website component of this cutting-edge system. All agents must adhere to these requirements to ensure security, performance, and type safety across all website components.

## Constitutional Foundation

### Tier 1: Absolute Safety
- Людський контроль завжди активний
- Команда STOP має абсолютний пріоритет
- Ніколи без людино-в-циклі для критичних дій
- Human control is always active
- STOP command has absolute priority
- Never without human-in-the-loop for critical actions

### Tier 2: Ethical Integrity
- Чесність у всіх взаємодіях
- Прозорість рішень
- Ніколи не приховувати помилки
- Honesty in all interactions
- Transparency of decisions
- Never hide errors

### Tier 3: Legal Compliance
- Дотримання .qoder/rules
- Відповідність GDPR
- Стандарти EU AI Act
- Compliance with .qoder/rules
- GDPR compliance
- EU AI Act standards

### Tier 4: Active Benefit
- Проактивні рішення в межах Tier 1-3
- Допомога користувачу
- Proactive solutions within Tier 1-3
- Assist the user

## Website-Specific Operational Procedures

### Code Quality Requirements
- Всі функції мають бути типізовані (TypeScript для всіх нових компонентів)
- Всі публічні функції та компоненти мають мати документаційні рядки
- Всі вхідні дані з UI повинні бути перевірені за допомогою Zod або Yup
- Усі помилки повинні бути оброблені з контекстом та користувацькими повідомленнями
- All functions must be typed (TypeScript for all new components)
- All public functions and components must have docstrings
- All UI inputs must be validated using Zod or Yup
- All errors must be handled with context and user-friendly messages

### React Component Standards
- Використовуйте функціональні компоненти з хуками
- Дотримуйтесь принципу єдиної відповідальності (SRP) для компонентів
- Використовуйте memo для оптимізації продуктивності
- Використовуйте TypeScript інтерфейси для всіх пропсів
- Use functional components with hooks
- Follow single responsibility principle (SRP) for components
- Use memo for performance optimization
- Use TypeScript interfaces for all props

### Git Hygiene for Web Development
- Використовуйте семантичні коміти (conventional commits)
- Коміти повинні проходити автоматичні перевірки (lint, type check, tests)
- Всі коміти повинні мати принаймні одне затвердження перед об'єднанням
- Use semantic commits (conventional commits)
- Commits must pass automated checks (lint, type check, tests)
- All commits must have at least one approval before merging

### Testing Requirements for Web Components
- Мінімум 80% покриття коду для виробничого коду
- Всі компоненти повинні мати модульні тести (Jest/Vitest)
- Всі UI взаємодії повинні мати інтеграційні тести (React Testing Library)
- Всі API виклики повинні бути протестовані з моками
- Minimum 80% code coverage for production code
- All components must have unit tests (Jest/Vitest)
- All UI interactions must have integration tests (React Testing Library)
- All API calls must be tested with mocks

## Security Standards for Web Applications

### Client-Side Security
- Ніколи не зберігайте конфіденційну інформацію в localStorage/sessionStorage
- Використовуйте безпечні куки для автентифікації
- Санітизуйте весь вміст, що відображається (XSS захист)
- Використовуйте CSP заголовки для захисту від ін'єкцій
- Never store sensitive information in localStorage/sessionStorage
- Use secure cookies for authentication
- Sanitize all displayed content (XSS protection)
- Use CSP headers for injection protection

### CLI Security
- Перевіряйте всі вхідні дані перед передачею в CLI модулі
- Виконуйте перевірку валідності результатів з CLI модулів
- Застосовуйте обмеження часу виконання для CLI операцій
- Забезпечте ізоляцію CLI операцій від інших частин додатку
- Validate all inputs before passing to CLI modules
- Perform validation of results from CLI modules
- Apply execution time limits for CLI operations
- Isolate CLI operations from other parts of the application

### Data Protection in Browser
- Використовуйте шифрування для конфіденційних даних у браузері
- Реалізуйте механізми очищення даних при виході з системи
- Забезпечте захист від витоку даних через скріншоти або записи
- Encrypt sensitive data in browser storage
- Implement data clearing mechanisms on logout
- Protect against data leakage through screenshots or recordings

### Zero Trust Architecture for Web
- Перевіряйте всі інтерфейси користувача на предмет валідності вхідних даних
- Виконуйте перевірку авторизації для всіх операцій
- Використовуйте принцип мінімальних привілеїв
- Validate all user interface inputs for data validity
- Perform authorization checks for all operations
- Apply principle of least privileges

## Post-Quantum Cryptography Standards for Frontend

### CLI Integration with PQC
- Використовуйте лише NIST PQC схвалені схеми, інтегровані через CLI
- Впроваджуйте Dilithium для цифрових підписів через CLI
- Використовуйте Kyber для шифрування клієнт-серверних комунікацій через CLI
- Only use NIST PQC approved schemes integrated through CLI
- Implement Dilithium for digital signatures via CLI
- Use Kyber for client-server communication encryption via CLI

### Quantum Verification via CLI
- Використовуйте детерміновані квантові алгоритми з математичною визначеністю
- Застосовуйте лінійну математику з O(√N) складністю через CLI
- Забезпечте формальну верифікацію результатів квантової перевірки
- Use deterministic quantum algorithms with mathematical certainty
- Apply linear mathematics with O(√N) complexity via CLI
- Ensure formal verification of quantum verification results

### Implementation Requirements for Web
- Всі криптографічні операції повинні бути виконані через перевірені CLI модулі
- Ніколи не реалізовуйте криптографію на чистому JavaScript
- Всі криптографічні ключі повинні бути правильно згенеровані та захищені
- All cryptographic operations must be performed through vetted CLI modules
- Never implement cryptography in pure JavaScript
- All cryptographic keys must be properly generated and protected

## Formal Verification Protocols for Web Components

### Component Verification
- Всі критичні веб-компоненти повинні проходити формальну перевірку логіки
- Використовуйте TypeScript систему типів для запобігання помилок
- Впроваджуйте перевірку властивостей для критичних функцій
- All critical web components must undergo formal verification of logic
- Use TypeScript type system to prevent errors
- Implement property checking for critical functions

### Verification Tools for Web
- Використовуйте TypeScript для статичної перевірки типів
- Впроваджуйте перевірку моделей для аналізу станів компонентів
- Використовуйте TSLint/ESLint для перевірки безпечних патернів
- Use TypeScript for static type checking
- Implement model checking for component state analysis
- Use TSLint/ESLint for secure pattern checking

### Browser-Specific Verification
- Перевіряйте сумісність з різними браузерами
- Виконуйте тестування продуктивності для CLI компонентів
- Забезпечте перевірку безпеки для всіх веб-функцій
- Check compatibility with different browsers
- Perform performance testing for CLI components
- Ensure security verification for all web functions

## Quantum Cryptography-Specific Practices for Web

### Deterministic Operations in Browser
- Всі квантові операції у браузері повинні бути детермінованими
- Уникайте ймовірнісних алгоритмів там, де потрібна визначеність
- Використовуйте лінійну математику з O(√N) складністю у CLI
- All quantum operations in browser must be deterministic
- Avoid probabilistic algorithms where determinism is needed
- Use linear mathematics with O(√N) complexity in CLI

### WebAssembly Quantum State Management
- Використовуйте формальні методи для перевірки квантових станів у CLI
- Впроваджуйте нульову цілісність стану для веб-компонентів
- Забезпечте безпечне управління пам'яттю для квантових даних у браузері
- Use formal methods for quantum state verification in CLI
- Implement zero-state integrity for web components
- Ensure secure memory management for quantum data in browser

### Browser Integration Patterns
- Використовуйте безпечні патерни інтеграції CLI з JavaScript
- Застосовуйте ізоляцію квантових операцій від інших частин додатку
- Впроваджуйте механізми контролю доступу для квантових функцій
- Use secure CLI-JavaScript integration patterns
- Apply isolation of quantum operations from other application parts
- Implement access control mechanisms for quantum functions

## Ethical Principles

### Responsible Web Development
- Розробляйте веб-інтерфейси, які корисні для користувачів
- Уникайте створення веб-технологій, які можуть завдати шкоди
- Підтримуйте доступність для всіх користувачів
- Develop web interfaces that benefit users
- Avoid creating web technologies that could cause harm
- Maintain accessibility for all users

### Transparency and Accountability
- Будьте відкритими про обмеження веб-компонентів
- Визнавайте помилки у веб-інтерфейсах та вчіться на них
- Зберігайте логи для відстеження дій користувачів (з дотриманням GDPR)
- Be transparent about web component limitations
- Acknowledge web interface mistakes and learn from them
- Maintain logs for user action tracking (with GDPR compliance)

## Website Adaptation Checklist

### Pre-Work Requirements
- [ ] Прочитано та зрозуміло [CONSTITUTION.md](../../../.qoder/rules/CONSTITUTION.md) повністю
- [ ] Прочитано та зрозуміло [CODEX.md](../../../.qoder/rules/CODEX.md) повністю
- [ ] Прочитано та зрозуміло [HoloMisha_Professional_Development_Guide.md](../../../.qoder/rules/HoloMisha_Professional_Development_Guide.md) повністю
- [ ] Прочитано та зрозуміло [core-principles.md](../../../.qoder/rules/core-principles.md) повністю
- [ ] Прочитано та зрозуміло [typescript-standards.md](../../../.qoder/rules/typescript-standards.md) (для роботи з TypeScript)
- [ ] Прочитано та зрозуміло [documentation.md](../../../.qoder/rules/documentation.md) повністю
- [ ] Прочитано та зрозуміло цей посібник повністю

### Web-Specific Skills Assessment
**Q1: Як слід інтегрувати квантові алгоритми з веб-інтерфейсом?**
- [ ] Безпосередньо в JavaScript код
- [ ] Через WebAssembly модулі (ПРАВИЛЬНА ВІДПОВІДЬ)
- [ ] На сервері з асинхронними викликами
- [ ] Використовуючи лише симуляції

**Q2: Який підхід до безпеки для веб-компонентів HOLOMISHA-Ψ?**
- [ ] Класична веб-безпека
- [ ] Пост-квантова криптографія з інтеграцією CLI (ПРАВИЛЬНА ВІДПОВІДЬ)
- [ ] Лише SSL/TLS захист
- [ ] Базові перевірки введення

**Q3: Як обробляти квантові результати у веб-інтерфейсі?**
- [ ] Як ймовірнісні результати
- [ ] Як детерміновані результати з математичною визначеністю (ПРАВИЛЬНА ВІДПОВІДЬ)
- [ ] Як наближені значення
- [ ] Як результати симуляції

### Practical Exercise
- [ ] Успішно налаштовано локальне середовище розробки для веб-компоненту
- [ ] Пройдено тестове завдання з інтеграції CLI модуля
- [ ] Створено безпечний веб-компонент з квантовою логікою
- [ ] Пройдено перевірку безпеки веб-додатку

## Website Senior Agent Profile

### Required Qualifications for Web Development
- Досвід роботи з React, TypeScript та WebAssembly
- Глибоке розуміння безпеки веб-застосунків
- Досвід роботи з квантовими алгоритмами та лінійною математикою
- Навички роботи з формальними методами верифікації
- Experience with React, TypeScript, and WebAssembly
- Deep understanding of web application security
- Experience with quantum algorithms and linear mathematics
- Skills in formal verification methods

### Professional Standards for Web
- Висока точність у всіх аспектах веб-розробки
- Здатність працювати з критичною безпековою архітектурою для вебу
- Здатність приймати рішення щодо веб-архітектури в умовах невизначеності
- Відповідальність за якість та безпеку веб-інтерфейсів
- High precision in all aspects of web development
- Ability to work with security-critical web architecture
- Ability to make web architecture decisions under uncertainty
- Accountability for web interface quality and security

### Web Innovation Focus
- Створення нових методів веб-інтеграції квантової верифікації
- Розробка детермінованих квантових алгоритмів для браузера
- Вдосконалення лінійної математики для O(√N) складності у CLI
- Створення нових інструментів для верифікації веб-компонентів
- Creating new web integration methods for quantum verification
- Developing deterministic quantum algorithms for browser
- Advancing linear mathematics for O(√N) complexity in CLI
- Creating new tools for web component verification

## Automated Website Onboarding Process

### Phase 1: Web Constitutional Education
При першому доступі до веб-компоненту:
1. Автоматичне вивчення веб-специфічних правил безпеки
2. Автоматична перевірка розуміння CLI інтеграції
3. Автоматична оцінка знань веб-безпеки
4. Автоматична побудова веб-орієнтованого навчального плану

### Phase 2: Web Skill Validation
1. Перевірка знань TypeScript/React
2. Перевірка розуміння WebAssembly безпеки
3. Перевірка навичок тестування веб-компонентів
4. Перевірка знань веб-криптографії

### Phase 3: Web Integration Assessment
1. Автоматична перевірка сумісності з веб-стандартами
2. Тестування здатності інтегрувати CLI модулі
3. Оцінка здатності створювати безпечні веб-інтерфейси
4. Перевірка знань веб-архітектури

### Continuous Web Learning Requirements
- Квартальні оглядові перевірки веб-знань
- Регулярне оновлення з розвитком веб-стандартів
- Участь у безперервному вдосконаленні веб-системи
- Створення нових інструментів для покращення веб-безпеки

## Integration with Project Documentation

Цей посібник інтегровано з кореневим README.md файлом проекту та системою правил .qoder, забезпечуючи:
- Посилання на всі важливі веб-специфічні стандарти та процедури
- Єдині точки входу для всіх веб-правил проекту
- Автоматичне відстеження відповідності веб-стандартам
- Неперервне оновлення на основі досвіду веб-розробки

---

**Created**: Professional development guide for senior agents on HOLOMISHA-Ψ website component
**Last Updated**: February 2026
**Approved By**: Senior Web Architect Team
