/**
 * Logos — preset de Tailwind (API de Tailwind v3; en v4 se carga con `@config`
 * o se usa tailwind.v4.css). No contiene ningún hex: todo apunta a tokens.css,
 * que es la única fuente de verdad. Importa tokens.css antes de tus estilos.
 *
 *   // tailwind.config.js
 *   module.exports = { presets: [require('./tailwind.preset.js')], content: [...] }
 *
 * Colores con opacidad (`bg-spk-1/20`) no funcionan con var(--hex) en v3;
 * para fondos tintados usa las variantes *-tint / *-bg ya definidas.
 */
const v = (name) => `var(--${name})`;

/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ['selector', '[data-theme="dark"]'],
  theme: {
    colors: {
      transparent: 'transparent',
      current: 'currentColor',
      bg: v('bg'),
      surface: { 1: v('surface-1'), 2: v('surface-2'), 3: v('surface-3') },
      well: v('well'),
      line: { DEFAULT: v('line'), strong: v('line-strong'), input: v('line-input') },
      text: { DEFAULT: v('text'), 2: v('text-2'), 3: v('text-3'), disabled: v('text-disabled'), well: v('on-well') },
      primary: { DEFAULT: v('primary'), hover: v('primary-hover'), on: v('on-primary') },
      focus: v('focus'),
      spk: {
        1: v('spk-1'), 2: v('spk-2'), 3: v('spk-3'), 4: v('spk-4'),
        '1-tint': v('spk-1-tint'), '2-tint': v('spk-2-tint'), '3-tint': v('spk-3-tint'), '4-tint': v('spk-4-tint'),
      },
      mk: {
        fallacy: v('mk-fallacy'), 'fallacy-bg': v('mk-fallacy-bg'),
        argument: v('mk-argument'), 'argument-bg': v('mk-argument-bg'),
        evidence: v('mk-evidence'), 'evidence-bg': v('mk-evidence-bg'),
        tactic: v('mk-tactic'), 'tactic-bg': v('mk-tactic-bg'),
      },
      ans: { yes: v('ans-yes'), dodge: v('ans-dodge'), other: v('ans-other') },
      ok: v('ok'), warn: v('warn'), danger: v('danger'), info: v('info'),
      measured: v('measured'), observed: v('observed'),
    },
    fontFamily: { display: v('font-display'), sans: v('font-sans'), mono: v('font-mono') },
    fontSize: {
      '2xs': [v('text-2xs'), { lineHeight: '1rem' }],
      xs: [v('text-xs'), { lineHeight: '1rem' }],
      sm: [v('text-sm'), { lineHeight: '1.25rem' }],
      base: [v('text-base'), { lineHeight: '1.375rem' }],
      md: [v('text-md'), { lineHeight: '1.5rem' }],
      lg: [v('text-lg'), { lineHeight: '1.5rem' }],
      xl: [v('text-xl'), { lineHeight: '1.75rem' }],
      '2xl': [v('text-2xl'), { lineHeight: '2.125rem', letterSpacing: '-0.01em' }],
      '3xl': [v('text-3xl'), { lineHeight: '2.625rem', letterSpacing: '-0.015em' }],
      '4xl': [v('text-4xl'), { lineHeight: '3.25rem', letterSpacing: '-0.02em' }],
    },
    spacing: {
      0: '0', px: '1px', 0.5: '2px',
      1: v('space-1'), 2: v('space-2'), 3: v('space-3'), 4: v('space-4'), 5: v('space-5'),
      6: v('space-6'), 8: v('space-8'), 10: v('space-10'), 12: v('space-12'), 16: v('space-16'), 20: v('space-20'),
      hit: v('hit-min'), dense: v('hit-dense'),
      rail: v('rail-w'), sidebar: v('sidebar-w'), inspector: v('inspector-w'),
    },
    borderRadius: {
      none: '0', xs: v('radius-xs'), sm: v('radius-sm'), DEFAULT: v('radius-md'), md: v('radius-md'),
      lg: v('radius-lg'), xl: v('radius-xl'), full: v('radius-full'),
    },
    extend: {
      lineHeight: { tight: v('leading-tight'), snug: v('leading-snug'), normal: v('leading-normal'), read: v('leading-read') },
      letterSpacing: { caps: v('tracking-caps') },
      boxShadow: { 1: v('shadow-1'), 2: v('shadow-2'), 3: v('shadow-3') },
      transitionDuration: { instant: v('dur-instant'), fast: v('dur-fast'), DEFAULT: v('dur-base'), slow: v('dur-slow') },
      transitionTimingFunction: { out: v('ease-out'), 'in-out': v('ease-in-out'), spring: v('ease-spring') },
      zIndex: { sticky: v('z-sticky'), popover: v('z-popover'), modal: v('z-modal'), toast: v('z-toast') },
      minHeight: { hit: v('hit-min'), dense: v('hit-dense') },
      minWidth: { hit: v('hit-min'), dense: v('hit-dense') },
      maxWidth: { content: v('content-max') },
    },
  },
};
