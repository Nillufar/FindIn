import assert from 'node:assert/strict';
import {beforeEach, describe, it} from 'node:test';
import request from 'supertest';
import {app} from '../../app.js';
import {
    authCookie,
    createTestOrganization,
    createTestPost,
    createTestUser,
    databaseAvailable,
    prisma,
    resetDatabase,
} from '../../test/helpers.js';

const dbOk = await databaseAvailable();

describe('posts API', {skip: !dbOk}, () => {
    beforeEach(async () => {
        await resetDatabase();
    });

    it('requires auth to create a post', async () => {
        const response = await request(app).post('/api/projects').send({
            kind: 'PROJECT',
            title: 'Campus Map App',
            description: 'Build a campus map with React and maps.',
            fieldOfStudy: 'Computer Science',
            minWeeklyHours: 5,
            timeline: 'MEDIUM',
        });
        assert.equal(response.status, 401);
    });

    it('creates a project post for the signed-in owner', async () => {
        const owner = await createTestUser();
        const response = await request(app)
            .post('/api/projects')
            .set('Cookie', authCookie(owner.id))
            .send({
                kind: 'PROJECT',
                title: 'Campus Map App',
                description: 'Build a campus map with React and maps.',
                fieldOfStudy: 'Computer Science',
                minWeeklyHours: 5,
                timeline: 'MEDIUM',
                requiredSkills: ['React'],
                sourceType: 'OPEN_SOURCE',
            });

        assert.equal(response.status, 201);
        assert.equal(response.body.title, 'Campus Map App');
        assert.equal(response.body.owner.id, owner.id);
        assert.deepEqual(response.body.requiredSkills, ['react']);
    });

    it('rejects org posts from non-admins', async () => {
        const owner = await createTestUser();
        const stranger = await createTestUser();
        const organization = await createTestOrganization(owner.id);

        const response = await request(app)
            .post('/api/projects')
            .set('Cookie', authCookie(stranger.id))
            .send({
                kind: 'JOB',
                title: 'Marketing Intern',
                description: 'Help with social and campus outreach this semester.',
                fieldOfStudy: 'Marketing',
                minWeeklyHours: 10,
                timeline: 'SHORT',
                organizationId: organization.id,
            });

        assert.equal(response.status, 403);
    });

    it('lets only the owner invite and close a post', async () => {
        const owner = await createTestUser();
        const other = await createTestUser();
        const invitee = await createTestUser();
        const post = await createTestPost(owner.id);

        const forbiddenInvite = await request(app)
            .post(`/api/projects/${post.id}/invitations`)
            .set('Cookie', authCookie(other.id))
            .send({userId: invitee.id});
        assert.equal(forbiddenInvite.status, 403);

        const invite = await request(app)
            .post(`/api/projects/${post.id}/invitations`)
            .set('Cookie', authCookie(owner.id))
            .send({userId: invitee.id, message: 'Join us'});
        assert.equal(invite.status, 201);
        assert.equal(invite.body.type, 'INVITE');
        assert.equal(invite.body.status, 'PENDING');

        const forbiddenClose = await request(app)
            .post(`/api/projects/${post.id}/close`)
            .set('Cookie', authCookie(other.id));
        assert.equal(forbiddenClose.status, 404);

        const close = await request(app)
            .post(`/api/projects/${post.id}/close`)
            .set('Cookie', authCookie(owner.id));
        assert.equal(close.status, 204);

        const closed = await prisma.project.findUniqueOrThrow({where: {id: post.id}});
        assert.equal(closed.status, 'COMPLETED');
    });

    it('lets a non-owner request to join an active post', async () => {
        const owner = await createTestUser();
        const applicant = await createTestUser();
        const post = await createTestPost(owner.id);

        const response = await request(app)
            .post(`/api/projects/${post.id}/requests`)
            .set('Cookie', authCookie(applicant.id))
            .send({message: 'I can help with frontend'});

        assert.equal(response.status, 201);
        assert.equal(response.body.type, 'REQUEST');
        assert.equal(response.body.applicant.id, applicant.id);
    });
});
