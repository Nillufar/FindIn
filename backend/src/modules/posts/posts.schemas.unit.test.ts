import assert from 'node:assert/strict';
import {describe, it} from 'node:test';
import {inviteSchema, postInputSchema, respondSchema} from './posts.schemas.js';

describe('posts.schemas', () => {
    it('accepts a valid project create payload', () => {
        const parsed = postInputSchema.parse({
            kind: 'PROJECT',
            title: 'Campus Map',
            description: 'Build a campus map with React and maps.',
            fieldOfStudy: 'Computer Science',
            minWeeklyHours: 5,
            timeline: 'MEDIUM',
            requiredSkills: ['React', 'TypeScript'],
            sourceType: 'OPEN_SOURCE',
        });

        assert.equal(parsed.kind, 'PROJECT');
        assert.deepEqual(parsed.requiredSkills, ['React', 'TypeScript']);
    });

    it('rejects short titles and invalid kinds', () => {
        assert.throws(() => postInputSchema.parse({
            kind: 'PROJECT',
            title: 'Hi',
            description: 'Build a campus map with React and maps.',
            fieldOfStudy: 'Computer Science',
            minWeeklyHours: 5,
            timeline: 'MEDIUM',
        }));

        assert.throws(() => postInputSchema.parse({
            kind: 'INTERNSHIP',
            title: 'Campus Map',
            description: 'Build a campus map with React and maps.',
            fieldOfStudy: 'Computer Science',
            minWeeklyHours: 5,
            timeline: 'MEDIUM',
        }));
    });

    it('requires a uuid invitee and accepts optional message', () => {
        const parsed = inviteSchema.parse({
            userId: '5f1c2a8e-0000-4000-8000-000000000001',
            message: 'Join us',
        });
        assert.equal(parsed.message, 'Join us');
        assert.throws(() => inviteSchema.parse({userId: 'not-a-uuid'}));
    });

    it('only allows ACCEPT or DECLINE decisions', () => {
        assert.equal(respondSchema.parse({decision: 'ACCEPT'}).decision, 'ACCEPT');
        assert.throws(() => respondSchema.parse({decision: 'MAYBE'}));
    });
});
