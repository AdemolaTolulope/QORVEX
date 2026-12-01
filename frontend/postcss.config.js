/**
 * PostCSS pipeline for QORVEX.
 *
 * This file is required: without it Vite never invokes Tailwind or Autoprefixer,
 * so `@tailwind` and `@apply` directives are emitted verbatim into the bundle.
 * The browser treats `@apply` as an unknown at-rule and discards the enclosing
 * declaration block, which silently strips the entire dark design system and
 * leaves an unstyled white page.
 */
export default {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
}
