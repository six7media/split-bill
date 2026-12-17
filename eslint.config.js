import tseslint from 'typescript-eslint';

export default tseslint.config(
  { ignores: ['dist', 'node_modules', '.lighthouseci', 'test-results', 'playwright-report', 'src/lib'] },
  ...tseslint.configs.recommended,
);
