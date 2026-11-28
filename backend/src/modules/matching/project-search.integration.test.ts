import assert from 'node:assert/strict';
import {beforeEach, describe, it} from 'node:test';
import request from 'supertest';
import {app} from '../../app.js';
import {createTestPost, createTestUser, databaseAvailable, resetDatabase} from '../../test/helpers.js';

const dbOk = await databaseAvailable();

describe('project search API', {skip: !dbOk}, () => {
    beforeEach(async () => {
        await resetDatabase();
    });

    it('filters active projects by tags, field, hours and text query', async () => {
        const owner = await createTestUser();
        await createTestPost(owner.id, {
            title: 'React Campus Map',
            description: 'Interactive campus navigation.',
            fieldOfStudy: 'Computer Science',
            minWeeklyHours: 5,
            requiredSkills: ['react', 'typescript'],
            sourceType: 'OPEN_SOURCE',
        });
        await createTestPost(owner.id, {
            title: 'Firmware Lab',
            description: 'Embedded C work.',
            fieldOfStudy: 'Electrical Engineering',
            minWeeklyHours: 15,
            requiredSkills: ['c'],
            sourceType: 'PRIVATE_SOURCE',
        });
        await createTestPost(owner.id, {
            title: 'Closed React App',
            description: 'Should not appear.',
            fieldOfStudy: 'Computer Science',
            minWeeklyHours: 5,
            requiredSkills: ['react'],
            status: 'COMPLETED',
        });

        const byTags = await request(app).get('/api/projects/search').query({
            tags: 'react,typescript',
            fieldOfStudy: 'Computer',
            maxWeeklyHours: '10',
            q: 'campus',
        });

        assert.equal(byTags.status, 200);
        assert.equal(byTags.body.items.length, 1);
        assert.equal(byTags.body.items[0].title, 'React Campus Map');
        assert.equal(byTags.body.hasMore, false);
        assert.ok(typeof byTags.body.tookMs === 'number');

        const byKind = await request(app).get('/api/projects/search').query({
            kind: 'PROJECT',
            sourceType: 'PRIVATE_SOURCE',
        });
        assert.equal(byKind.status, 200);
        assert.equal(byKind.body.items.length, 1);
        assert.equal(byKind.body.items[0].title, 'Firmware Lab');
    });
});
