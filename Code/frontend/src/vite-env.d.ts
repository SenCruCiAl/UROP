/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Backend origin, e.g. https://surgiflow.example.org. Empty = same origin. */
  readonly VITE_API_BASE_URL?: string;
  /** 'http' uses the real backend (httpApi); anything else uses mockApi. */
  readonly VITE_API_MODE?: string;
  /** 'true' builds the public showcase site on fictional mock data (no backend). */
  readonly VITE_DEMO_SITE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
