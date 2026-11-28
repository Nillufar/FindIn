import {execSync} from 'node:child_process';
import {PrismaClient} from '@prisma/client';

const ADMIN_URL = process.env.TEST_ADMIN_DATABASE_URL
    ?? 'postgresql://findin:findin@localhost:5432/postgres';
const TEST_URL = process.env.TEST_DATABASE_URL
    ?? 'postgresql://findin:findin@localhost:5432/findin_test?schema=public';

async function main() {
    const admin = new PrismaClient({datasources: {db: {url: ADMIN_URL}}});
    try {
        const existing = await admin.$queryRaw<Array<{datname: string}>>`
            SELECT datname FROM pg_database WHERE datname = 'findin_test'
        `;
        if (existing.length === 0) {
            await admin.$executeRawUnsafe('CREATE DATABASE findin_test');
            console.log('Created database findin_test');
        } else {
            console.log('Database findin_test already exists');
        }
    } finally {
        await admin.$disconnect();
    }

    execSync('npx prisma migrate deploy', {
        stdio: 'inherit',
        env: {...process.env, DATABASE_URL: TEST_URL},
    });
    console.log('Applied migrations to findin_test');
}

main().catch((error) => {
    console.error(error);
    process.exit(1);
});
