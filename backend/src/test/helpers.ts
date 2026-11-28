import {randomUUID} from 'node:crypto';
import type {OrganizationType, PostKind, SourceType, TimelineClass} from '@findin/shared';
import {prisma} from '../lib/prisma.js';
import {SESSION_COOKIE, createSessionValue} from '../lib/session.js';

let databaseReady: boolean | undefined;
let disconnectRegistered = false;

function registerProcessDisconnect(): void {
    if (disconnectRegistered) return;
    disconnectRegistered = true;
    // Suites share one Prisma client; disconnect once when the process exits,
    // not after each file (that leaves later suites on a disconnected client).
    process.once('beforeExit', () => {
        void prisma.$disconnect();
    });
}

/** Returns false when Postgres/findin_test is unreachable so suites can skip. */
export async function databaseAvailable(): Promise<boolean> {
    if (databaseReady !== undefined) return databaseReady;
    try {
        await prisma.$connect();
        await prisma.$queryRaw`SELECT 1`;
        databaseReady = true;
        registerProcessDisconnect();
    } catch (error) {
        databaseReady = false;
        console.warn(
            'Skipping integration tests: database unavailable.',
            'Start Postgres (`docker compose up -d postgres`) then run `npm run db:test:prepare`.',
            error instanceof Error ? error.message : error,
        );
    }
    return databaseReady;
}

export async function resetDatabase(): Promise<void> {
    await prisma.invitation.deleteMany();
    await prisma.projectRequiredSkill.deleteMany();
    await prisma.membership.deleteMany();
    await prisma.project.deleteMany();
    await prisma.organization.deleteMany();
    await prisma.user.deleteMany();
}

export async function createTestUser(overrides: {
    email?: string;
    displayName?: string;
    university?: string | null;
    major?: string | null;
} = {}) {
    return prisma.user.create({
        data: {
            email: overrides.email ?? `user-${randomUUID()}@test.findin`,
            displayName: overrides.displayName ?? 'Test User',
            university: overrides.university === null ? null : (overrides.university ?? 'Test University'),
            major: overrides.major === null ? null : (overrides.major ?? 'Computer Science'),
        },
    });
}

export function authCookie(userId: string): string {
    return `${SESSION_COOKIE}=${encodeURIComponent(createSessionValue(userId))}`;
}

export async function createTestOrganization(createdById: string, overrides: {
    name?: string;
    type?: OrganizationType;
    makeAdmin?: boolean;
} = {}) {
    const organization = await prisma.organization.create({
        data: {
            name: overrides.name ?? `Org ${randomUUID().slice(0, 8)}`,
            type: overrides.type ?? 'COMPANY',
            createdById,
        },
    });

    if (overrides.makeAdmin !== false) {
        await prisma.membership.create({
            data: {
                userId: createdById,
                organizationId: organization.id,
                title: 'Admin',
                isAdmin: true,
            },
        });
    }

    return organization;
}

export async function createTestPost(ownerId: string, overrides: {
    kind?: PostKind;
    title?: string;
    description?: string;
    fieldOfStudy?: string;
    minWeeklyHours?: number;
    timeline?: TimelineClass;
    sourceType?: SourceType | null;
    organizationId?: string | null;
    requiredSkills?: string[];
    status?: 'ACTIVE' | 'COMPLETED' | 'ARCHIVED';
} = {}) {
    return prisma.project.create({
        data: {
            kind: overrides.kind ?? 'PROJECT',
            title: overrides.title ?? 'Test Post Title',
            description: overrides.description ?? 'A long enough description for the post.',
            fieldOfStudy: overrides.fieldOfStudy ?? 'Computer Science',
            minWeeklyHours: overrides.minWeeklyHours ?? 5,
            timeline: overrides.timeline ?? 'MEDIUM',
            sourceType: overrides.sourceType === undefined ? 'OPEN_SOURCE' : overrides.sourceType,
            organizationId: overrides.organizationId ?? null,
            ownerId,
            status: overrides.status ?? 'ACTIVE',
            requiredSkills: {
                create: (overrides.requiredSkills ?? []).map((skill) => ({skill: skill.toLowerCase()})),
            },
        },
    });
}

export {prisma};
