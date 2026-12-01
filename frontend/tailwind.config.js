/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // QORVEX scientific design tokens
        bg: {
          primary: '#07111F',
          secondary: '#0B1728',
        },
        surface: {
          DEFAULT: '#101F33',
          elevated: '#14243A',
        },
        cyan: {
          DEFAULT: '#38BDF8',
          dim: '#0EA5E9',
        },
        teal: '#2DD4BF',
        violet: '#A78BFA',
        amber: '#FBBF24',
        ink: {
          primary: '#F1F5F9',
          secondary: '#94A3B8',
          muted: '#64748B',
        },
        line: {
          DEFAULT: 'rgba(148, 163, 184, 0.14)',
          strong: 'rgba(148, 163, 184, 0.24)',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
      fontSize: {
        '2xs': ['0.6875rem', { lineHeight: '1rem' }],
      },
      boxShadow: {
        panel: '0 1px 2px rgba(0,0,0,0.4), 0 8px 32px -8px rgba(0,0,0,0.5)',
        glow: '0 0 0 1px rgba(56,189,248,0.25), 0 0 24px -4px rgba(56,189,248,0.35)',
        'glow-teal': '0 0 0 1px rgba(45,212,191,0.25), 0 0 28px -6px rgba(45,212,191,0.4)',
      },
      backgroundImage: {
        'grid-scientific':
          'linear-gradient(rgba(56,189,248,0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(56,189,248,0.045) 1px, transparent 1px)',
        'radial-glow':
          'radial-gradient(ellipse 80% 60% at 50% -10%, rgba(56,189,248,0.14), transparent 60%)',
        'hero-gradient':
          'radial-gradient(ellipse 70% 50% at 20% 0%, rgba(45,212,191,0.12), transparent 55%), radial-gradient(ellipse 60% 50% at 85% 10%, rgba(167,139,250,0.10), transparent 55%)',
      },
      animation: {
        'pulse-slow': 'pulse 4s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'spin-slow': 'spin 24s linear infinite',
        float: 'float 7s ease-in-out infinite',
        'dash-flow': 'dashFlow 3s linear infinite',
        shimmer: 'shimmer 2.4s linear infinite',
        'fade-up': 'fadeUp 0.5s ease-out both',
      },
      keyframes: {
        float: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-12px)' },
        },
        dashFlow: {
          '0%': { strokeDashoffset: '0' },
          '100%': { strokeDashoffset: '-40' },
        },
        shimmer: {
          '0%': { backgroundPosition: '-500px 0' },
          '100%': { backgroundPosition: '500px 0' },
        },
        fadeUp: {
          '0%': { opacity: '0', transform: 'translateY(8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
      },
    },
  },
  plugins: [],
}
