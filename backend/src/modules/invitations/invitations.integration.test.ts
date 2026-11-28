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

describe('invitations API', {skip: !dbOk}, () => {
    beforeEach(async () => {
        await resetDatabase();
    });

    it('lets the owner accept a request and records JOB membership under the org', async () => {
        const owner = await createTestUser({displayName: 'Owner'});
        const applicant = await createTestUser({displayName: 'Applicant'});
        const organization = await createTestOrganization(owner.id, {name: 'Bright Labs'});
        const post = await createTestPost(owner.id, {
            kind: 'JOB',
            title: 'Marketing Intern',
            organizationId: organization.id,
            sourceType: null,
        });

        const invitation = await prisma.invitation.create({
            data: {
                projectId: post.id,
                applicantId: applicant.id,
                inviterId: applicant.id,
                type: 'REQUEST',
                status: 'PENDING',
            },
        });

        const forbidden = await request(app)
            .post(`/api/invitations/${invitation.id}/respond`)
            .set('Cookie', authCookie(applicant.id))
            .send({decision: 'ACCEPT'});
        assert.equal(forbidden.status, 403);

        const accepted = await request(app)
            .post(`/api/invitations/${invitation.id}/respond`)
            .set('Cookie', authCookie(owner.id))
            .send({decision: 'ACCEPT'});
        assert.equal(accepted.status, 200);
        assert.equal(accepted.body.status, 'ACCEPTED');

        const membership = await prisma.membership.findFirst({
            where: {userId: applicant.id, sourcePostId: post.id},
        });
        assert.ok(membership);
        assert.equal(membership.organizationId, organization.id);
        assert.equal(membership.title, 'Marketing Intern');
    });

    it('does not create membership when accepting a PROJECT request', async () => {
        const owner = await createTestUser();
        const applicant = await createTestUser();
        const organization = await createTestOrganization(owner.id);
        const post = await createTestPost(owner.id, {
            kind: 'PROJECT',
            organizationId: organization.id,
        });
        const invitation = await prisma.invitation.create({
            data: {
                projectId: post.id,
                applicantId: applicant.id,
                inviterId: applicant.id,
                type: 'REQUEST',
                status: 'PENDING',
            },
        });

        const response = await request(app)
            .post(`/api/invitations/${invitation.id}/respond`)
            .set('Cookie', authCookie(owner.id))
            .send({decision: 'ACCEPT'});
        assert.equal(response.status, 200);

        const membership = await prisma.membership.findFirst({
            where: {userId: applicant.id, sourcePostId: post.id},
        });
        assert.equal(membership, null);
    });

    it('lets the invitee accept an INVITE and records COLLABORATION membership', async () => {
        const owner = await createTestUser();
        const invitee = await createTestUser();
        const organization = await createTestOrganization(owner.id, {type: 'CLUB', name: 'Dev Club'});
        const post = await createTestPost(owner.id, {
            kind: 'COLLABORATION',
            title: 'Hack Night',
            organizationId: organization.id,
            sourceType: null,
        });
        const invitation = await prisma.invitation.create({
            data: {
                projectId: post.id,
                applicantId: invitee.id,
                inviterId: owner.id,
                type: 'INVITE',
                status: 'PENDING',
            },
        });

        const response = await request(app)
            .post(`/api/invitations/${invitation.id}/respond`)
            .set('Cookie', authCookie(invitee.id))
            .send({decision: 'ACCEPT'});
        assert.equal(response.status, 200);

        const membership = await prisma.membership.findFirst({
            where: {userId: invitee.id, sourcePostId: post.id},
        });
        assert.ok(membership);
        assert.equal(membership.title, 'Collaborator · Hack Night');
    });

    it('lets the sender cancel a pending request and rejects cancel after accept', async () => {
        const owner = await createTestUser();
        const applicant = await createTestUser();
        const post = await createTestPost(owner.id);
        const invitation = await prisma.invitation.create({
            data: {
                projectId: post.id,
                applicantId: applicant.id,
                inviterId: applicant.id,
                type: 'REQUEST',
                status: 'PENDING',
            },
        });

        const forbiddenCancel = await request(app)
            .post(`/api/invitations/${invitation.id}/cancel`)
            .set('Cookie', authCookie(owner.id));
        assert.equal(forbiddenCancel.status, 403);

        const cancelled = await request(app)
            .post(`/api/invitations/${invitation.id}/cancel`)
            .set('Cookie', authCookie(applicant.id));
        assert.equal(cancelled.status, 200);
        assert.equal(cancelled.body.status, 'CANCELLED');

        const again = await request(app)
            .post(`/api/invitations/${invitation.id}/cancel`)
            .set('Cookie', authCookie(applicant.id));
        assert.equal(again.status, 409);
    });
});
