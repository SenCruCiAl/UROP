import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true },
  test: {
    environment: 'jsdom',
    // globals so @testing-library/react registers its automatic cleanup
    globals: true,
    include: ['src/**/*.test.{ts,tsx}'],
  },
});
