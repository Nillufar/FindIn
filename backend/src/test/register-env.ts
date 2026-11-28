/**
 * Preloaded before integration tests so Prisma and env parse against findin_test.
 * Usage: tsx --import ./src/test/register-env.ts --test src/...integration.test.ts
 */
process.env.NODE_ENV = 'test';
process.env.DATABASE_URL =
    process.env.TEST_DATABASE_URL ??
    'postgresql://findin:findin@localhost:5432/findin_test?schema=public';
process.env.SESSION_SECRET =
    process.env.SESSION_SECRET && process.env.SESSION_SECRET.length >= 32
        ? process.env.SESSION_SECRET
        : 'findin-test-session-secret-at-least-32-chars';
